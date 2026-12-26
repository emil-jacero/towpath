package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"io"
	"maps"
	"net"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"
	"time"
)

func (s *memory) Projects(context.Context) ([]Project, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return slices.Collect(maps.Values(s.projects)), nil
}
func (s *memory) SaveChecked(_ context.Context, name string, c Checked) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	p := s.projects[name]
	p.Checked = c
	s.projects[name] = p
	return nil
}
func (s *memory) SaveProject(_ context.Context, p Project) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if now, there := s.projects[p.Name]; there && now.Version != p.Version {
		return Newer{now}
	}
	p.Version += "+"
	s.projects[p.Name] = p
	return nil
}
func (s *memory) RemoveProject(context.Context, string) error { return nil }
func (s *memory) AddThread(_ context.Context, t Thread) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	t.Began = time.Now()
	s.threads[t.Name] = t
	return nil
}
func (s *memory) CloseThread(context.Context, string) error { return nil }

// purse stands for the Secrets and the notes about them.
type purse struct {
	noted []Account
	kept  map[string]string
}

func (p *purse) Accounts(context.Context) ([]Account, error) { return p.noted, nil }
func (p *purse) SaveAccount(_ context.Context, a Account, token string) error {
	p.noted, p.kept[a.Name] = append(p.noted, a), token
	return nil
}
func (p *purse) RemoveAccount(context.Context, string) error { return nil }

// byHeader stands for Tailscale, which knows who is calling.
func byHeader(r *http.Request) (string, error) {
	if who := r.Header.Get("X-Test-Caller"); who != "" {
		return who, nil
	}
	return "", errors.New("a device without a person")
}

// pageOf gives the page at one of its two doors: the tailnet of an owner, or loopback.
func pageOf(w *world, owner string) (*web, *httptest.Server) {
	page := &web{Manager: w.Manager, computers: &computers{}, accounts: &purse{kept: map[string]string{}}, owner: owner, open: owner == "", gotty: w.TempDir()}
	door := page.onLoopback("1")
	if owner != "" {
		door = page.onTailnet(byHeader, "1")
	}
	s := httptest.NewServer(door.page)
	w.Cleanup(s.Close)
	return page, s
}

