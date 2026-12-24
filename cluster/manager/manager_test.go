package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// fake stands for the cluster. Each sandbox answers as `inside` would.
type fake struct {
	mu    sync.Mutex
	awake map[string]bool
	state string
	wakes int
	fail  string // the path that a sandbox refuses
}

func (f *fake) Create(_ context.Context, n string) error { return f.set(n, false) }
func (f *fake) Sleep(_ context.Context, n string) error  { return f.set(n, false) }
func (f *fake) Wake(_ context.Context, n string) error {
	f.mu.Lock()
	f.wakes++
	f.mu.Unlock()
	return f.set(n, true)
}
func (f *fake) set(n string, on bool) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.awake[n] = on
	return nil
}
func (f *fake) Delete(_ context.Context, n string) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	delete(f.awake, n)
	return nil
}
func (f *fake) Awake(context.Context) (map[string]bool, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	out := map[string]bool{}
	for n, on := range f.awake {
		out[n] = on
	}
	return out, nil
}
func (f *fake) say(s string)       { f.mu.Lock(); defer f.mu.Unlock(); f.state = s }
func (f *fake) woken() int         { f.mu.Lock(); defer f.mu.Unlock(); return f.wakes }
func (f *fake) runs(n string) bool { f.mu.Lock(); defer f.mu.Unlock(); return f.awake[n] }
func (f *fake) Do(n string, r *http.Request) (*http.Response, error) {
	f.mu.Lock()
	state, on, fail := f.state, f.awake[n], f.fail
	f.mu.Unlock()
	if !on {
		return nil, errors.New("asked a sandbox that sleeps, which would wake it")
	}
	body, code := io.ReadCloser(io.NopCloser(strings.NewReader("{}"))), 200
	switch {
	case fail != "" && r.URL.Path == fail:
		code = 400
	case r.URL.Path == "/state":
		body = io.NopCloser(strings.NewReader(fmt.Sprintf(`{"state":%q,"busy":%t}`, state, state == "works" || state == "starting")))
	case r.URL.Path == "/offer":
		body = io.NopCloser(strings.NewReader(`{"code":"plannotator://x"}`))
	case strings.HasSuffix(r.URL.Path, "/events"):
		in, out := io.Pipe()
		go func() { <-r.Context().Done(); out.CloseWithError(r.Context().Err()) }()
		go func() { _, _ = out.Write([]byte("hello\n")) }()
		body = in
	}
	return &http.Response{StatusCode: code, Header: http.Header{}, Body: body, Request: r}, nil
}

// fakeHub stands for the Inbox that the person reads.
type fakeHub struct{ held atomic.Bool }

func (*fakeHub) Link(context.Context, string, int) error { return nil }
func (h *fakeHub) Held(int) (bool, error)                { return h.held.Load(), nil }

type doors struct {
	mu  sync.Mutex
	all map[int]*httptest.Server
}

func (d *doors) listen(port int, h http.Handler) error {
	d.mu.Lock()
	defer d.mu.Unlock()
	if d.all[port] != nil {
		return errors.New("this port is taken")
	}
	d.all[port] = httptest.NewServer(h)
	return nil
}

func setUp(t *testing.T, f *fake, dir string, idle time.Duration) (*Manager, *doors) {
	t.Helper()
	d := &doors{all: map[int]*httptest.Server{}}
	m, err := NewManager(f, &fakeHub{}, dir, idle, d.listen)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		for _, l := range m.all() {
			l.cancel()
		}
		for _, s := range d.all {
			s.Close()
		}
	})
	return m, d
}

func one(t *testing.T, idle time.Duration) (*fake, *Manager, *live, string) {
	t.Helper()
	f := &fake{awake: map[string]bool{}, state: "works"}
	m, d := setUp(t, f, t.TempDir(), idle)
	th, err := m.Start(context.Background(), "https://github.com/o/r", "x", "")
	if err != nil {
		t.Fatal(err)
	}
	return f, m, m.threads[th.ID], d.all[th.Port].URL + "/api/inbox/device"
}

func (m *Manager) mustLook(t *testing.T, l *live) {
	t.Helper()
	if err := m.look(context.Background(), l); err != nil {
		t.Fatal(err)
	}
}

