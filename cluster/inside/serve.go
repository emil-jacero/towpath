package main

import (
	"cmp"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Start is what the manager sends to begin a thread. No field takes a token.
type Start struct {
	Project   string `json:"project"`             // its name, also the name of this computer in the Inbox of the cluster
	Repos     []Repo `json:"repos"`               // one or more
	Idea      string `json:"idea"`                // the words of the person
	InboxPort int    `json:"inbox_port"`          // the port that the Inbox of the cluster links to
	InboxURL  string `json:"inbox_url,omitempty"` // where the person opens that Inbox, for the links that the session hands out
	Model     string `json:"model,omitempty"`
}

// Repo is cloned into a folder of its own, beside the others of the project.
type Repo struct {
	URL    string `json:"url"` // https address
	Folder string `json:"folder"`
}

type server struct {
	home  string
	state stateFile
	// run runs a program to its end and gives back what it printed. Tests put a stand-in here.
	run      func(ctx context.Context, dir string, argv ...string) (string, error)
	terminal *terminal
	api, raw string // of GitHub
	proc     string // the folder with what runs

	mu    sync.Mutex
	inbox http.Handler
	port  int
	notes []string // what went wrong at the start and did not stop it
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, _ *http.Request) { answer(w, 200, map[string]bool{"ready": true}) })
	mux.HandleFunc("POST /start", s.start)
	mux.HandleFunc("GET /state", s.getState)
	mux.HandleFunc("POST /offer", s.offer)
	mux.HandleFunc("POST /check", s.check)
	mux.HandleFunc("POST /walls", s.walls)
	mux.Handle("GET /terminal/ws", s.terminal)
	// Only the door for linked computers. The window of this Inbox would let the caller answer as the person.
	mux.HandleFunc("/api/inbox/device/", s.toInbox)
	return mux
}

func answer(w http.ResponseWriter, code int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(body)
}

func refuse(w http.ResponseWriter, code int, why string) {
	answer(w, code, map[string]string{"error": why})
}

var (
	repoForm = regexp.MustCompile(`^https://[A-Za-z0-9.-]+/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$`)
	nameForm = regexp.MustCompile(`^\.*[A-Za-z0-9_][A-Za-z0-9._-]*$`)
)

func (in Start) check() error {
	seen := map[string]bool{}
	for i, r := range in.Repos {
		switch {
		case !repoForm.MatchString(r.URL):
			return fmt.Errorf("repos[%d].url: not the https address of a repo", i)
		case !nameForm.MatchString(r.Folder):
			return fmt.Errorf("repos[%d].folder: not the name of a folder", i)
		case seen[r.Folder]:
			return fmt.Errorf("repos[%d].folder: another repo has it already", i)
		}
		seen[r.Folder] = true
	}
	switch {
	case !nameForm.MatchString(in.Project):
		return errors.New("project: not a name")
	case len(in.Repos) == 0:
		return errors.New("repos: none")
	case strings.TrimSpace(in.Idea) == "":
		return errors.New("idea: empty")
	case in.InboxPort < 1024 || in.InboxPort > 65535:
		return errors.New("inbox_port: not a port")
	}
	return nil
}

func (s *server) start(w http.ResponseWriter, r *http.Request) {
	var in Start
	d := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20))
	d.DisallowUnknownFields()
	if err := d.Decode(&in); err != nil {
		refuse(w, 400, err.Error())
		return
	}
	if err := in.check(); err != nil {
		refuse(w, 400, err.Error())
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.state.read().State != "waiting" {
		refuse(w, 409, "a thread was started here before")
		return
	}
	if err := s.state.write(State{State: "starting"}); err != nil {
		refuse(w, 500, err.Error())
		return
	}
	s.inbox, s.port = inboxAt(in.InboxPort), in.InboxPort
	go s.begin(in)
	answer(w, 202, map[string]string{"state": "starting"})
}

func (s *server) getState(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	port, notes := s.port, s.notes
	s.mu.Unlock()
	now := s.state.read()
	now.Notes = notes
	if now.Step == firstWords {
		now.Step = "" // only the hooks need to know
	}
	now.Helpers = false
	now.Thread, now.Phase = threadOf(s.home)
	now.Questions, now.Talk = questions(port)
	now.Terminal = s.terminal.open.Load() > 0
	runs := commandRuns(s.proc, 3*time.Second)
	if now.State == "idle" && runs {
		now.State = "works"
	}
	now.Busy = runs || now.Terminal || now.State == "works" || now.State == "starting"
	answer(w, 200, now)
}