func send(t *testing.T, method, url, body string, head ...string) (int, string) {
	t.Helper()
	req, _ := http.NewRequest(method, url, strings.NewReader(body))
	for i := 0; i < len(head); i += 2 {
		if head[i] == "Host" {
			req.Host = head[i+1]
		} else {
			req.Header.Add(head[i], head[i+1])
		}
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer res.Body.Close()
	data, _ := io.ReadAll(res.Body)
	return res.StatusCode, string(data)
}

func TestWhoMayComeIn(t *testing.T) {
	w := build(t)
	_, owned := pageOf(w, "me@example.org")
	_, local := pageOf(w, "")
	shut := httptest.NewServer((&web{Manager: w.Manager, owner: "me@example.org"}).local(http.NotFoundHandler()))
	defer shut.Close()
	nobodys := httptest.NewServer((&web{Manager: w.Manager}).owned(func(*http.Request) (string, error) { return "", nil }, http.NotFoundHandler()))
	defer nobodys.Close()
	start := `{"Project":"house","Idea":"a door"}`
	ws := []string{"Connection", "Upgrade", "Upgrade", "websocket"}
	me := []string{"X-Test-Caller", "me@example.org"}
	for _, c := range []struct {
		why, method, url string
		want             int
		head             []string
	}{
		{"the owner", "GET", owned.URL + "/", 200, me},
		{"nobody", "GET", owned.URL + "/", 403, nil},
		{"somebody else", "GET", owned.URL + "/api/state", 403, []string{"X-Test-Caller", "you@example.org"}},
		{"who only writes that they are the owner", "GET", owned.URL + "/api/state", 403, []string{"Tailscale-User-Login", "me@example.org"}},
		{"loopback, when only the tailnet is open", "GET", shut.URL + "/", 403, me},
		{"a tailnet without an owner", "GET", nobodys.URL + "/", 403, nil},
		{"the owner writes", "POST", owned.URL + "/api/threads", 201, me},
		{"the owner writes from our page", "POST", owned.URL + "/api/threads", 201, append([]string{"Origin", owned.URL}, me...)},
		{"another page writes", "POST", owned.URL + "/api/threads", 403, append([]string{"Origin", "https://evil.example"}, me...)},
		{"the Inbox beside it writes", "POST", owned.URL + "/api/threads", 403, append([]string{"Sec-Fetch-Site", "same-site"}, me...)},
		{"another page opens a terminal", "GET", owned.URL + "/terminal/t/ws", 403, append(append([]string{"Origin", "https://evil.example"}, me...), ws...)},
		{"no page opens a terminal", "GET", owned.URL + "/terminal/t/ws", 403, append(slices.Clone(me), ws...)},
		{"our page opens one of a thread that is not there", "GET", owned.URL + "/terminal/t/ws", 404, append(append([]string{"Origin", owned.URL}, me...), ws...)},
		{"this computer", "GET", local.URL + "/", 200, nil},
		{"a name that points here", "GET", local.URL + "/api/state", 403, []string{"Host", "evil.example"}},
	} {
		body := ""
		if c.method == "POST" {
			body = start
		}
		if code, said := send(t, c.method, c.url, body, c.head...); code != c.want {
			t.Errorf("%s: %d, wanted %d: %s", c.why, code, c.want, said)
		}
	}
}

func TestLaterSaveIsRefusedAndShowsTheNewer(t *testing.T) {
	w := build(t)
	_, s := pageOf(w, "")
	if code, said := send(t, "PUT", s.URL+"/api/projects/house", `{"Version":"","Account":"o","Repos":[{"name":"o/r","folder":"r"}]}`); code != 200 {
		t.Fatal(code, said)
	}
	code, said := send(t, "PUT", s.URL+"/api/projects/house", `{"Version":"","Account":"x","Repos":[]}`)
	if code != 409 || !strings.Contains(said, `"account":"o"`) {
		t.Error(code, said)
	}
}

func TestTokenIsNeverSaidAgain(t *testing.T) {
	w := build(t)
	page, s := pageOf(w, "")
	hub := httptest.NewServer(http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Authorization") != "Bearer ghp_good" {
			rw.WriteHeader(401)
			return
		}
		rw.Header().Set("github-authentication-token-expiration", "2027-03-01 10:00:00 UTC")
		_, _ = io.WriteString(rw, `{"login":"Octo"}`)
	}))
	defer hub.Close()
	page.github = hub.URL
	claude := "sk-ant-oat01-" + strings.Repeat("a", 40)
	for _, c := range []struct {
		kind, token string
		want        int
	}{{"claude", claude, 200}, {"claude", "sk-ant-api03-secret", 422}, {"github", " ghp_good\n", 200}, {"github", "ghp_bad", 422}, {"github", "two words", 422}} {
		body, _ := json.Marshal(map[string]string{"Token": c.token})
		code, said := send(t, "PUT", s.URL+"/api/accounts/"+c.kind, string(body))
		if code != c.want || strings.Contains(said, strings.TrimSpace(c.token)) {
			t.Errorf("%s: %d %s", c.token, code, said)
		}
	}
	// A body that cannot be read must not come back in an error either.
	if code, said := send(t, "PUT", s.URL+"/api/accounts/claude", `{"Token":"x","sk-ant-oat01-secret":1}`); code != 400 || strings.Contains(said, "secret") {
		t.Error(code, said)
	}
	kept := page.accounts.(*purse)
	if kept.kept[""] != claude || kept.kept["Octo"] != "ghp_good" || kept.noted[1].Ends.Year() != 2027 {
		t.Errorf("%+v", kept)
	}
	if _, said := send(t, "GET", s.URL+"/api/state", ""); strings.Contains(said, "ghp_") || strings.Contains(said, "sk-ant") {
		t.Error(said)
	}
}

