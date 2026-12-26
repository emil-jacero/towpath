package main

import (
	"bytes"
	"cmp"
	"context"
	"crypto/rand"
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"path"
	"regexp"
	"slices"
	"strings"
	"time"

	"sigs.k8s.io/yaml"
)

//go:embed page
var pageFiles embed.FS

// web is the page of the manager. It has two doors: loopback, for who sits at this computer, and the tailnet of its owner.
type web struct {
	*Manager
	accounts Accounts
	owner    string // the login at Tailscale of the only person who gets an answer in the tailnet
	open     bool   // loopback answers. Else only the tailnet does
	leave    func(context.Context) error

	computers *computers
	gotty     string // the folder with the files of the terminal
	github    string
	about     map[string]string // for the page
	windows   windows
}

// doors are the page and the Inbox behind a guard. Both ways in take them from here, so that neither can stand open.
type doors struct{ page, inbox http.Handler }

func (w *web) onLoopback(inbox string) doors {
	return doors{w.local(w.routes()), w.local(w.inbox(inbox))}
}

func (w *web) onTailnet(who func(*http.Request) (string, error), inbox string) doors {
	return doors{w.owned(who, w.routes()), w.owned(who, w.inbox(inbox))}
}

// owned lets only the owner in. `who` says who is calling, and never by what the caller wrote.
func (w *web) owned(who func(*http.Request) (string, error), next http.Handler) http.Handler {
	next = ownPage(next)
	return http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		login, err := who(r)
		if err != nil {
			log.Printf("somebody in the tailnet: %v", err)
		}
		if err != nil || w.owner == "" || !strings.EqualFold(login, w.owner) {
			http.Error(rw, "This Towpath belongs to somebody else.", http.StatusForbidden)
			return
		}
		next.ServeHTTP(rw, r)
	})
}

// local lets in who sits at this computer.
func (w *web) local(next http.Handler) http.Handler {
	next = ownPage(next)
	return http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		if !w.open {
			http.Error(rw, "This page is open only in the tailnet of its owner.", http.StatusForbidden)
			return
		}
		if !isLocal(r.Host) {
			// A foreign page can give its own name the address of this computer.
			http.Error(rw, "Open this page as localhost.", http.StatusForbidden)
			return
		}
		next.ServeHTTP(rw, r)
	})
}

// ownPage lets only our own page change anything or open a terminal.
func ownPage(next http.Handler) http.Handler {
	foreign := http.NewCrossOriginProtection()
	return http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		// A WebSocket begins with a GET, and browsers let every page open one.
		upgrade := r.Header.Get("Upgrade") != ""
		if from, err := url.Parse(r.Header.Get("Origin")); foreign.Check(r) != nil || upgrade && (err != nil || from.Host != r.Host) {
			http.Error(rw, "Another page asked for this.", http.StatusForbidden)
			return
		}
		next.ServeHTTP(rw, r)
	})
}

func isLocal(host string) bool {
	if h, _, err := net.SplitHostPort(host); err == nil {
		host = h
	}
	return host == "localhost" || host == "127.0.0.1" || host == "[::1]" || host == "::1"
}

