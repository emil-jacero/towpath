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
	"slices"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

// fake stands for Substrate. Each sandbox answers as `inside` would.
type fake struct {
	mu    sync.Mutex
	awake map[string]bool
	state map[string]string // what the session does. None: idle
	got   []string          // the writes that reached a session
	full  bool
	fail  string // the path that a sandbox refuses
	odd   map[string]Found
	falls func() // what happens while a sandbox falls asleep
	said  string // what a check found
	asked func() // what happens while a session is asked what it does
	walls func() string
	mute  map[string]bool // it never says what it does
	acts  []string        // which sandbox was told to act as whom
	goes  func()          // what happens while a sandbox is removed

	reverted, vain int
	stays          bool // a sandbox cannot be removed
	// passes takes the connection of a terminal.
	passes func(r *http.Request) (*http.Response, error)
}

func (f *fake) Create(_ context.Context, n, _ string) error { return f.set(n, false) }
func (f *fake) Act(_ context.Context, n, account string) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.acts = append(f.acts, n+" "+account)
	return nil
}
func (f *fake) Sleep(ctx context.Context, n string) error {
	if f.falls != nil {
		f.falls()
	}
	if ctx.Err() != nil {
		f.leave(n, Found{Is: fallsAsleep})
		return ctx.Err()
	}
	f.leave(n, Found{})
	return f.set(n, false)
}
func (f *fake) Revert(_ context.Context, n string) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.odd[n].Is != broken {
		return errors.New("there is nothing to revert")
	}
	f.odd[n], f.awake[n] = Found{Saved: true}, false
	f.reverted++
	return nil
}
func (f *fake) Wake(_ context.Context, n string) error {
	if f.full {
		return errFull
	}
	if found, _ := f.Look(context.Background()); found[n].Is == broken {
		f.mu.Lock()
		f.vain++
		f.mu.Unlock()
		return errors.New("it is broken")
	}
	f.leave(n, Found{})
	return f.set(n, true)
}