func get(method, url string) error {
	req, _ := http.NewRequest(method, url, nil)
	// Without this Go sends a GET again when the connection was cut.
	res, err := (&http.Client{Transport: &http.Transport{DisableKeepAlives: true}}).Do(req)
	if err == nil {
		res.Body.Close()
	}
	return err
}

func TestSleepsOnlyWhenIdle(t *testing.T) {
	f, m, l, _ := one(t, 20*time.Millisecond)
	for _, busy := range []string{"works", "starting"} {
		f.say(busy)
		time.Sleep(30 * time.Millisecond)
		m.mustLook(t, l)
		if !f.runs(l.ID) {
			t.Errorf("fell asleep while %q", busy)
		}
	}
	f.say("idle")
	m.mustLook(t, l)
	if !f.runs(l.ID) {
		t.Error("fell asleep at once")
	}
	time.Sleep(30 * time.Millisecond)
	m.mustLook(t, l)
	if f.runs(l.ID) {
		t.Error("does not fall asleep")
	}
	if !l.Linked {
		t.Error("its Inbox was not linked")
	}
}

func TestWhatWakes(t *testing.T) {
	f, m, l, url := one(t, 0)
	f.say("idle")
	m.mustLook(t, l)
	was := f.woken()
	for _, knock := range []string{"/health", "/events", "/threads", "/decisions", "/threads/msg_1/attachments"} {
		if get("GET", url+knock) == nil {
			t.Error(knock, "got an answer from a session that sleeps")
		}
	}
	if f.woken() != was {
		t.Fatal("a knock woke the session")
	}
	if err := get("GET", url+"/threads/msg_1"); err != nil || f.woken() != was+1 {
		t.Error("opening a thread does not wake the session:", err)
	}
	m.mustLook(t, l)
	if f.runs(l.ID) {
		t.Fatal("still awake")
	}
	if err := get("POST", url+"/messages/msg_1/reply"); err != nil || f.woken() != was+2 {
		t.Error("an answer does not wake the session:", err)
	}
}

func TestWindowLeftOpen(t *testing.T) {
	var w window
	at := time.Now()
	after := func(s float64) time.Time { return at.Add(time.Duration(s * float64(time.Second))) }
	if !w.read("/threads/a", true, after(-300)) {
		t.Error("a thread that is opened does not count as a person who reads")
	}
	if w.read("/threads/a", true, after(-1)) {
		t.Error("a window that stayed open keeps the session awake")
	}
	w.sleep(at)
	for s := 1.7; s < 60; s += 5 {
		if w.read("/threads/a", false, after(s)) {
			t.Fatalf("a window that stayed open woke the session after %.1f s", s)
		}
	}
	if !w.read("/threads/b", false, after(60)) {
		t.Error("another thread does not wake the session")
	}
	if !w.read("/threads/a", false, after(90)) {
		t.Error("opened anew, it does not wake the session")
	}
	var fresh window
	fresh.read("/threads/a", true, after(-300))
	fresh.sleep(at)
	if !fresh.read("/threads/a", false, after(3600)) {
		t.Error("read once before the sleep and opened an hour later, it does not wake the session")
	}
}

func TestSleepEndsStreams(t *testing.T) {
	f, m, l, url := one(t, 0)
	res, err := http.Get(url + "/events")
	if err != nil {
		t.Fatal(err)
	}
	defer res.Body.Close()
	buf := make([]byte, 6)
	if _, err := io.ReadFull(res.Body, buf); err != nil {
		t.Fatal("the stream waits for more before it passes on what is there:", err)
	}
	f.say("idle")
	m.mustLook(t, l)
	done := make(chan struct{})
	go func() { _, _ = io.ReadAll(res.Body); close(done) }()
	select {
	case <-done:
	case <-time.After(3 * time.Second):
		t.Error("the stream stays open after the session fell asleep")
	}
}

func TestStartLeavesNothingBehind(t *testing.T) {
	f := &fake{awake: map[string]bool{}, fail: "/start"}
	m, _ := setUp(t, f, t.TempDir(), time.Hour)
	if _, err := m.Start(context.Background(), "x", "y", ""); err == nil || !strings.Contains(err.Error(), "/start") {
		t.Error(err)
	}
	if len(f.awake) != 0 || len(m.all()) != 0 {
		t.Error("left behind:", f.awake, m.all())
	}
}