func (w *web) routes() http.Handler {
	mux := http.NewServeMux()
	page, _ := fs.Sub(pageFiles, "page")
	mux.Handle("GET /", http.FileServerFS(page))
	mux.Handle("GET /gotty/", http.StripPrefix("/gotty", http.FileServerFS(os.DirFS(w.gotty))))
	mux.HandleFunc("GET /terminal/{thread}/{$}", func(rw http.ResponseWriter, r *http.Request) { http.ServeFileFS(rw, r, page, "terminal.html") })
	mux.HandleFunc("GET /terminal/{thread}/ws", w.terminal)
	mux.HandleFunc("POST /api/threads/{name}/terminal", w.terminalReady)

	mux.HandleFunc("GET /api/state", w.state)
	mux.HandleFunc("POST /api/threads", w.addThread)
	mux.HandleFunc("POST /api/threads/{name}/close", w.does(func(r *http.Request, name string) error { return w.store.CloseThread(r.Context(), name) }))
	mux.HandleFunc("POST /api/threads/{name}/retry", w.does(func(r *http.Request, name string) error { return w.Retry(r.Context(), name) }))
	mux.HandleFunc("PUT /api/projects/{name}", w.saveProject)
	mux.HandleFunc("DELETE /api/projects/{name}", w.does(func(r *http.Request, name string) error { return w.store.RemoveProject(r.Context(), name) }))
	mux.HandleFunc("POST /api/projects/{name}/check", w.does(func(_ *http.Request, name string) error { w.Recheck(name); return nil }))
	mux.HandleFunc("GET /projects.yaml", w.export)
	mux.HandleFunc("POST /api/walls", w.walls)
	mux.HandleFunc("PUT /api/accounts/{kind}", w.saveAccount)
	mux.HandleFunc("DELETE /api/accounts/github/{name}", w.removeAccount)
	mux.HandleFunc("DELETE /api/tailnet", w.leaveTailnet)
	mux.HandleFunc("POST /api/computers", w.linkComputer)
	mux.HandleFunc("DELETE /api/computers/{port}", w.unlinkComputer)

	return http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		h := rw.Header()
		// The terminal writes styles by itself.
		h.Set("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; manifest-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("Referrer-Policy", "no-referrer")
		h.Set("Cache-Control", "no-cache")
		mux.ServeHTTP(rw, r)
	})
}

// notByWindow are the ways into the Inbox that are not for a person's window: programs of its own computer, and linked
// computers and phones. Plannotator keeps them closed too when it publishes the Inbox by itself.
var notByWindow = regexp.MustCompile(`^/(mcp|api/inbox/(bridge|control|device|agent))(/|$)`)

// inbox is the Inbox of the pod. It answers only its own computer, and refuses what Tailscale brings. Who is asking is
// settled at the door, so it is asked as from its own computer.
func (w *web) inbox(port string) http.Handler {
	at := &url.URL{Scheme: "http", Host: "localhost:" + port}
	pass := &httputil.ReverseProxy{FlushInterval: -1, Rewrite: func(p *httputil.ProxyRequest) {
		p.SetURL(at)
		p.Out.Host = at.Host
		if p.Out.Header.Get("Origin") != "" {
			p.Out.Header.Set("Origin", at.String()) // the guard let in only its own
		}
		for name := range p.Out.Header {
			if strings.HasPrefix(name, "Tailscale-") {
				p.Out.Header.Del(name)
			}
		}
	}}
	return http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		if notByWindow.MatchString(path.Clean(r.URL.Path)) {
			http.Error(rw, "This is not for a window.", http.StatusForbidden)
			return
		}
		w.opened(r)
		pass.ServeHTTP(rw, r)
	})
}

func reply(rw http.ResponseWriter, code int, body any) {
	rw.Header().Set("Content-Type", "application/json")
	rw.WriteHeader(code)
	_ = json.NewEncoder(rw).Encode(body)
}

// no says why something was not done.
func no(rw http.ResponseWriter, err error) {
	var words Refused
	var newer Newer
	switch {
	case errors.As(err, &words):
		reply(rw, http.StatusUnprocessableEntity, map[string]string{"error": string(words)})
	case errors.As(err, &newer):
		reply(rw, http.StatusConflict, map[string]any{"error": newer.Error(), "now": viewOf(newer.Project)})
	default:
		log.Print(err)
		reply(rw, http.StatusBadGateway, map[string]string{"error": err.Error()})
	}
}

func (w *web) does(what func(r *http.Request, name string) error) http.HandlerFunc {
	return func(rw http.ResponseWriter, r *http.Request) {
		if err := what(r, r.PathValue("name")); err != nil {
			no(rw, err)
			return
		}
		reply(rw, http.StatusOK, struct{}{})
	}
}