// leave lets a sandbox be found in another state than awake or asleep.
func (f *fake) leave(n string, as Found) {
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.odd == nil {
		f.odd = map[string]Found{}
	}
	f.odd[n] = as
}
func (f *fake) set(n string, on bool) error {
	f.mu.Lock()
	defer f.mu.Unlock()
	f.awake[n] = on
	return nil
}
func (f *fake) Delete(_ context.Context, n string) error {
	if f.goes != nil {
		f.goes()
	}
	f.mu.Lock()
	defer f.mu.Unlock()
	if f.stays {
		return errors.New("not now")
	}
	delete(f.awake, n)
	return nil
}
func (f *fake) Look(context.Context) (map[string]Found, error) {
	f.mu.Lock()
	defer f.mu.Unlock()
	out := map[string]Found{}
	for n, on := range f.awake {
		out[n] = f.odd[n]
		if out[n].Is == sleeps && on {
			out[n] = Found{Is: runs}
		}
	}
	return out, nil
}
func (f *fake) Do(n string, r *http.Request) (*http.Response, error) {
	f.mu.Lock()
	state, on, fail, mute := f.state[n], f.awake[n], f.fail, f.mute[n]
	if on && r.Method == "POST" && strings.Contains(r.URL.Path, "/device/") {
		f.got = append(f.got, n+" "+r.URL.Path)
	}
	f.mu.Unlock()
	if r.Context().Err() != nil {
		return nil, r.Context().Err()
	}
	if !on {
		panic("asked a sandbox that sleeps, which would wake it: " + r.URL.Path)
	}
	if mute && r.URL.Path == "/state" {
		<-r.Context().Done()
		return nil, r.Context().Err()
	}
	if f.asked != nil && r.URL.Path == "/state" {
		f.asked()
	}
	if f.passes != nil && r.URL.Path == "/terminal/ws" {
		return f.passes(r)
	}
	if state == "" {
		state = "idle"
		if fail == "/start" { // nothing was started in it
			state = "waiting"
		}
	}
	body, code := io.ReadCloser(io.NopCloser(strings.NewReader("{}"))), 200
	switch {
	case fail != "" && r.URL.Path == fail:
		code = 400
	case r.URL.Path == "/state":
		body = io.NopCloser(strings.NewReader(fmt.Sprintf(`{"state":%q,"busy":%t,"thread":"swap","phase":"Build"}`, state, state == "works" || state == "starting")))
	case r.URL.Path == "/walls" && f.walls != nil:
		body = io.NopCloser(strings.NewReader(f.walls()))
	case r.URL.Path == "/check":
		body = io.NopCloser(strings.NewReader(f.said))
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

// fakeHub stands for the Inbox that the person reads. When poked, it reads the list of a thread, as the real one does.
type fakeHub struct {
	mu    sync.Mutex
	run   string
	held  map[int]Held
	poke  func(port int)
	poked []int
	gone  []int
}

func (h *fakeHub) Link(context.Context, string, int) error { return nil }
func (h *fakeHub) Unlink(_ context.Context, port int) error {
	h.mu.Lock()
	defer h.mu.Unlock()
	h.gone = append(h.gone, port)
	return nil
}
func (h *fakeHub) Held(port int) (Held, error) {
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.held[port], nil
}
func (h *fakeHub) hold(port int, w Held) { h.mu.Lock(); defer h.mu.Unlock(); h.held[port] = w }
func (h *fakeHub) Run() string           { h.mu.Lock(); defer h.mu.Unlock(); return h.run }
func (h *fakeHub) Port(id string) int    { n, _ := strconv.Atoi(strings.TrimPrefix(id, "ibx_")); return n }
func (h *fakeHub) Poke(port int) {
	h.mu.Lock()
	h.poked = append(h.poked, port)
	poke := h.poke
	h.mu.Unlock()
	poke(port)
}

// memory stands for the objects in Kubernetes.
type memory struct {
	mu       sync.Mutex
	projects map[string]Project
	threads  map[string]Thread
	saves    int
	shut     bool // it takes nothing
}

func (s *memory) Project(_ context.Context, n string) (Project, bool, error) {
	p, ok := s.projects[n]
	return p, ok, nil
}
func (s *memory) Threads(context.Context) (all []Thread, _ error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, t := range s.threads {
		all = append(all, t)
	}
	return all, nil
}
func (s *memory) SaveStatus(_ context.Context, n string, now Status) error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.shut {
		return errors.New("the store takes nothing")
	}
	if t, ok := s.threads[n]; ok {
		t.Status = now
		s.threads[n], s.saves = t, s.saves+1
	}
	return nil
}
func (s *memory) Forget(context.Context, string) error { return nil }
func (s *memory) Tend(context.Context) error           { return nil }

// world is a manager with all that is around it.
type world struct {
	*testing.T
	*Manager
	box   *fake
	inbox *fakeHub
	kept  *memory
	doors map[int]*httptest.Server
	mu    sync.Mutex
	n     int
	poor  bool // no memory is left
}

func build(t *testing.T) *world {
	w := &world{T: t, box: &fake{awake: map[string]bool{}, state: map[string]string{}},
		inbox: &fakeHub{held: map[int]Held{}}, kept: &memory{threads: map[string]Thread{}, projects: map[string]Project{"house": {Name: "house", Repos: []Repo{{"o/r", "r"}}}}}}
	w.inbox.poke = func(port int) { _ = w.knock("GET", port, "/threads") }
	w.open()
	t.Cleanup(w.shut)
	return w
}

// open starts a manager, also a second time over the same world.
func (w *world) open() {
	w.doors = map[int]*httptest.Server{}
	w.Manager = NewManager(w.box, w.inbox, w.kept, Rules{Places: 2, Idle: time.Hour, Memory: func() bool { return !w.poor }}, func(port int, h http.Handler) (func(), error) {
		w.mu.Lock()
		defer w.mu.Unlock()
		if w.doors[port] != nil {
			return nil, errors.New("this port is taken")
		}
		s := httptest.NewServer(h)
		w.doors[port] = s
		return func() { w.mu.Lock(); delete(w.doors, port); w.mu.Unlock(); s.Close() }, nil
	})
}

func (w *world) shut() {
	w.moves.Lock() // what goes on behind a person who reads
	defer w.moves.Unlock()
	for _, l := range w.all() {
		w.Manager.mu.Lock()
		l.cancel()
		w.Manager.mu.Unlock()
		l.shut()
	}
}

func (w *world) turns(n int) {
	w.Helper()
	for range n {
		if err := w.Turn(context.Background(), true); err != nil {
			w.Fatal(err)
		}
	}
}

// thread asks for a new one, and lets the manager see it.
func (w *world) thread() *live {
	w.Helper()
	w.n++
	name := fmt.Sprintf("t%d", w.n)
	w.kept.mu.Lock()
	w.kept.threads[name] = Thread{Name: name, Project: "house", Idea: "a door", Began: time.Now().Add(time.Duration(w.n-100) * time.Second)}
	w.kept.mu.Unlock()
	w.turns(2)
	return w.threads[name]
}

func (w *world) says(l *live, state string) {
	w.box.mu.Lock()
	defer w.box.mu.Unlock()
	w.box.state[l.Status.Sandbox] = state
}

func (w *world) knock(method string, port int, path string) error {
	w.mu.Lock()
	door := w.doors[port]
	w.mu.Unlock()
	if door == nil {
		return errors.New("nobody listens there")
	}
	req, _ := http.NewRequest(method, door.URL+"/api/inbox/device"+path, nil)
	// Without this Go sends a GET again when the connection was cut.
	res, err := (&http.Client{Transport: &http.Transport{DisableKeepAlives: true}}).Do(req)
	if err != nil {
		return err
	}
	res.Body.Close()
	if res.StatusCode != 200 {
		return errors.New(res.Status)
	}
	return nil
}

func (w *world) are(why string, want map[*live]place) {
	w.Helper()
	for l, p := range want {
		if got := w.placeOf(l); got != p {
			w.Errorf("%s: %s has place %d, wanted %d", why, l.Name, got, p)
		}
	}
}

func (w *world) state(l *live) Status {
	w.kept.mu.Lock()
	defer w.kept.mu.Unlock()
	return w.kept.threads[l.Name].Status
}

func TestSleepsOnlyWhenIdle(t *testing.T) {
	w := build(t)
	w.Idle = 20 * time.Millisecond
	l := w.thread()
	for _, busy := range []string{"works", "starting"} {
		w.says(l, busy)
		time.Sleep(30 * time.Millisecond)
		w.turns(1)
		w.are("while "+busy, map[*live]place{l: working})
	}
	w.says(l, "asks-permission")
	time.Sleep(30 * time.Millisecond)
	w.turns(1)
	w.are("idle", map[*live]place{l: asleep})
	if s := w.state(l); s.Awake || !s.Linked || s.State != AsksToAllow || s.Title != "swap" || s.Phase != "Build" {
		t.Errorf("%+v", s)
	}
}

func (w *world) nap(ls ...*live) {
	w.Helper()
	was := w.Idle
	w.Idle = 0
	for _, l := range ls {
		if err := w.look(context.Background(), l); err != nil {
			w.Fatal(err)
		}
		w.are("nap", map[*live]place{l: asleep})
	}
	w.Idle = was
}

func TestWhatWakes(t *testing.T) {
	w := build(t)
	l := w.thread()
	port := l.Status.Port
	w.nap(l)
	for _, knock := range []string{"/health", "/events", "/threads", "/decisions", "/threads/msg_1/attachments"} {
		if w.knock("GET", port, knock) == nil {
			t.Error(knock, "got an answer from a session that sleeps")
		}
	}
	if w.knock("POST", port, "/threads/msg_1/seen") == nil {
		t.Error("that a thread was seen woke the session")
	}
	w.are("knocks", map[*live]place{l: asleep})
	if err := w.knock("GET", port, "/threads/msg_1"); err != nil {
		t.Error("opening a thread:", err)
	}
	w.are("a thread was opened", map[*live]place{l: working})
	w.nap(l)
	if err := w.knock("POST", port, "/messages/msg_1/reply"); err != nil {
		t.Error("an answer:", err)
	}
	for _, held := range []Held{{Light: true}, {Answer: time.Now()}} {
		w.nap(l)
		w.inbox.hold(port, held)
		if err := w.knock("GET", port, "/health"); err != nil {
			t.Errorf("%+v waits, and a knock does not wake: %v", held, err)
		}
		w.inbox.hold(port, Held{})
	}
}

func TestPlacesInTheOrderOfTheAnswers(t *testing.T) {
	w := build(t)
	a, b, c, d := w.thread(), w.thread(), (*live)(nil), (*live)(nil)
	w.says(a, "works")
	w.says(b, "works")
	w.turns(1)
	c, d = w.thread(), w.thread()
	w.are("two places", map[*live]place{a: working, b: working, c: asleep, d: asleep})
	if s := w.state(c); s.State != WaitsForPlace || s.Sandbox != "" {
		t.Errorf("%+v", s)
	}
	w.says(b, "idle")
	w.turns(1)
	w.are("one is idle, so the first who waits goes on", map[*live]place{a: working, b: asleep, c: working, d: asleep})
	w.says(c, "works")
	w.turns(1)
	// d waited since before b was answered.
	w.inbox.hold(b.Status.Port, Held{Answer: time.Now()})
	_ = w.knock("GET", b.Status.Port, "/health")
	w.are("no place is free", map[*live]place{b: asleep})
	if s := w.state(d); s.State != WaitsForPlace {
		t.Errorf("%+v", s)
	}
	w.says(a, "idle")
	w.turns(1)
	w.are("d waited longer", map[*live]place{a: asleep, d: working, b: asleep})
	w.says(d, "works")
	w.says(c, "idle")
	w.turns(1)
	w.are("then b", map[*live]place{c: asleep, b: working})
	if err := w.knock("GET", b.Status.Port, "/health"); err != nil {
		t.Error(err)
	}
}

func TestWhoWaitsDoesNotTakeAwayAnAnswer(t *testing.T) {
	w := build(t)
	w.Places = 1
	a := w.thread()
	w.inbox.hold(a.Status.Port, Held{Answer: time.Now()})
	b := w.thread()
	w.are("an answer is on its way", map[*live]place{a: working, b: asleep})
	w.inbox.hold(a.Status.Port, Held{})
	w.Grace = time.Hour
	w.turns(2)
	w.are("it just got its place", map[*live]place{a: working, b: asleep})
	w.Grace = 0
	w.turns(2)
	w.are("nothing holds it", map[*live]place{a: asleep, b: working})
}

func TestReadingWhileAllWork(t *testing.T) {
	w := build(t)
	w.Places = 3
	a, b, c := w.thread(), w.thread(), w.thread()
	w.nap(b, c)
	w.Places = 1
	w.says(a, "works")
	w.turns(1)
	if err := w.knock("GET", b.Status.Port, "/threads/msg_1"); err != nil {
		t.Fatal(err)
	}
	w.are("a question is opened", map[*live]place{a: working, b: reading})
	if err := w.knock("POST", b.Status.Port, "/messages/msg_1/picks"); err != nil {
		t.Error("a choice cannot be picked while all work:", err)
	}
	if err := w.knock("POST", b.Status.Port, "/messages/msg_1/reply"); err == nil || !strings.Contains(err.Error(), "503") {
		t.Error("the answer went through although no place is free:", err)
	}
	w.turns(1)
	if s := w.state(b); s.State != WaitsForPlace {
		t.Errorf("%+v", s)
	}
	if err := w.knock("GET", c.Status.Port, "/threads/msg_1"); err != nil {
		t.Fatal(err)
	}
	soon(t, "another question takes over", func() bool { return w.placeOf(b) == asleep && w.placeOf(c) == reading })
	w.says(a, "idle")
	w.turns(1)
	w.are("b waited", map[*live]place{a: asleep, b: working, c: reading})
	if err := w.knock("POST", b.Status.Port, "/messages/msg_1/reply"); err != nil {
		t.Error(err)
	}
	for _, got := range w.box.got {
		if strings.HasSuffix(got, "/reply") && !strings.HasPrefix(got, b.Status.Sandbox) {
			t.Error("reached the wrong session:", got)
		}
	}
}

func TestWhoOpensAnotherQuestionDoesNotWaitUntilTheOneBeforeSleeps(t *testing.T) {
	w := build(t)
	w.Places = 3
	a, b, c := w.thread(), w.thread(), w.thread()
	w.nap(b, c)
	w.Places = 1
	w.says(a, "works")
	w.turns(1)
	_ = w.knock("GET", b.Status.Port, "/threads/msg_1")
	on := make(chan struct{})
	w.box.falls = func() { <-on }
	opened := make(chan error, 1)
	go func() { opened <- w.knock("GET", c.Status.Port, "/threads/msg_1") }()
	select {
	case err := <-opened:
		if err != nil {
			t.Error(err)
		}
	case <-time.After(3 * time.Second):
		t.Error("it waits until the one before sleeps")
	}
	close(on)
	soon(t, "the one before sleeps", func() bool {
		found, _ := w.box.Look(context.Background())
		return w.placeOf(b) == asleep && found[b.Status.Sandbox].Is == sleeps
	})
	w.are("afterwards", map[*live]place{a: working, c: reading})
	// Without memory for one more, the one before goes first.
	w.poor = true
	w.box.falls = func() {
		if w.placeOf(b) != asleep {
			t.Error("two are awake to be read, and the memory is short")
		}
	}
	if err := w.read(context.Background(), b, "opened"); err != nil {
		t.Error(err)
	}
	w.are("short of memory", map[*live]place{a: working, b: reading, c: asleep})
}

func TestNoMemory(t *testing.T) {
	w := build(t)
	l := w.thread()
	w.nap(l)
	w.poor = true
	w.inbox.hold(l.Status.Port, Held{Answer: time.Now()})
	_ = w.knock("GET", l.Status.Port, "/health")
	w.turns(1)
	w.are("no memory", map[*live]place{l: asleep})
	w.poor = false
	w.turns(1)
	w.are("memory again", map[*live]place{l: working})
}

func TestRestart(t *testing.T) {
	w := build(t)
	w.Places = 3
	a, b := w.thread(), w.thread()
	w.nap(b)
	w.turns(1)
	w.says(a, "works")
	w.shut()
	w.open()
	w.turns(1)
	a2, b2 := w.threads["t1"], w.threads["t2"]
	w.are("after a restart", map[*live]place{a2: working, b2: asleep})
	if a2.Status.Sandbox != a.Status.Sandbox || b2.Status.Port != b.Status.Port {
		t.Error("not the same sandboxes")
	}
	if err := w.knock("GET", b2.Status.Port, "/threads/msg_1"); err != nil {
		t.Error(err)
	}
}

func TestInboxStartedAnew(t *testing.T) {
	for _, busy := range []bool{false, true} {
		w := build(t)
		w.Places = 2
		var sleepers []*live
		for range 7 {
			l := w.thread()
			w.nap(l)
			sleepers = append(sleepers, l)
		}
		most := 3 // both places for work, and the one for reading
		if busy {
			for range 2 {
				w.says(w.thread(), "works")
			}
			w.turns(1)
			most = 1
		}
		w.inbox.mu.Lock()
		w.inbox.run = "1"
		w.inbox.mu.Unlock()
		seen, at := map[string]bool{}, 0
		for range 40 {
			w.turns(1)
			n := 0
			for _, l := range sleepers {
				if w.placeOf(l) != asleep {
					n++
					seen[l.Name] = true
				}
			}
			at = max(at, n)
			time.Sleep(5 * time.Millisecond)
		}
		if len(seen) != 7 || at != most {
			t.Errorf("busy %v: %d were read again, %d at once", busy, len(seen), at)
		}
		for _, l := range sleepers {
			w.are("all sleep again, and once is enough", map[*live]place{l: asleep})
		}
	}
}

func TestAnAnswerGoesBeforeTheGuests(t *testing.T) {
	w := build(t)
	w.Places = 1
	a, b, c := w.thread(), (*live)(nil), (*live)(nil)
	w.nap(a)
	b = w.thread()
	w.nap(b)
	c = w.thread()
	w.nap(c)
	w.inbox.mu.Lock()
	w.inbox.run, w.inbox.poke = "1", func(int) {} // nobody reads a list, so guests would stay for 15 s
	w.inbox.mu.Unlock()
	w.turns(1)
	w.are("two guests", map[*live]place{a: working, b: reading, c: asleep})
	w.inbox.hold(c.Status.Port, Held{Answer: time.Now()})
	_ = w.knock("GET", c.Status.Port, "/health")
	w.turns(1)
	w.are("the answer has its place", map[*live]place{a: asleep, c: working})
}

func TestClose(t *testing.T) {
	w := build(t)
	a, b := w.thread(), w.thread()
	w.kept.mu.Lock()
	closed := w.kept.threads["t1"]
	closed.Closed = true
	w.kept.threads["t1"] = closed
	delete(w.kept.threads, "t2")
	w.kept.mu.Unlock()
	w.turns(2)
	if len(w.box.awake) != 0 || len(w.all()) != 0 || len(w.doors) != 0 || len(w.inbox.gone) != 2 {
		t.Error("left behind:", w.box.awake, w.all(), w.doors, w.inbox.gone)
	}
	if s := w.state(a); s.State != Closed || s.Title != "swap" || s.Sandbox != "" {
		t.Errorf("%+v", s)
	}
	_ = b
}

// A session with thousands of processes took longer to say what it does than the manager waited, and each round with it.
func TestASessionThatDoesNotSayWhatItDoesHoldsNobodyUp(t *testing.T) {
	w := build(t)
	a, b := w.thread(), w.thread()
	w.box.mu.Lock()
	w.box.mute = map[string]bool{a.Status.Sandbox: true}
	w.box.mu.Unlock()
	within := func(long time.Duration, what string, do func()) {
		t.Helper()
		began := time.Now()
		do()
		if took := time.Since(began); took > long {
			t.Errorf("%s took %s", what, took)
		}
	}
	within(patience+5*time.Second, "the first round", func() { w.turns(1) })
	if s := w.state(a); len(s.Notes) != 0 {
		t.Error("told too early:", s.Notes)
	}
	w.Manager.mu.Lock()
	a.owes = time.Now().Add(-2 * time.Minute)
	w.Manager.mu.Unlock()
	within(patience, "a round after that", func() { w.turns(1) })
	if s := w.state(a); len(s.Notes) != 1 || !strings.Contains(s.Notes[0], "has not said what it does since") {
		t.Error(s.Notes)
	}
	c := w.thread()
	w.are("the one that is known to be idle makes room", map[*live]place{a: working, b: asleep, c: working})
	w.kept.mu.Lock()
	delete(w.kept.threads, a.Name)
	w.kept.mu.Unlock()
	within(patience, "closing it", func() { w.turns(1) })
	if w.threads[a.Name] != nil {
		t.Error("it is still there")
	}
}

func TestStartFails(t *testing.T) {
	w := build(t)
	w.box.fail = "/start"
	l := w.thread()
	if s := w.state(l); s.State != Failed || !strings.Contains(s.Error, "/start") || len(w.box.awake) != 0 {
		t.Errorf("%+v %v", s, w.box.awake)
	}
	w.shut()
	w.open()
	w.turns(2)
	if s := w.state(l); s.State != Failed || !strings.Contains(s.Error, "/start") {
		t.Errorf("a restart changed what failed: %+v", s)
	}
	w.box.fail, w.kept.projects = "", nil
	if s := w.state(w.thread()); s.State != Failed || !strings.Contains(s.Error, "no project house") {
		t.Errorf("%+v", s)
	}
}

// A manager can end at any moment of a start. Afterwards there is one sandbox, and the thread knows it.
func TestAStartThatIsCutOffLeavesNoSecondSandbox(t *testing.T) {
	for _, c := range []struct {
		why    string
		there  bool
		awake  bool
		does   string
		before bool // the same sandbox goes on
	}{
		{"before the sandbox was made", false, false, "", false},
		{"before it woke", true, false, "waiting", false},
		{"before the session began", true, true, "waiting", false},
		{"after it", true, true, "works", true},
		{"after it, and it fell asleep", true, false, "works", true},
	} {
		w := build(t)
		w.kept.threads["cut"] = Thread{Name: "cut", Project: "house", Idea: "a door", Began: time.Now(), Status: Status{Sandbox: "t-first", Port: firstPort, State: Starting}}
		if c.there {
			w.box.awake["t-first"] = c.awake
		}
		w.box.state["t-first"] = c.does
		w.turns(4)
		s := w.kept.threads["cut"].Status
		if len(w.box.awake) != 1 || !w.box.awake[s.Sandbox] || (s.Sandbox == "t-first") != c.before || s.State == Failed || !s.Linked {
			t.Errorf("%s: %+v, and there are %v", c.why, s, w.box.awake)
		}
	}
}

// "waiting" can also mean that the file with the state is gone. Once an Inbox is linked there was a session, and its work is there.
func TestASessionThatForgetsItsStateKeepsItsSandbox(t *testing.T) {
	w := build(t)
	l := w.thread()
	first := l.Status.Sandbox
	w.says(l, "waiting")
	w.turns(4)
	if s := w.state(l); !s.Linked || s.Sandbox != first || len(w.box.awake) != 1 {
		t.Errorf("%+v %v", s, w.box.awake)
	}
}

func TestAStartThatIsCutOffWaitsThroughAnotherRestart(t *testing.T) {
	w := build(t)
	w.kept.threads["cut"] = Thread{Name: "cut", Project: "house", Idea: "a door", Began: time.Now(), Status: Status{Sandbox: "t-first", Port: firstPort, State: Starting}}
	w.box.awake["t-first"], w.box.state["t-first"] = false, "waiting"
	w.poor = true // so there is no place for it
	w.turns(2)
	if s := w.kept.threads["cut"].Status; s.State != WaitsForPlace || s.Sandbox != "t-first" {
		t.Fatalf("%+v", s)
	}
	for range 2 {
		w.shut()
		w.open()
		w.turns(2)
	}
	w.poor = false
	w.turns(4)
	if s := w.kept.threads["cut"].Status; !s.Linked || s.Sandbox == "t-first" || len(w.box.awake) != 1 {
		t.Errorf("%+v %v", s, w.box.awake)
	}
}

func TestNoSandboxIsMadeThatNobodyWroteDown(t *testing.T) {
	w := build(t)
	w.kept.shut = true
	w.kept.threads["t"] = Thread{Name: "t", Project: "house", Idea: "a door", Began: time.Now()}
	for range 3 {
		_ = w.Turn(t.Context(), true)
	}
	if len(w.box.awake) != 0 || len(w.doors) != 0 {
		t.Error("there are", w.box.awake, w.doors)
	}
	w.kept.shut = false
	w.turns(2)
	if s := w.kept.threads["t"].Status; len(w.box.awake) != 1 || !w.box.awake[s.Sandbox] {
		t.Errorf("%+v %v", s, w.box.awake)
	}
}

func TestASandboxThatCouldNotBeRemovedKeepsItsName(t *testing.T) {
	w := build(t)
	w.box.fail, w.box.stays = "/start", true
	l := w.thread()
	first := w.state(l).Sandbox
	if len(w.box.awake) != 1 || first == "" {
		t.Fatalf("%+v %v", w.state(l), w.box.awake)
	}
	w.says(l, "waiting")
	w.box.fail, w.box.stays = "", false
	if s := w.state(l); s.State == Failed {
		if err := w.Retry(t.Context(), l.Name); err != nil {
			t.Fatal(err)
		}
	}
	w.turns(4)
	if s := w.state(l); len(w.box.awake) != 1 || s.Sandbox == first || !w.box.awake[s.Sandbox] || s.State == Failed {
		t.Errorf("%+v %v", s, w.box.awake)
	}
}

func TestASandboxThatIsGoneIsLost(t *testing.T) {
	w := build(t)
	l := w.thread()
	first := l.Status.Sandbox
	_ = w.box.Delete(t.Context(), first)
	l.back = time.Now() // it broke a moment ago too, and waking it once more is of no use
	w.turns(1)
	if s := w.state(l); s.State != Failed || s.Step != lost || !strings.Contains(s.Error, "from the idea") {
		t.Errorf("%+v", s)
	}
	if err := w.Retry(t.Context(), l.Name); err != nil {
		t.Fatal(err)
	}
	w.turns(2)
	if s := w.state(l); s.Sandbox == first || s.State == Failed {
		t.Errorf("it did not begin anew: %+v", s)
	}
}

func TestNoRoomInSubstrate(t *testing.T) {
	w := build(t)
	w.box.full = true
	l := w.thread()
	since := w.state(l).Since
	w.turns(2)
	if s := w.state(l); s.State != WaitsForPlace || len(w.box.awake) != 0 || !s.Since.Equal(since) || s.Sandbox != "" {
		t.Errorf("%+v %v", s, w.box.awake)
	}
	w.box.full = false
	w.turns(1)
	w.are("room again", map[*live]place{l: working})
}

func TestQuietStoreWhenNothingHappens(t *testing.T) {
	w := build(t)
	w.thread()
	w.turns(1)
	was := w.kept.saves
	w.turns(5)
	if w.kept.saves != was {
		t.Error("written", w.kept.saves-was, "times for nothing")
	}
}

func TestSleepEndsStreams(t *testing.T) {
	w := build(t)
	l := w.thread()
	res, err := http.Get(w.doors[l.Status.Port].URL + "/api/inbox/device/events")
	if err != nil {
		t.Fatal(err)
	}
	defer res.Body.Close()
	buf := make([]byte, 6)
	if _, err := io.ReadFull(res.Body, buf); err != nil {
		t.Fatal("the stream waits for more before it passes on what is there:", err)
	}
	w.nap(l)
	done := make(chan struct{})
	go func() { _, _ = io.ReadAll(res.Body); close(done) }()
	select {
	case <-done:
	case <-time.After(3 * time.Second):
		t.Error("the stream stays open after the session fell asleep")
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
		h, err := inbox(dir).Held(port)
		if err != nil {
			t.Fatal(err)
		}
		return !h.Answer.IsZero()
	}
	if held(4101) {
		t.Error("held without a link")
	}
	write("inbox/machines.json", `{"v":1,"links":[{"id":"ibx_a","transport":{"url":"http://localhost:4101"}},{"id":"ibx_b","transport":{"url":"http://localhost:4102"}}]}`)
	if held(4101) {
		t.Error("held without an outbox")
	}
	entry := func(key, route, state string) string {
		return fmt.Sprintf(`{"key":%q,"route":%q,"state":%q,"queued_at":"2026-12-24T10:00:0%sZ"}`+"\n", key, route, state, key)
	}
	for _, c := range []struct {
		name, text string
		want       bool
	}{
		{"an answer that waits", entry("1", "messages/m/reply", "queued"), true},
		{"a choice that was not sent", entry("1", "messages/m/picks", "queued"), false},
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
	write("inbox/outbox/ibx_a.jsonl", entry("3", "messages/m/reply", "queued")+entry("2", "messages/n/reply", "queued")+entry("4", "messages/m/picks", "queued"))
	if h, _ := inbox(dir).Held(4101); !h.Light || h.Answer.Second() != 2 {
		t.Errorf("not the oldest answer, or no word of the choice: %+v", h)
	}
	write("inbox/machines.json", `{`)
	if _, err := inbox(dir).Held(4101); err == nil {
		t.Error("no word about links that cannot be read")
	}
}

func TestRoomOnTheServer(t *testing.T) {
	file := filepath.Join(t.TempDir(), "meminfo")
	for text, want := range map[string]bool{
		"MemTotal:  9000000 kB\nMemAvailable:    3145728 kB\n": true,
		"MemTotal:  9000000 kB\nMemAvailable:    3145727 kB\n": false,
		"MemTotal:  9000000 kB\n":                              false,
	} {
		if err := os.WriteFile(file, []byte(text), 0o600); err != nil {
			t.Fatal(err)
		}
		if got := hasRoom(file, 3072); got != want {
			t.Errorf("%q: %v", text, got)
		}
	}
	if hasRoom(file+"-gone", 1) {
		t.Error("room, although nobody could look")
	}
}

func TestAProjectThatComesLater(t *testing.T) {
	w := build(t)
	was := w.kept.projects
	w.kept.projects = nil
	l := w.thread()
	other := w.thread() // it must not wait behind the first one
	w.kept.projects = was
	w.turns(2)
	w.are("once the project is there", map[*live]place{l: working, other: working})
	if s := w.state(l); s.State == Failed || s.Error != "" {
		t.Errorf("%+v", s)
	}
}

func TestWhatIsOnItsWayArrivesBeforeItFallsAsleep(t *testing.T) {
	w := build(t)
	l := w.thread()
	there, on := make(chan struct{}), make(chan struct{})
	w.box.passes = func(r *http.Request) (*http.Response, error) {
		close(there)
		<-on
		if r.Context().Err() != nil {
			t.Error("it was given up on its way. The router goes on with it, and wakes the sandbox")
		}
		return nil, errors.New("no terminal here")
	}
	fell := false
	w.box.falls = func() { fell = true }
	go func() {
		req, _ := http.NewRequest("GET", "http://inside/terminal/ws", nil)
		ctx := l.ctx
		_, _ = w.pass(l, l.Status.Sandbox, req.WithContext(ctx))
	}()
	<-there
	go func() { time.Sleep(100 * time.Millisecond); close(on) }()
	began := time.Now()
	w.nap(l)
	if took := time.Since(began); !fell || took < 100*time.Millisecond || took > 900*time.Millisecond {
		t.Errorf("fell asleep: %v, after %s", fell, took)
	}
}

func TestWhoWasWokenBySomethingElseGivesItsPlaceBack(t *testing.T) {
	w := build(t)
	a, b := w.thread(), w.thread()
	w.nap(a)
	w.nap(b)
	_ = w.box.set(a.Status.Sandbox, true) // by a request that Substrate still had
	w.moves.Lock()
	w.strays(context.Background())
	w.moves.Unlock()
	if found, _ := w.box.Look(context.Background()); found[a.Status.Sandbox].Is != sleeps {
		t.Error("it still holds a place")
	}
}

func TestNobodyGetsInWhileItFallsAsleep(t *testing.T) {
	w := build(t)
	l := w.thread()
	got := errors.New("nobody called")
	w.box.falls = func() { got = w.knock("GET", l.Status.Port, "/events") }
	w.nap(l)
	if got == nil {
		t.Error("the Inbox called while the sandbox fell asleep, and was let in. That wakes it")
	}
	w.turns(1)
	w.are("afterwards", map[*live]place{l: asleep})
}

func TestTheInboxIsToldWhenAPlaceIsFree(t *testing.T) {
	w := build(t)
	w.Places = 1
	a := w.thread()
	w.nap(a)
	b := w.thread()
	w.says(b, "works")
	w.turns(1)
	w.inbox.hold(a.Status.Port, Held{Answer: time.Now()})
	_ = w.knock("GET", a.Status.Port, "/health")
	w.says(b, "idle")
	w.turns(1)
	w.are("its turn", map[*live]place{a: working, b: asleep})
	soon(t, "the Inbox was told", func() bool {
		w.inbox.mu.Lock()
		defer w.inbox.mu.Unlock()
		return slices.Contains(w.inbox.poked, a.Status.Port)
	})
}

func TestWhoGivesUpLeavesNobodyHalfway(t *testing.T) {
	w := build(t)
	w.Places = 1
	a, b := w.thread(), (*live)(nil)
	w.nap(a)
	b = w.thread()
	w.nap(b)
	w.says(b, "works")
	c := w.thread() // it takes the place for work
	w.says(c, "works")
	w.turns(1)
	if err := w.knock("GET", a.Status.Port, "/threads/msg_1"); err != nil {
		t.Fatal(err)
	}
	w.are("a is read", map[*live]place{a: reading, b: asleep, c: working})
	// Who opens b makes a fall asleep, and closes the window meanwhile.
	ctx, giveUp := context.WithCancel(context.Background())
	w.box.falls = giveUp
	if err := w.read(ctx, b, "opened"); err != nil {
		t.Error(err)
	}
	soon(t, "a sleeps, and was not left halfway", func() bool {
		found, _ := w.box.Look(ctx)
		return w.placeOf(a) == asleep && found[a.Status.Sandbox].Is == sleeps
	})
}

func TestWhatWasLeftHalfwayIsBroughtToItsEnd(t *testing.T) {
	w := build(t)
	w.Places = 3
	falling, waking, whole := w.thread(), w.thread(), w.thread()
	w.nap(waking)
	w.box.leave(falling.Status.Sandbox, Found{Is: fallsAsleep})
	w.box.leave(waking.Status.Sandbox, Found{Is: wakesUp})
	w.turns(1)
	w.are("afterwards", map[*live]place{falling: asleep, waking: working, whole: working})
	found, _ := w.box.Look(context.Background())
	if found[falling.Status.Sandbox].Is != sleeps || found[waking.Status.Sandbox].Is != runs {
		t.Errorf("%+v", found)
	}
}

func TestABrokenSandboxHoldsNobodyUp(t *testing.T) {
	w := build(t)
	w.Places = 1
	a := w.thread()
	a.back = time.Now() // and it is not the first time
	w.box.leave(a.Status.Sandbox, Found{Is: broken, Why: "out of memory", Saved: true})
	b := w.thread()
	w.are("its place is free", map[*live]place{a: asleep, b: working})
	if s := w.state(a); s.State != Failed || s.Step != "sandbox" || s.Error != "out of memory" || s.Title != "swap" {
		t.Errorf("%+v", s)
	}
	w.nap(b)
	w.inbox.hold(a.Status.Port, Held{Answer: time.Now().Add(-time.Hour)})
	w.inbox.hold(b.Status.Port, Held{Answer: time.Now()})
	_ = w.knock("GET", a.Status.Port, "/health")
	_ = w.knock("GET", b.Status.Port, "/health")
	w.turns(1)
	w.are("b was answered later, and a cannot wake", map[*live]place{a: asleep, b: working})
	if s := w.state(a); s.State != Failed {
		t.Errorf("%+v", s)
	}
}

func TestABrokenSandboxGoesBackToItsLastSleep(t *testing.T) {
	w := build(t)
	w.Places = 2
	a, b := w.thread(), w.thread()
	w.box.leave(a.Status.Sandbox, Found{Is: broken, Why: "worker restarted", Saved: true})
	w.turns(3)
	w.are("it goes on", map[*live]place{a: working, b: working})
	if s := w.state(a); s.State == Failed || w.box.reverted != 1 || len(s.Notes) == 0 || !strings.Contains(s.Notes[len(s.Notes)-1], "worker restarted") {
		t.Errorf("reverted %d times: %+v", w.box.reverted, s)
	}
	w.box.leave(a.Status.Sandbox, Found{Is: broken, Why: "worker restarted", Saved: true})
	w.turns(3)
	if s := w.state(a); s.State != Failed || s.Step != "sandbox" || w.box.reverted != 1 {
		t.Errorf("it broke again at once, and was taken back %d times: %+v", w.box.reverted, s)
	}
	if err := w.Retry(t.Context(), a.Name); err != nil {
		t.Fatal(err)
	}
	w.turns(3)
	if s := w.state(a); s.State == Failed || w.box.reverted != 2 {
		t.Errorf("tried again, and taken back %d times: %+v", w.box.reverted, s)
	}
}

func TestASandboxThatIsFoundBrokenWhenItWakesGoesBackToo(t *testing.T) {
	w := build(t)
	w.Places = 2
	a, b := w.thread(), w.thread()
	w.nap(a, b)
	w.box.leave(a.Status.Sandbox, Found{Is: broken, Why: "worker restarted", Saved: true})
	w.Manager.mu.Lock()
	a.wants = time.Now()
	w.Manager.mu.Unlock()
	w.turns(4)
	if s := w.state(a); s.State == Failed || w.box.reverted != 1 {
		t.Errorf("reverted %d times: %+v", w.box.reverted, s)
	}
}

func TestABrokenSandboxIsNotWokenForTheInbox(t *testing.T) {
	w := build(t)
	w.Places = 1
	a, b := w.thread(), w.thread()
	w.nap(a, b)
	w.box.leave(a.Status.Sandbox, Found{Is: broken, Why: "worker restarted"})
	w.turns(2)
	w.inbox.mu.Lock()
	w.inbox.run = "new"
	w.inbox.mu.Unlock()
	soon(t, "the other one is read", func() bool {
		w.greet(t.Context())
		w.Manager.mu.Lock()
		defer w.Manager.mu.Unlock()
		return b.listed.After(w.hubSince)
	})
	if w.box.vain != 0 {
		t.Errorf("the broken one is woken %d times", w.box.vain)
	}
}

func TestASandboxThatNeverSleptIsLost(t *testing.T) {
	w := build(t)
	a := w.thread()
	box := a.Status.Sandbox
	w.box.leave(box, Found{Is: broken, Why: "worker restarted"})
	w.turns(2)
	if s := w.state(a); s.State != Failed || s.Step != lost || !strings.Contains(s.Error, "from the idea") || w.box.reverted != 0 {
		t.Errorf("%+v", s)
	}
	if err := w.Retry(t.Context(), a.Name); err != nil {
		t.Fatal(err)
	}
	w.turns(2)
	if a.Status.Sandbox == box || a.Status.Sandbox == "" || w.state(a).State == Failed {
		t.Errorf("it did not begin anew: %+v", a.Status)
	}
}

func TestInboxStartedAnewWhileAThreadIsWokenForTheOldOne(t *testing.T) {
	w := build(t)
	a, b := w.thread(), w.thread()
	w.nap(a, b)
	w.inbox.poke = func(int) {} // the old Inbox is gone, and does not read the list any more
	w.inbox.run = "old"
	w.greet(t.Context())
	w.are("woken for the old one", map[*live]place{a: working, b: working})
	w.inbox.mu.Lock()
	w.inbox.run, w.inbox.poke = "new", func(port int) { _ = w.knock("GET", port, "/threads") }
	w.inbox.mu.Unlock()
	soon(t, "both are read again", func() bool {
		w.greet(t.Context())
		w.Manager.mu.Lock()
		defer w.Manager.mu.Unlock()
		return a.listed.After(w.hubSince) && b.listed.After(w.hubSince) && a.place == asleep && b.place == asleep
	})
}

func TestWhoIsOpenedDoesNotOvertakeWhoWaits(t *testing.T) {
	w := build(t)
	w.Places = 2
	a, b := w.thread(), w.thread()
	w.nap(b)
	w.Places = 1
	w.says(a, "works")
	w.turns(1)
	waits := w.thread()
	w.says(a, "idle")
	w.nap(a) // its place is free, and nobody has got it yet
	if err := w.read(t.Context(), b, "a person opened it"); err != nil {
		t.Fatal(err)
	}
	if got := w.placeOf(b); got != reading {
		t.Errorf("the opened one got %d, wanted the place for reading", got)
	}
	w.turns(1)
	if got := w.placeOf(waits); got != working {
		t.Errorf("the one that waited longest got %d", got)
	}
}

func TestClosingHoldsNobodyUp(t *testing.T) {
	w := build(t)
	w.Places = 3
	a, b, c := w.thread(), w.thread(), w.thread()
	w.nap(c)
	var gone sync.WaitGroup
	gone.Add(2)
	going, end := make(chan struct{}), make(chan struct{})
	go func() { gone.Wait(); close(going) }()
	w.box.goes = func() { gone.Done(); <-end }
	w.kept.mu.Lock()
	for _, l := range []*live{a, b} {
		k := w.kept.threads[l.Name]
		k.Closed = true
		w.kept.threads[l.Name] = k
	}
	w.kept.mu.Unlock()
	turned := make(chan struct{})
	go func() { w.turns(1); close(turned) }()
	select {
	case <-going: // both are being removed at the same time
	case <-time.After(5 * time.Second):
		t.Fatal("one waits for the other")
	}
	woke := make(chan error, 1)
	go func() { woke <- w.read(t.Context(), c, "a person opened it") }()
	select {
	case err := <-woke:
		if err != nil {
			t.Error(err)
		}
	case <-time.After(5 * time.Second):
		t.Error("who opened a question waited until the others were closed")
	}
	if err := w.read(t.Context(), a, "a window that is still open"); err != nil && !errors.Is(err, errCloses) {
		t.Error(err)
	}
	close(end)
	<-turned
	if len(w.threads) != 1 || w.placeOf(c) == asleep {
		t.Errorf("%d threads are left, and the opened one has place %d", len(w.threads), w.placeOf(c))
	}
}

func TestAnAccountThatIsNamedLaterCounts(t *testing.T) {
	w := build(t)
	l := w.thread()
	w.turns(2)
	was := len(w.box.acts)
	p := w.kept.projects["house"]
	p.Account = "ann"
	w.kept.mu.Lock()
	w.kept.projects["house"] = p
	w.kept.mu.Unlock()
	w.turns(2)
	if got := w.box.acts[was:]; len(got) != 1 || got[0] != l.Status.Sandbox+" ann" {
		t.Errorf("after the account was named: %v", got)
	}
}