func TestStartsAtOnceGetPortsOfTheirOwn(t *testing.T) {
	f := &fake{awake: map[string]bool{}, state: "works"}
	m, d := setUp(t, f, t.TempDir(), time.Hour)
	var wg sync.WaitGroup
	for range 5 {
		wg.Add(1)
		go func() {
			defer wg.Done()
			if _, err := m.Start(context.Background(), "x", "y", ""); err != nil {
				t.Error(err)
			}
		}()
	}
	wg.Wait()
	if len(d.all) != 5 {
		t.Error("ports:", len(d.all))
	}
}

func TestKnowsItsThreadsAfterARestart(t *testing.T) {
	f, dir := &fake{awake: map[string]bool{}, state: "idle"}, t.TempDir()
	m, _ := setUp(t, f, dir, 0)
	a, _ := m.Start(context.Background(), "x", "a", "")
	m.mustLook(t, m.threads[a.ID])
	b, _ := m.Start(context.Background(), "x", "b", "")
	again, _ := setUp(t, f, dir, 0)
	all := again.all()
	if len(all) != 2 || all[0].ID != a.ID || all[0].awake || !all[0].Linked || all[1].ID != b.ID || !all[1].awake || all[1].Port != b.Port {
		t.Errorf("%+v", all)
	}
}

func TestHeldAnswerWakes(t *testing.T) {
	f, m, l, url := one(t, 0)
	f.say("idle")
	m.mustLook(t, l)
	was := f.woken()
	if get("GET", url+"/health") == nil || f.woken() != was {
		t.Fatal("a knock woke the session")
	}
	m.hub.(*fakeHub).held.Store(true)
	if err := get("GET", url+"/health"); err != nil || f.woken() != was+1 {
		t.Error("an answer that waits does not wake the session:", err)
	}
}

func TestHeld(t *testing.T) {
	dir := t.TempDir()
	write := func(name, text string) {
		t.Helper()
		if err := errors.Join(os.MkdirAll(filepath.Dir(filepath.Join(dir, name)), 0o700), os.WriteFile(filepath.Join(dir, name), []byte(text), 0o600)); err != nil {
			t.Fatal(err)
		}
	}
	held := func(port int) bool {
		t.Helper()
		yes, err := inbox(dir).Held(port)
		if err != nil {
			t.Fatal(err)
		}
		return yes
	}
	if held(4101) {
		t.Error("held without a link")
	}
	write("inbox/machines.json", `{"v":1,"links":[{"id":"ibx_a","transport":{"url":"http://localhost:4101"}},{"id":"ibx_b","transport":{"url":"http://localhost:4102"}}]}`)
	if held(4101) {
		t.Error("held without an outbox")
	}
	entry := func(key, route, state string) string {
		return fmt.Sprintf(`{"key":%q,"route":%q,"state":%q}`+"\n", key, route, state)
	}
	for _, c := range []struct {
		name, text string
		want       bool
	}{
		{"an answer that waits", entry("1", "messages/m/picks", "queued"), true},
		{"one that left and got no reply", entry("1", "messages/m/reply", "queued") + entry("1", "messages/m/reply", "sending"), true},
		{"one that arrived", entry("1", "messages/m/reply", "queued") + entry("1", "messages/m/reply", "delivered"), false},
		{"one arrived and the next waits", entry("1", "messages/m/picks", "delivered") + entry("2", "messages/m/reply", "queued"), true},
		{"taken back", entry("1", "messages/m/reply", "queued") + entry("1", "messages/m/reply", "cancelled"), false},
		{"only seen", entry("1", "threads/m/seen", "queued"), false},
		{"a torn last line", entry("1", "messages/m/reply", "queued") + `{"key":"1","route":"messages/m/re`, true},
	} {
		write("inbox/outbox/ibx_a.jsonl", c.text)
		if held(4101) != c.want {
			t.Errorf("%s: held is %t", c.name, !c.want)
		}
		if held(4102) {
			t.Errorf("%s: counts for another thread", c.name)
		}
	}
	write("inbox/machines.json", `{`)
	if _, err := inbox(dir).Held(4101); err == nil {
		t.Error("no word about links that cannot be read")
	}
}