func take(rw http.ResponseWriter, r *http.Request, into any) bool {
	d := json.NewDecoder(http.MaxBytesReader(rw, r.Body, 1<<20))
	d.DisallowUnknownFields()
	if err := d.Decode(into); err != nil {
		// Its words could hold a part of a token.
		reply(rw, http.StatusBadRequest, map[string]string{"error": "the page sent something that cannot be read. Load it again"})
		return false
	}
	return true
}

// ---- what the page shows

type repoView struct {
	Name   string `json:"name"`
	Folder string `json:"folder"`
}

type projectView struct {
	Name    string        `json:"name"`
	Version string        `json:"version"`
	Account string        `json:"account"`
	Repos   []repoView    `json:"repos"`
	Checked []CheckedRepo `json:"checked"`
	At      time.Time     `json:"at,omitzero"` // when it was looked at
	Error   string        `json:"error,omitempty"`
	Checks  bool          `json:"checks"` // it is being looked at
	Leaves  string        `json:"leaves,omitempty"`
}

func viewOf(p Project) projectView {
	v := projectView{Name: p.Name, Version: p.Version, Account: p.Account, Repos: []repoView{}, Checked: p.Checked.Repos, At: p.Checked.At, Error: p.Checked.Error, Leaves: p.Leaves}
	for _, r := range p.Repos {
		v.Repos = append(v.Repos, repoView(r))
	}
	if v.At.Unix() <= 0 {
		v.At = time.Time{}
	}
	return v
}

type threadView struct {
	Name      string    `json:"name"`
	Title     string    `json:"title"`
	Project   string    `json:"project"`
	Idea      string    `json:"idea"`
	State     string    `json:"state"`
	Since     time.Time `json:"since,omitzero"`
	Began     time.Time `json:"began"`
	Awake     bool      `json:"awake"`
	Reads     bool      `json:"reads"` // it is awake only to be read
	Terminal  bool      `json:"terminal"`
	Phase     string    `json:"phase"`
	Questions int       `json:"questions"`
	Talk      string    `json:"talk"`
	Step      string    `json:"step"`
	Error     string    `json:"error"`
	Notes     []string  `json:"notes"`
	Retry     bool      `json:"retry"` // it can be tried again
	Closing   bool      `json:"closing"`
	Session   bool      `json:"session"` // there is one to look at
}

func (w *web) state(rw http.ResponseWriter, r *http.Request) {
	projects, err := w.store.Projects(r.Context())
	if err != nil {
		no(rw, err)
		return
	}
	threads, err := w.store.Threads(r.Context())
	if err != nil {
		no(rw, err)
		return
	}
	accounts, err := w.accounts.Accounts(r.Context())
	if err != nil {
		no(rw, err)
		return
	}
	ps, ts := []projectView{}, []threadView{}
	for _, p := range projects {
		v := viewOf(p)
		v.Checks = w.checks(p)
		ps = append(ps, v)
	}
	for _, t := range threads {
		s := t.Status
		v := threadView{Name: t.Name, Title: cmp.Or(s.Title, t.Name), Project: t.Project, Idea: t.Idea, State: cmp.Or(s.State, WaitsForPlace), Since: s.Since, Began: t.Began,
			Awake: s.Awake, Phase: s.Phase, Questions: s.Questions, Talk: s.Talk, Step: s.Step, Error: s.Error, Notes: s.Notes,
			Retry: canRetry(s.State, s.Step), Closing: t.Closed && s.State != Closed, Session: s.Linked}
		w.mu.Lock()
		if l := w.Manager.threads[t.Name]; l != nil {
			v.Reads, v.Terminal = l.place == reading, l.place != asleep && l.doing.Terminal
		}
		w.mu.Unlock()
		ts = append(ts, v)
	}
	slices.SortFunc(ps, func(a, b projectView) int { return strings.Compare(a.Name, b.Name) })
	slices.SortFunc(ts, func(a, b threadView) int { return cmp.Or(b.Began.Compare(a.Began), strings.Compare(a.Name, b.Name)) })
	w.mu.Lock()
	taken := w.taken(working)
	w.mu.Unlock()
	needs, ready := w.Ready()
	inbox := w.InboxURL
	if r.TLS != nil { // it came through the tailnet
		inbox = "https://" + strings.TrimSuffix(r.Host, ":443") + inboxDoor
	}
	reply(rw, http.StatusOK, map[string]any{"needs": append([]Need{}, needs...), "ready": ready, "projects": ps, "threads": ts, "accounts": accounts, "inbox": inbox, "tailnet": w.inTailnet(), "computers": w.computers.list(), "about": w.about,
		"places": map[string]any{"all": w.Places, "taken": taken, "idle": w.Idle.Seconds(), "memory": w.Memory()}})
}