// goesOn runs Claude Code with the first words. A person can end it in the terminal, and must not lose the session by that: it
// starts again in the same conversation, so that an answer in the Inbox reaches it. Only one that ends at once waits for a key.
const goesOn = `words=$1; shift
began=$SECONDS
claude "$@" -- "$words"
while :; do
  if [ $((SECONDS - began)) -lt 5 ]; then
    printf '\nClaude Code has ended. Press Enter to go on in the same conversation. ' && read -r _ || exit
  else
    printf '\nClaude Code has ended. It starts again in the same conversation.\n'
  fi
  began=$SECONDS
  claude --continue "$@"
done`

// begin does the steps of a start, one after the other. The last one hands over to the hooks of Claude Code.
func (s *server) begin(in Start) {
	top := filepath.Join(s.home, "work", in.Project)
	// With several repos the session stands above them, and with one inside it.
	work := top
	if len(in.Repos) == 1 {
		work = filepath.Join(top, in.Repos[0].Folder)
	}
	type step struct {
		name string
		do   func(ctx context.Context) error
	}
	steps := []step{{"author", s.author}}
	for _, r := range in.Repos {
		steps = append(steps, step{"clone " + r.Folder, func(ctx context.Context) error {
			_, err := s.run(ctx, s.home, "git", "clone", "--quiet", "--", r.URL, filepath.Join(top, r.Folder))
			return err
		}})
	}
	steps = append(steps, step{"claude", s.fetchClaude})
	for _, r := range in.Repos {
		steps = append(steps, step{"setup " + r.Folder, func(ctx context.Context) error { return s.setUp(ctx, r.Folder, filepath.Join(top, r.Folder)) }})
	}
	steps = append(steps, step{"inbox", func(ctx context.Context) error {
		if in.InboxURL != "" {
			if err := set(filepath.Join(s.home, ".plannotator", "config.json"), "inboxPublicUrl", in.InboxURL); err != nil {
				return err
			}
		}
		_, err := s.run(ctx, s.home, "plannotator", "inbox", "--open", "--no-connect")
		return err
	}}, step{"session", func(ctx context.Context) error {
		if err := trust(filepath.Join(s.home, ".claude.json"), work); err != nil {
			return err
		}
		argv := []string{"tmux", "new-session", "-d", "-s", "towpath", "-x", "160", "-y", "48", "-c", work,
			"bash", "-c", goesOn, "session", s.firstWords(in), "--permission-mode", "auto"}
		if in.Model != "" {
			argv = append(argv, "--model", in.Model)
		}
		_, err := s.run(ctx, work, argv...)
		return err
	}})
	os.Setenv("PLANNOTATOR_MACHINE_NAME", in.Project)
	os.Setenv("PLANNOTATOR_INBOX_PORT", strconv.Itoa(in.InboxPort))
	for _, step := range steps {
		if step.name == "session" {
			// From here on the hooks write the state, and the first one may come before tmux is back.
			if err := s.state.write(State{State: "works", Step: firstWords}); err != nil {
				log.Print(err)
			}
		}
		began := time.Now()
		ctx, cancel := context.WithTimeout(context.Background(), 15*time.Minute)
		err := step.do(ctx)
		cancel()
		if err != nil {
			log.Printf("step %s: %v", step.name, err)
			if err := s.state.write(State{State: "failed", Step: step.name, Error: err.Error()}); err != nil {
				log.Print(err)
			}
			return
		}
		log.Printf("step %s took %s", step.name, time.Since(began).Round(time.Millisecond))
	}
}

// author tells git who commits here: the account that pushes. GitHub knows it by an address that is not the person's own.
// Without an account nothing leaves the sandbox, and a commit only needs some name.
func (s *server) author(ctx context.Context) error {
	name, mail := "Towpath", "towpath@localhost"
	var me struct {
		ID          int64
		Login, Name string
	}
	if _, err := s.get(ctx, s.api+"/user", true, &me); err == nil && me.Login != "" {
		name, mail = cmp.Or(me.Name, me.Login), fmt.Sprintf("%d+%s@users.noreply.github.com", me.ID, me.Login)
	}
	if _, err := s.run(ctx, s.home, "git", "config", "--global", "user.name", name); err != nil {
		return err
	}
	_, err := s.run(ctx, s.home, "git", "config", "--global", "user.email", mail)
	return err
}

// setUp runs the command with which a repo wants to be prepared. When it fails, the session starts all the same, and is
// told: it can often mend that itself.
func (s *server) setUp(ctx context.Context, name, folder string) error {
	// The program that knows towpath.toml reads it from the main branch, and says nothing when there is no such command.
	line, err := s.run(ctx, folder, "python3", filepath.Join(s.home, ".claude/skills/towpath-guards/repo.py"), "setup")
	line = strings.TrimSpace(line)
	if err == nil && line != "" {
		_, err = s.run(ctx, folder, "bash", "-c", line)
	}
	if err != nil {
		note := fmt.Sprintf("The setup of %s failed: %v", name, err)
		log.Print(note)
		s.mu.Lock()
		s.notes = append(s.notes, note)
		s.mu.Unlock()
	}
	return nil
}