func TestTerminalReachesTheSessionAndNothingElse(t *testing.T) {
	w := build(t)
	_, s := pageOf(w, "")
	l := w.thread()
	seen := make(chan *http.Request, 1)
	inside := httptest.NewServer(http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		seen <- r
		conn, buf, _ := rw.(http.Hijacker).Hijack()
		defer conn.Close()
		_, _ = buf.WriteString("HTTP/1.1 101 Switching Protocols\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n\r\n")
		_ = buf.Flush()
		line, _ := buf.ReadString('\n')
		_, _ = buf.WriteString("heard " + line)
		_ = buf.Flush()
		_, _ = buf.ReadString('\n')
	}))
	defer inside.Close()
	w.box.passes = func(r *http.Request) (*http.Response, error) {
		r = r.Clone(r.Context())
		r.URL.Host = strings.TrimPrefix(inside.URL, "http://")
		return http.DefaultTransport.RoundTrip(r)
	}
	if code, said := send(t, "POST", s.URL+"/api/threads/"+l.Name+"/terminal", ""); code != 200 || !strings.Contains(said, "true") {
		t.Fatal(code, said)
	}
	host := strings.TrimPrefix(s.URL, "http://")
	conn, err := net.Dial("tcp", host)
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	_ = conn.SetDeadline(time.Now().Add(5 * time.Second))
	_, _ = io.WriteString(conn, "GET /terminal/"+l.Name+"/ws HTTP/1.1\r\nHost: "+host+"\r\nOrigin: "+s.URL+"\r\nCookie: a=b\r\nConnection: Upgrade\r\nUpgrade: websocket\r\n\r\n")
	in := bufio.NewReader(conn)
	if res, err := http.ReadResponse(in, nil); err != nil || res.StatusCode != 101 {
		t.Fatal(res, err)
	}
	_, _ = io.WriteString(conn, "ls\n")
	if line, _ := in.ReadString('\n'); line != "heard ls\n" {
		t.Errorf("%q", line)
	}
	if r := <-seen; r.URL.Path != "/terminal/ws" || r.Header.Get("Cookie") != "" || r.Header.Get("Origin") != "" {
		t.Error(r.URL, r.Header)
	}
	// When the session falls asleep, the connection ends.
	w.moves.Lock()
	err = w.sleep(context.Background(), l, func() bool { return true })
	w.moves.Unlock()
	if err != nil {
		t.Fatal(err)
	}
	if _, err := in.ReadString('\n'); err == nil {
		t.Error("the terminal is still open")
	}
}

func TestProjectIsLookedAtOnceForEachVersion(t *testing.T) {
	w := build(t)
	w.box.said = `[{"name":"o/r","clone":true,"push":false,"guarded":"no"}]`
	house := func() Project { p, _, _ := w.kept.Project(context.Background(), "house"); return p }
	w.kept.projects["house"] = Project{Name: "house", Version: "1", Repos: []Repo{{"o/r", "r"}}}
	turn := func() {
		t.Helper()
		w.turns(1)
		for end := time.Now().Add(5 * time.Second); time.Now().Before(end); time.Sleep(time.Millisecond) {
			w.Manager.mu.Lock()
			done := w.check.place == asleep
			w.Manager.mu.Unlock()
			if done {
				return
			}
		}
		t.Fatal("the check does not end")
	}
	turn()
	if c := house().Checked; c.Version != "1" || len(c.Repos) != 1 || !c.Repos[0].Clone {
		t.Fatalf("%+v", c)
	}
	first := house().Checked.At
	turn()
	if house().Checked.At != first {
		t.Error("it was looked at again without a reason")
	}
	w.Recheck("house")
	turn()
	if house().Checked.At == first {
		t.Error("it was not looked at again")
	}
	if n := len(w.box.awake); n != 0 {
		t.Errorf("%d sandboxes are left", n)
	}
	// What a check left behind that was cut off goes.
	_ = w.box.set("c-old", true)
	w.turns(1)
	if found, _ := w.box.Look(context.Background()); len(found) != 0 {
		t.Error(found)
	}
}

func TestWallsAreTriedInASandboxOfTheirOwn(t *testing.T) {
	w := build(t)
	_, s := pageOf(w, "")
	try := func(body string) (int, string) { return send(t, "POST", s.URL+"/api/walls", body) }
	if code, said := try(`{"targets":["a:1"]}`); code != 200 || said == "" {
		t.Error(code, said)
	}
	if n := len(w.box.awake); n != 0 || w.check.place != asleep {
		t.Errorf("%d sandboxes are left, and the check has place %d", n, w.check.place)
	}
	w.box.fail = "/walls"
	if code, _ := try(`{"targets":["a:1"]}`); code == 200 || len(w.box.awake) != 0 {
		t.Error("a try that failed gave", code, "and left", w.box.awake)
	}
	w.box.fail = ""
	l := w.thread()
	w.says(l, "works")
	w.turns(1)
	if code, said := try(`{"thread":"` + l.Name + `"}`); code != 200 {
		t.Error("in the sandbox of a thread:", code, said)
	}
	if code, said := try(`{"thread":"nobody"}`); code == 200 || !strings.Contains(said, "not open") {
		t.Error(code, said)
	}
	w.check.place = working
	if code, said := try(`{}`); code == 200 || !strings.Contains(said, "all places are taken") {
		t.Error("two at once:", code, said)
	}
	w.check.place = asleep
}