// ---- what a person does there

func (w *web) addThread(rw http.ResponseWriter, r *http.Request) {
	var in struct{ Project, Idea, Model string }
	if !take(rw, r, &in) {
		return
	}
	if _, there, err := w.store.Project(r.Context(), in.Project); err != nil || !there {
		no(rw, cmp.Or(err, error(Refused("there is no such project any more"))))
		return
	}
	t := Thread{Name: threadName(in.Idea), Project: in.Project, Idea: strings.TrimSpace(in.Idea), Model: in.Model}
	if err := w.store.AddThread(r.Context(), t); err != nil {
		no(rw, err)
		return
	}
	reply(rw, http.StatusCreated, map[string]string{"name": t.Name})
}

// walls is what `towpath cluster check` asks.
func (w *web) walls(rw http.ResponseWriter, r *http.Request) {
	var in struct {
		Thread, Account string
		Targets         []string
	}
	if !take(rw, r, &in) {
		return
	}
	said, err := w.Walls(r.Context(), in.Thread, in.Account, in.Targets)
	if err != nil {
		no(rw, err)
		return
	}
	reply(rw, http.StatusOK, said)
}

var notInName = regexp.MustCompile(`[^a-z0-9]+`)

// threadName makes a name out of the first words of the idea. The session gives its thread a better one later.
func threadName(idea string) string {
	name := ""
	for _, word := range strings.Split(strings.Trim(notInName.ReplaceAllString(strings.ToLower(idea), "-"), "-"), "-") {
		if len(name)+len(word) > 30 {
			break
		}
		name += word + "-"
	}
	return cmp.Or(strings.TrimLeft(name, "-"), "thread-") + strings.ToLower(rand.Text()[:5])
}

func (w *web) saveProject(rw http.ResponseWriter, r *http.Request) {
	var in struct {
		Version, Account string
		Repos            []repoView
	}
	if !take(rw, r, &in) {
		return
	}
	p := Project{Name: r.PathValue("name"), Version: in.Version, Account: in.Account}
	for _, r := range in.Repos {
		p.Repos = append(p.Repos, Repo(r))
	}
	if err := w.store.SaveProject(r.Context(), p); err != nil {
		no(rw, err)
		return
	}
	reply(rw, http.StatusOK, struct{}{})
}

// export gives what `kubectl apply` takes, for this cluster or another one.
func (w *web) export(rw http.ResponseWriter, r *http.Request) {
	all, err := w.store.Projects(r.Context())
	if err != nil {
		no(rw, err)
		return
	}
	slices.SortFunc(all, func(a, b Project) int { return strings.Compare(a.Name, b.Name) })
	var out bytes.Buffer
	for _, p := range all {
		text, err := yaml.Marshal(map[string]any{"apiVersion": group.String(), "kind": "Project", "metadata": map[string]any{"name": p.Name}, "spec": p.spec()})
		if err != nil {
			no(rw, err)
			return
		}
		out.WriteString("---\n")
		out.Write(text)
	}
	rw.Header().Set("Content-Type", "application/yaml")
	rw.Header().Set("Content-Disposition", `attachment; filename="projects.yaml"`)
	_, _ = rw.Write(out.Bytes())
}