func (s *server) firstWords(in Start) string {
	s.mu.Lock()
	defer s.mu.Unlock()
	words := "/towpath-idea " + in.Idea
	for _, n := range s.notes {
		words += "\n\n(From the program that started this session: " + n + ")"
	}
	return words
}

// fetchClaude gets Claude Code from its makers. It is not in the image, because Towpath may not pass it on.
func (s *server) fetchClaude(ctx context.Context) error {
	if _, err := exec.LookPath("claude"); err == nil {
		return nil
	}
	version := os.Getenv("CLAUDE_VERSION")
	if version == "" {
		return errors.New("CLAUDE_VERSION is not set")
	}
	_, err := s.run(ctx, s.home, "npm", "install", "--global", "--no-fund", "--no-audit", "--loglevel=error", "@anthropic-ai/claude-code@"+version)
	return err
}

// set changes one setting in a file of JSON.
func set(file, name string, value any) error {
	all := map[string]any{}
	if data, err := os.ReadFile(file); err == nil {
		if err := json.Unmarshal(data, &all); err != nil {
			return fmt.Errorf("%s: %w", file, err)
		}
	}
	all[name] = value
	data, err := json.Marshal(all)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(file), 0o700); err != nil {
		return err
	}
	return os.WriteFile(file, data, 0o600)
}

// trust notes that the person trusts the folder, because nobody can answer Claude Code's question about it here.
func trust(file, folder string) error {
	all := map[string]any{}
	if data, err := os.ReadFile(file); err == nil {
		if err := json.Unmarshal(data, &all); err != nil {
			return fmt.Errorf("%s: %w", file, err)
		}
	}
	projects, _ := all["projects"].(map[string]any)
	if projects == nil {
		projects = map[string]any{}
	}
	projects[folder] = map[string]any{"hasTrustDialogAccepted": true, "hasCompletedProjectOnboarding": true}
	all["projects"], all["hasCompletedOnboarding"] = projects, true
	data, err := json.Marshal(all)
	if err != nil {
		return err
	}
	return os.WriteFile(file, data, 0o600)
}

var offerForm = regexp.MustCompile(`plannotator://\S+`)

// offer makes a code with which the Inbox of the cluster can link to this one. It holds for ten minutes.
func (s *server) offer(w http.ResponseWriter, r *http.Request) {
	out, err := s.run(r.Context(), s.home, "plannotator", "inbox", "link", "--offer")
	code := offerForm.FindString(out)
	if err != nil || code == "" {
		log.Printf("offer: %v", err)
		refuse(w, 502, "the Inbox of the sandbox gave no link code")
		return
	}
	answer(w, 200, map[string]string{"code": code})
}

func (s *server) toInbox(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	to := s.inbox
	s.mu.Unlock()
	if to == nil {
		refuse(w, 503, "no thread was started here")
		return
	}
	to.ServeHTTP(w, r)
}

// inboxAt passes a request on as if it came from this computer, which is what a link over loopback is. The Inbox takes no
// request that names a proxy on its way.
func inboxAt(port int) http.Handler {
	host := at("localhost", port)
	return &httputil.ReverseProxy{
		FlushInterval: -1, // its stream of events must not wait for more
		Rewrite: func(p *httputil.ProxyRequest) {
			p.SetURL(&url.URL{Scheme: "http", Host: at("127.0.0.1", port)})
			p.Out.Host = host
			for name := range p.Out.Header {
				if l := strings.ToLower(name); l == "via" || l == "forwarded" || l == "x-real-ip" || strings.HasPrefix(l, "x-forwarded-") || strings.HasPrefix(l, "ate-") || strings.HasPrefix(l, "x-envoy-") {
					p.Out.Header.Del(name)
				}
			}
		},
	}
}

func at(host string, port int) string { return host + ":" + strconv.Itoa(port) }

// command runs a program. Its error holds the last lines that the program printed.
func command(ctx context.Context, dir string, argv ...string) (string, error) {
	c := exec.CommandContext(ctx, argv[0], argv[1:]...)
	c.Dir = dir
	// A program that it leaves behind, such as the Inbox, keeps the pipes open. So its output goes to files.
	out, err := os.CreateTemp("", "inside-*")
	if err != nil {
		return "", err
	}
	defer os.Remove(out.Name())
	defer out.Close()
	c.Stdout, c.Stderr = out, out
	runErr := c.Run()
	data, err := os.ReadFile(out.Name())
	if err != nil {
		return "", err
	}
	if runErr == nil {
		return string(data), nil
	}
	lines := strings.Split(strings.TrimSpace(string(data)), "\n")
	return string(data), fmt.Errorf("%s: %w: %s", argv[0], runErr, strings.Join(lines[max(0, len(lines)-5):], "\n"))
}