func TestTryAgain(t *testing.T) {
	w := build(t)
	l := w.thread()
	was := l.Status.Sandbox
	fails := func(step string) {
		w.Manager.mu.Lock()
		l.doing = Doing{State: Failed, Step: step, Error: "no"}
		w.Manager.mu.Unlock()
	}
	fails("turn")
	if err := w.Retry(context.Background(), l.Name); err == nil {
		t.Error("a session with work in it was thrown away")
	}
	fails("")
	if err := w.Retry(context.Background(), l.Name); err == nil {
		t.Error("nobody knows why it failed, and its work was thrown away")
	}
	fails("clone r")
	if err := w.Retry(context.Background(), l.Name); err != nil {
		t.Fatal(err)
	}
	w.turns(2)
	now := w.state(l)
	if now.Sandbox == was || now.Sandbox == "" || now.State == Failed || now.Error != "" {
		t.Errorf("%+v", now)
	}
	fails("sandbox")
	if err := w.Retry(context.Background(), l.Name); err != nil {
		t.Fatal(err)
	}
	w.turns(2)
	if s := w.state(l); s.Sandbox != now.Sandbox {
		t.Error("the sandbox with the work in it was thrown away")
	}
}

func TestThreadName(t *testing.T) {
	for idea, want := range map[string]string{"Tell me, in ONE word: what's here?": "tell-me-in-one-word-what-s-", "ÅÄÖ 日本": "thread-", "a": "a-", strings.Repeat("x", 80): "thread-"} {
		if got := threadName(idea); !strings.HasPrefix(got, want) || len(got) != len(want)+5 {
			t.Errorf("%q: %s", idea, got)
		}
	}
}

func TestInboxBehindTheLogin(t *testing.T) {
	w := build(t)
	page, _ := pageOf(w, "me@example.org")
	var got *http.Request
	inbox := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) { got = r }))
	defer inbox.Close()
	port := inbox.URL[strings.LastIndex(inbox.URL, ":")+1:]
	door := httptest.NewServer(page.onTailnet(byHeader, port).inbox)
	defer door.Close()
	me := []string{"X-Test-Caller", "me@example.org", "Tailscale-User-Login", "x", "Tailscale-Headers-Info", "x", "X-Forwarded-For", "100.1.1.1", "Origin", door.URL}
	if code, said := send(t, "POST", door.URL+"/api/inbox/threads/x/reply", "{}", me...); code != 200 {
		t.Fatal(code, said)
	}
	if got.Host != "localhost:"+port || got.Header.Get("Origin") != "http://localhost:"+port || got.Header.Get("X-Forwarded-For")+got.Header.Get("Tailscale-User-Login")+got.Header.Get("Tailscale-Headers-Info") != "" {
		t.Error(got.Host, got.Header)
	}
	for _, path := range []string{"/mcp", "/api/inbox/device/threads", "/api/inbox/control/x", "/api/inbox/bridge", "/api/inbox/./device/pair", "//mcp"} {
		if code, _ := send(t, "GET", door.URL+path, "", me...); code != 403 {
			t.Error(path, code)
		}
	}
	got = nil
	if code, _ := send(t, "GET", door.URL+"/", ""); code != 403 || got != nil {
		t.Error("nobody came in", code)
	}
	here := httptest.NewServer(page.onLoopback(port).inbox) // only the tailnet is open
	defer here.Close()
	if code, _ := send(t, "GET", here.URL+"/", ""); code != 403 || got != nil {
		t.Error("the Inbox on loopback is open", code)
	}
}

func TestWhoComesWhileItIsAskedKeepsItAwake(t *testing.T) {
	w := build(t)
	l := w.thread()
	falls := func() {
		t.Helper()
		w.moves.Lock()
		defer w.moves.Unlock()
		if err := w.sleep(context.Background(), l, func() bool { return true }); err != nil {
			t.Fatal(err)
		}
	}
	w.box.asked = func() { w.answer(context.Background(), l, time.Now()) } // as a terminal does that opens now
	falls()
	w.are("somebody came", map[*live]place{l: working})
	w.box.asked = nil
	falls()
	w.are("nobody came", map[*live]place{l: asleep})
}