func (w *web) saveAccount(rw http.ResponseWriter, r *http.Request) {
	var in struct{ Token string }
	if !take(rw, r, &in) {
		return
	}
	kind := r.PathValue("kind")
	if kind != "claude" && kind != "github" {
		http.NotFound(rw, r)
		return
	}
	token := strings.TrimSpace(in.Token)
	a, err := known(r.Context(), w.github, kind, token)
	if err == nil {
		err = w.accounts.SaveAccount(r.Context(), a, token)
	}
	if err != nil {
		no(rw, err)
		return
	}
	// A new token may reach other repos than the one before.
	if all, err := w.store.Projects(r.Context()); err == nil && a.Name != "" {
		for _, p := range all {
			if strings.EqualFold(p.Account, a.Name) {
				w.Recheck(p.Name)
			}
		}
	}
	reply(rw, http.StatusOK, a)
}

func (w *web) removeAccount(rw http.ResponseWriter, r *http.Request) {
	name := r.PathValue("name")
	all, err := w.store.Projects(r.Context())
	if err != nil {
		no(rw, err)
		return
	}
	var using []string
	for _, p := range all {
		if strings.EqualFold(p.Account, name) {
			using = append(using, p.Name)
		}
	}
	if len(using) > 0 {
		no(rw, Refused("these projects use it: "+strings.Join(using, ", ")))
		return
	}
	if err := w.accounts.RemoveAccount(r.Context(), name); err != nil {
		no(rw, err)
		return
	}
	reply(rw, http.StatusOK, struct{}{})
}

// ---- the terminal

func (w *web) live(name string) *live {
	w.mu.Lock()
	defer w.mu.Unlock()
	return w.Manager.threads[name]
}

// terminalReady gives a session a place because a person wants to work in its terminal, and says whether it has one yet.
func (w *web) terminalReady(rw http.ResponseWriter, r *http.Request) {
	l := w.live(r.PathValue("name"))
	if l == nil {
		no(rw, Refused("this thread is not open any more"))
		return
	}
	w.mu.Lock()
	box := l.Status.Sandbox
	w.mu.Unlock()
	if box == "" {
		reply(rw, http.StatusOK, map[string]any{"ready": false, "why": "its session has not begun yet"})
		return
	}
	if !w.answer(r.Context(), l, time.Now()) {
		reply(rw, http.StatusOK, map[string]any{"ready": false, "why": "all places are taken. It gets the next one that is free"})
		return
	}
	reply(rw, http.StatusOK, map[string]any{"ready": true})
}

// terminal passes only the raw connection on. All that a browser runs for it comes from this pod.
func (w *web) terminal(rw http.ResponseWriter, r *http.Request) {
	l := w.live(r.PathValue("thread"))
	if l == nil || r.Header.Get("Upgrade") == "" {
		http.NotFound(rw, r)
		return
	}
	if !w.answer(r.Context(), l, time.Now()) {
		http.Error(rw, "the session waits for a place", http.StatusServiceUnavailable)
		return
	}
	w.mu.Lock()
	box, awake, sleeps := l.Status.Sandbox, l.place != asleep, l.ctx
	w.mu.Unlock()
	if box == "" || !awake {
		http.Error(rw, "the session is not there", http.StatusServiceUnavailable)
		return
	}
	ctx, cancel := context.WithCancel(r.Context())
	defer cancel()
	defer context.AfterFunc(sleeps, cancel)()
	(&httputil.ReverseProxy{
		Rewrite: func(p *httputil.ProxyRequest) {
			p.SetURL(&url.URL{Scheme: "http", Host: "inside"})
			p.Out.URL.Path = "/terminal/ws"
			for _, h := range []string{"Origin", "Cookie", "Tailscale-User-Login", "Tailscale-User-Name", "Tailscale-User-Profile-Pic"} {
				p.Out.Header.Del(h) // nothing about the person goes into a sandbox
			}
		},
		Transport: roundTrip(func(r *http.Request) (*http.Response, error) { return w.pass(l, box, r) }),
		ErrorHandler: func(rw http.ResponseWriter, r *http.Request, err error) {
			if r.Context().Err() == nil {
				log.Printf("%s: terminal: %v", l.Name, err)
			}
			rw.WriteHeader(http.StatusBadGateway)
		},
	}).ServeHTTP(rw, r.WithContext(ctx))
}
