package main

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"reflect"
	"slices"
	"sort"
	"strings"
	"sync"
	"time"
)

// Doing is what the session does, as `inside` says it.
type Doing struct {
	State     string    `json:"state"`
	Since     time.Time `json:"since"`
	Busy      bool      `json:"busy"` // something would break off if it fell asleep now
	Step      string    `json:"step"`
	Error     string    `json:"error"`
	Thread    string    `json:"thread"`
	Phase     string    `json:"phase"`
	Questions int       `json:"questions"`
	Talk      string    `json:"talk"`
	Terminal  bool      `json:"terminal"`
	Notes     []string  `json:"notes"`
}

// A place is a worker of Substrate, and a session that is awake has one. Most are for work. One is only for reading: there a
// question can be opened while all others work, and an answer is held back until a place for work is free. One more is empty,
// for the moment in which another session is opened and the one before falls asleep.
type place int

const (
	asleep place = iota
	reading
	working
)

// live is a thread that is not closed. Its fields are guarded by Manager.mu, but for `box`.
type live struct {
	Thread
	box sync.Mutex // held while something is asked from the sandbox, or it falls asleep or wakes. Taken before Manager.mu

	place  place
	got    time.Time // since when it has its place
	wants  time.Time // since when it waits for a place for work. Zero: it does not
	quiet  time.Time // since when nobody needed it, as far as the manager saw
	doing  Doing
	ctx    context.Context // ends when the sandbox falls asleep, and takes open streams with it
	cancel context.CancelFunc
	under  map[*http.Request]time.Time // what is on its way to the sandbox, and since when
	seen   window
	listed time.Time // when the Inbox of the cluster last read its list
	shut   func()    // closes its port
	told   bool      // the store knows its Status
	back   time.Time // when its sandbox broke and was taken back to its last sleep
	loss   string    // what the person is told about that
	owes   time.Time // since when it has not answered what it does. Zero: it has
	looks  bool      // it is being asked just now
	leaves bool      // it is being closed, and nobody moves it any more
	acts   *string   // the GitHub account that its sandbox acts as. Nil: not looked at yet
	given  bool      // its sandbox is broken and cannot be taken back, so it waits until a person tries again
}

type Manager struct {
	boxes Sandboxes
	hub   Hub
	store Store
	Rules
	listen func(port int, h http.Handler) (shut func(), err error)

	check checker

	moves   sync.Mutex // held while places are given and taken, so that no two sessions get the same one. Taken first
	mu      sync.Mutex
	threads map[string]*live

	// After each start of the Inbox: see greet.
	hubRun   string
	hubSince time.Time
	guests   map[*live]time.Time // who was woken for it, and when
	met      map[*live]bool      // who was, or is

	odd bool // a sandbox did not answer as it should, so Substrate is asked in the next turn

	needs []Need // what is missing around Towpath
	ready bool   // no session starts or wakes before

	tailnet Tailnet
}

// Rules are the settings of the manager.
type Rules struct {
	Places int           // for work. One more is for reading
	Idle   time.Duration // how long a session does nothing before it sleeps
	Grace  time.Duration // how long a session that just got a place keeps it, although others wait
	Hold   time.Duration // how long an answer is held here before the Inbox is told to keep it
	Memory func() bool   // whether the server has room for one more session

	InboxURL string // where the person finds the Inbox of the cluster, without a tailnet
}

const (
	firstPort = 4101
	noProject = "project"       // the step at which a thread fails without one
	lost      = "lost"          // the step at which it fails when its sandbox broke, and no sleep of it was saved
	patience  = 3 * time.Second // how long a round waits for the slowest session
	stateTime = 2 * time.Minute // how long one may take to say what it does
	often     = 5 * time.Minute // a sandbox that breaks twice within this is not taken back a second time
)

func NewManager(boxes Sandboxes, hub Hub, store Store, rules Rules, listen func(int, http.Handler) (func(), error)) *Manager {
	return &Manager{boxes: boxes, hub: hub, store: store, Rules: rules, listen: listen, threads: map[string]*live{}, guests: map[*live]time.Time{}, met: map[*live]bool{}, ready: true}
}

// Run looks after all threads until ctx ends.
func (m *Manager) Run(ctx context.Context, every time.Duration) {
	for n := 0; ; n++ {
		if err := m.Turn(ctx, n%30 == 0); err != nil {
			log.Print(err)
		}
		pause := every
		m.mu.Lock()
		if len(m.guests) > 0 {
			pause = min(every, 250*time.Millisecond) // others wait for their places
		}
		m.mu.Unlock()
		select {
		case <-ctx.Done():
			return
		case <-time.After(pause):
		}
	}
}

// Turn does once all that there is to do. With `compare` it also asks Substrate which sandboxes run.
func (m *Manager) Turn(ctx context.Context, compare bool) error {
	errs := []error{m.gather(ctx), m.store.Tend(ctx), m.act(ctx)}
	m.mu.Lock()
	compare, m.odd = compare || m.odd, false
	m.mu.Unlock()
	if compare {
		errs = append(errs, m.compare(ctx))
	}
	m.lookAll(ctx)
	m.give(ctx)
	m.greet(ctx)
	m.moves.Lock()
	if err := m.readers(ctx, 1); err != nil && !errors.Is(err, errFull) {
		errs = append(errs, err)
	}
	m.moves.Unlock()
	errs = append(errs, m.nextCheck(ctx))
	for _, l := range m.all() {
		errs = append(errs, m.tell(ctx, l))
	}
	return errors.Join(errs...)
}

// lookAll looks at every session at once. One that takes long is left to answer by itself, so that the others do not wait
// for it, and it is not asked a second time before that.
func (m *Manager) lookAll(ctx context.Context) {
	all := m.all()
	asked, done := 0, make(chan struct{}, len(all))
	for _, l := range all {
		m.mu.Lock()
		busy := l.looks
		l.looks = true
		if l.owes.IsZero() {
			l.owes = time.Now()
		}
		m.mu.Unlock()
		if busy {
			continue
		}
		asked++
		go func() {
			err := m.look(ctx, l)
			m.mu.Lock()
			l.looks = false
			m.mu.Unlock()
			if err != nil {
				log.Printf("%s: %v", l.Name, err)
				m.strange()
			}
			done <- struct{}{}
		}()
	}
	enough := time.After(patience)
	for range asked {
		select {
		case <-done:
		case <-enough:
			return
		}
	}
}

func (m *Manager) strange() {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.odd = true
}

// gather takes in what changed in the store: new threads, closed ones, and ones that are gone.
func (m *Manager) gather(ctx context.Context) error {
	kept, err := m.store.Threads(ctx)
	if err != nil {
		return err
	}
	var errs []error
	there := map[string]bool{}
	// All at once, because Substrate takes seconds to remove a sandbox.
	var closing sync.WaitGroup
	ends := func(t Thread, l *live) {
		closing.Go(func() {
			if err := m.close(ctx, t, l); err != nil {
				log.Print(err) // it is taken up again at the next turn
			}
		})
	}
	defer closing.Wait()
	for _, t := range kept {
		m.mu.Lock()
		l := m.threads[t.Name]
		m.mu.Unlock()
		switch {
		case t.Closed && t.Status.State == Closed && l == nil:
			errs = append(errs, m.store.Forget(ctx, t.Name))
		case t.Closed:
			ends(t, l)
		case l == nil:
			errs = append(errs, m.add(ctx, t))
		default:
			errs = append(errs, m.again(ctx, l))
		}
		there[t.Name] = true
	}
	for _, l := range m.all() {
		if !there[l.Name] {
			ends(l.Thread, l)
		}
	}
	return errors.Join(errs...)
}

func (m *Manager) add(ctx context.Context, t Thread) error {
	l := &live{Thread: t, shut: func() {}}
	l.ctx, l.cancel = context.WithCancel(context.Background())
	l.quiet = time.Now()
	l.doing = Doing{State: t.Status.State, Since: t.Status.Since, Step: t.Status.Step, Error: t.Status.Error, Thread: t.Status.Title, Phase: t.Status.Phase, Notes: t.Status.Notes,
		Questions: t.Status.Questions, Talk: t.Status.Talk}
	if t.Status.Sandbox != "" {
		if t.Status.State == WaitsForPlace {
			l.doing.State = Idle // what it waited for knocks again
			if !t.Status.Linked {
				l.doing.State = Starting // its start was cut off, see compare
			}
		}
		shut, err := m.listen(t.Status.Port, m.between(l, t.Status.Sandbox, t.Status.Port))
		if err != nil {
			return err
		}
		l.shut = shut
	} else if t.Status.State != Failed {
		l.wants = t.Began
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	m.threads[t.Name] = l
	return nil
}

// again lets a thread wait for a place that failed only because its project was not there yet. Who writes both into the
// cluster at once does not say in which order they arrive.
func (m *Manager) again(ctx context.Context, l *live) error {
	m.mu.Lock()
	failed := l.doing.State == Failed && l.doing.Step == noProject
	m.mu.Unlock()
	if !failed {
		return nil
	}
	_, there, err := m.store.Project(ctx, l.Project)
	if there {
		m.mu.Lock()
		l.doing, l.wants = Doing{}, l.Began
		m.mu.Unlock()
	}
	return err
}

// Retry begins a thread again that failed before its session did, or whose sandbox is lost. One that broke later is only taken
// back and woken again, because the work lies in it.
func (m *Manager) Retry(ctx context.Context, name string) error {
	m.moves.Lock()
	defer m.moves.Unlock()
	m.mu.Lock()
	l := m.threads[name]
	m.mu.Unlock()
	if l == nil {
		return Refused("this thread is not open any more")
	}
	l.box.Lock()
	defer l.box.Unlock()
	m.mu.Lock()
	step, box, port, linked := l.doing.Step, l.Status.Sandbox, l.Status.Port, l.Status.Linked
	failed := canRetry(l.doing.State, step)
	m.mu.Unlock()
	if !failed {
		return Refused("there is nothing to try again: its session began")
	}
	if box != "" && step == "sandbox" {
		m.mu.Lock()
		l.doing.State, l.doing.Step, l.doing.Error, l.wants, l.back, l.given = Idle, "", "", time.Now(), time.Time{}, false
		m.odd = true
		m.mu.Unlock()
		return nil
	}
	if linked {
		if err := m.hub.Unlink(ctx, port); err != nil {
			return err
		}
	}
	if err := m.anew(ctx, l); err != nil {
		return err
	}
	log.Printf("%s is tried again", name)
	return nil
}

// canRetry says whether another try can help. A session whose turn failed goes on with the next message to it. A failure
// without a step is not one that this manager knows, so the work may still lie in the sandbox.
func canRetry(state, step string) bool { return state == Failed && step != "turn" && step != "" }

// begin takes up a start that was cut off, when the sandbox itself says that nothing was started in it.
func (m *Manager) begin(ctx context.Context, l *live, box string) error {
	m.moves.Lock()
	defer m.moves.Unlock()
	if m.closes(l) {
		return nil
	}
	l.box.Lock()
	defer l.box.Unlock()
	if m.closes(l) || l.Status.Sandbox != box {
		return nil
	}
	log.Printf("%s was left before its session began, and begins now", l.Name)
	return m.anew(ctx, l)
}

// anew removes the sandbox of a thread, and lets the thread wait to begin from the idea. The caller holds m.moves and l.box,
// and made sure that no work lies there.
func (m *Manager) anew(ctx context.Context, l *live) error {
	if l.Status.Sandbox != "" {
		if err := m.boxes.Delete(ctx, l.Status.Sandbox); err != nil {
			return err
		}
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	m.turn(l, asleep)
	l.shut()
	l.shut = func() {}
	l.Status.Sandbox, l.Status.Port, l.Status.Linked = "", 0, false
	l.doing, l.wants, l.told, l.loss, l.given = Doing{}, time.Now(), false, "", false
	return nil
}

// close takes the sandbox away. The thread stays in the store, unless it was removed there. It does not hold m.moves, so that
// others wake and sleep meanwhile. Its place is free when the sandbox is gone.
func (m *Manager) close(ctx context.Context, t Thread, l *live) error {
	if l != nil {
		m.mu.Lock()
		l.leaves, l.wants = true, time.Time{}
		l.cancel() // first, because one that does not answer would hold its box
		m.mu.Unlock()
		l.box.Lock()
		defer l.box.Unlock()
		m.mu.Lock()
		t = l.Thread
		m.mu.Unlock()
	}
	if t.Status.Linked {
		if err := m.hub.Unlink(ctx, t.Status.Port); err != nil {
			log.Printf("%s: %v", t.Name, err)
		}
	}
	if t.Status.Sandbox != "" {
		if err := m.boxes.Delete(ctx, t.Status.Sandbox); err != nil {
			return fmt.Errorf("%s: its sandbox is still there: %w", t.Name, err)
		}
	}
	m.mu.Lock()
	delete(m.threads, t.Name)
	delete(m.guests, l)
	delete(m.met, l)
	m.mu.Unlock()
	if l != nil {
		l.shut()
	}
	if err := m.store.SaveStatus(ctx, t.Name, Status{State: Closed, Since: time.Now().UTC(), Title: t.Status.Title, Phase: t.Status.Phase}); err != nil {
		return err
	}
	log.Printf("%s is closed", t.Name)
	return m.store.Forget(ctx, t.Name)
}

// compare corrects what the manager believes about its sandboxes, after its own start and when Substrate did something by
// itself. What was left halfway is brought to its end.
func (m *Manager) compare(ctx context.Context) error {
	m.moves.Lock()
	defer m.moves.Unlock()
	found, err := m.boxes.Look(ctx)
	if err != nil {
		return err
	}
	m.sweep(ctx, found)
	for _, l := range m.all() {
		m.mu.Lock()
		box, on := l.Status.Sandbox, l.place != asleep
		m.mu.Unlock()
		if box == "" {
			continue
		}
		f, there := found[box]
		if !there {
			f = Found{Is: broken, Why: "it is not there any more"}
		}
		switch f.Is {
		case fallsAsleep:
			log.Printf("%s was left while it fell asleep", l.Name)
			err = m.boxes.Sleep(ctx, box)
		case wakesUp:
			log.Printf("%s was left while it woke", l.Name)
			err = m.boxes.Wake(ctx, box)
		}
		if err != nil {
			log.Printf("%s: %v", l.Name, err)
			err = nil
			continue
		}
		m.mu.Lock()
		switch up := f.Is == runs || f.Is == wakesUp; {
		case up && !on:
			log.Printf("%s is awake already", l.Name)
			to := reading
			if m.taken(working) < m.Places {
				to = working
			}
			m.turn(l, to)
		case !up && on:
			log.Printf("%s fell asleep by itself", l.Name)
			m.turn(l, asleep)
		}
		known := l.given
		cut := l.doing.State == Starting && l.place == asleep && l.wants.IsZero() && !l.leaves
		if cut && there && f.Is != broken {
			l.wants = time.Now() // look finds out how far it came
		}
		again := !l.back.IsZero() && time.Since(l.back) < often
		m.mu.Unlock()
		if cut && !there {
			l.box.Lock()
			err = m.anew(ctx, l)
			l.box.Unlock()
			if err != nil {
				log.Printf("%s: %v", l.Name, err)
				err = nil
			}
			continue
		}
		if f.Is == broken && !known {
			log.Printf("%s: its sandbox broke: %s", l.Name, f.Why)
			m.broke(ctx, l, f, there, !again)
		}
	}
	return nil
}

// broke takes a session back to its last sleep that was saved, and wakes it to see how it stood then. The caller holds m.moves.
func (m *Manager) broke(ctx context.Context, l *live, f Found, there, may bool) {
	step := "sandbox"
	if !there {
		step, may, f.Why = lost, false, "Its sandbox is not there any more, so only what it pushed is left. Another try begins from the idea"
	} else if may && !f.Saved {
		step, f.Why = lost, "Its sandbox broke ("+f.Why+"). No sleep of it was saved yet, so only what it pushed is left. Another try begins from the idea"
	} else if may {
		if err := m.boxes.Revert(ctx, l.Status.Sandbox); err != nil {
			f.Why += ". It could not be taken back to its last sleep: " + err.Error()
			may = false
		}
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	if may && f.Saved {
		l.back, l.given = time.Now(), false
		l.loss = fmt.Sprintf("Its sandbox broke at %s UTC (%s). It is back at its last saved sleep, and what it did after that is lost.", l.back.UTC().Format("2006-01-02 15:04"), f.Why)
		l.doing, l.wants = Doing{State: Idle, Thread: l.doing.Thread, Phase: l.doing.Phase, Notes: l.doing.Notes}, l.back
		log.Printf("%s is back at its last saved sleep", l.Name)
		return
	}
	l.given = true
	l.doing, l.wants = Doing{State: Failed, Step: step, Error: f.Why, Thread: l.doing.Thread, Phase: l.doing.Phase, Notes: l.doing.Notes}, time.Time{}
}

// turn notes a new place. The caller holds m.mu.
func (m *Manager) turn(l *live, to place) {
	if (l.place == asleep) != (to == asleep) {
		l.cancel()
		l.ctx, l.cancel = context.WithCancel(context.Background())
	}
	l.place, l.got, l.quiet = to, time.Now(), time.Now()
	if to == asleep {
		l.seen.sleep(time.Now())
	}
	if to == working {
		l.wants = time.Time{}
	}
}

func (m *Manager) taken(p place) int {
	n := 0
	for _, l := range m.threads {
		if l.place == p {
			n++
		}
	}
	if m.check.place == p {
		n++
	}
	return n
}

func (m *Manager) sorted() []*live {
	all := make([]*live, 0, len(m.threads))
	for _, l := range m.threads {
		all = append(all, l)
	}
	sort.Slice(all, func(i, j int) bool {
		if all[i].Began.Equal(all[j].Began) {
			return all[i].Name < all[j].Name
		}
		return all[i].Began.Before(all[j].Began)
	})
	return all
}

func (m *Manager) all() []*live {
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.sorted()
}

// look asks a session that is awake what it does, links its Inbox, and puts it to sleep when it has nothing to do.
func (m *Manager) look(ctx context.Context, l *live) error {
	m.mu.Lock()
	asked, cancel := context.WithTimeout(l.ctx, stateTime) // so that nobody waits for it who closes the thread
	m.mu.Unlock()
	defer cancel()
	defer context.AfterFunc(ctx, cancel)()
	var now Doing
	awake, err := m.ask(asked, l, "GET", "/state", nil, &now)
	if err != nil && awake {
		return err
	}
	m.mu.Lock()
	l.owes = time.Time{}
	if !awake || m.threads[l.Name] != l {
		m.mu.Unlock()
		return nil
	}
	l.doing = now
	if now.Busy {
		l.quiet = time.Now()
	}
	// Who is linked had a session, and then "waiting" only means that the file with its state is gone.
	box, never := l.Status.Sandbox, now.State == "waiting" && !l.Status.Linked
	link := !l.Status.Linked && now.State != "starting" && now.State != "waiting" && (now.State != Failed || now.Step == "turn")
	tired := time.Since(l.quiet) >= m.Idle && l.wants.IsZero()
	m.mu.Unlock()
	if never {
		return m.begin(ctx, l, box)
	}
	if link {
		var offer struct{ Code string }
		if awake, err := m.ask(ctx, l, "POST", "/offer", nil, &offer); !awake || err != nil {
			return err
		}
		if err := m.hub.Link(ctx, offer.Code, l.Status.Port); err != nil {
			return fmt.Errorf("its Inbox could not be linked: %w", err)
		}
		m.mu.Lock()
		l.Status.Linked = true
		m.mu.Unlock()
		return nil
	}
	if tired {
		m.moves.Lock()
		defer m.moves.Unlock()
		return m.sleep(ctx, l, func() bool { return time.Since(l.quiet) >= m.Idle })
	}
	return nil
}

// ask calls `inside` in a sandbox, when it is awake. Substrate wakes a sleeping one for any call, so none may go there.
func (m *Manager) ask(ctx context.Context, l *live, method, path string, body []byte, into any) (awake bool, err error) {
	l.box.Lock()
	defer l.box.Unlock()
	m.mu.Lock()
	awake = l.place != asleep
	m.mu.Unlock()
	if !awake {
		return false, nil
	}
	return true, m.callFor(ctx, max(20*time.Second, until(ctx)), l.Status.Sandbox, method, path, body, into)
}

// until says how long ctx still has, and zero when it has no end.
func until(ctx context.Context) time.Duration {
	if end, ok := ctx.Deadline(); ok {
		return time.Until(end)
	}
	return 0
}

func (m *Manager) call(ctx context.Context, sandbox, method, path string, body []byte, into any) error {
	return m.callFor(ctx, 20*time.Second, sandbox, method, path, body, into)
}

func (m *Manager) callFor(ctx context.Context, long time.Duration, sandbox, method, path string, body []byte, into any) error {
	ctx, cancel := context.WithTimeout(ctx, long)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, method, "http://inside"+path, bytes.NewReader(body))
	if err != nil {
		return err
	}
	res, err := m.boxes.Do(sandbox, req)
	if err != nil {
		return err
	}
	defer res.Body.Close()
	data, err := io.ReadAll(io.LimitReader(res.Body, 1<<20))
	if err != nil {
		return err
	}
	if res.StatusCode >= 300 {
		return fmt.Errorf("%s in the sandbox: %d %s", path, res.StatusCode, strings.TrimSpace(string(data)))
	}
	if into == nil {
		return nil
	}
	return json.Unmarshal(data, into)
}

// sleep puts a session to sleep when `still` holds, asked at the last moment. The caller holds m.moves.
func (m *Manager) sleep(ctx context.Context, l *live, still func() bool) error {
	if m.closes(l) { // whoever closes it holds its box for as long as that takes
		return nil
	}
	l.box.Lock()
	defer l.box.Unlock()
	m.mu.Lock()
	goes, quiet := l.place != asleep && !l.leaves && still(), l.quiet
	m.mu.Unlock()
	if !goes {
		return nil
	}
	// Who asked for its place may give up meanwhile, and a sandbox that falls asleep must not be left halfway.
	ctx, cancel := context.WithTimeout(context.WithoutCancel(ctx), 2*time.Minute)
	defer cancel()
	// What it did a second ago is not what it does now: an answer may have reached it meanwhile.
	var now Doing
	if err := m.call(ctx, l.Status.Sandbox, "GET", "/state", nil, &now); err != nil {
		return err
	}
	if now.Busy {
		m.mu.Lock()
		l.doing, l.quiet = now, time.Now()
		m.mu.Unlock()
		return nil
	}
	// The door is closed first. The Inbox calls again as soon as its connection ends, and a call that comes while the sandbox
	// falls asleep would wake it.
	m.mu.Lock()
	was := l.place
	l.doing = now
	if was == working && l.quiet.After(quiet) { // somebody needed it while it was asked
		m.mu.Unlock()
		return nil
	}
	end := l.cancel
	l.cancel = func() {}
	m.turn(l, asleep)
	m.mu.Unlock()
	m.arrive(l)
	end()
	if err := m.boxes.Sleep(ctx, l.Status.Sandbox); err != nil {
		m.mu.Lock()
		m.turn(l, was)
		m.mu.Unlock()
		return fmt.Errorf("it does not fall asleep: %w", err)
	}
	log.Printf("%s sleeps", l.Name)
	return nil
}

// wake gives a session a place. The caller holds m.moves and made sure that the place is free.
func (m *Manager) wake(ctx context.Context, l *live, to place, why string) error {
	if m.closes(l) {
		return errCloses
	}
	l.box.Lock()
	defer l.box.Unlock()
	if m.closes(l) {
		return errCloses
	}
	m.mu.Lock()
	was := l.place
	if was != asleep {
		m.turn(l, to)
	}
	m.mu.Unlock()
	if was != asleep {
		return nil
	}
	// Who asked may give up meanwhile. Then the sandbox would run, and nobody here would know.
	ctx, cancel := context.WithTimeout(context.WithoutCancel(ctx), time.Minute)
	defer cancel()
	began := time.Now()
	if l.Status.Sandbox == "" {
		return m.start(ctx, l)
	}
	// Substrate frees a place only a moment after the one before has fallen asleep.
	err := m.boxes.Wake(ctx, l.Status.Sandbox)
	for errors.Is(err, errFull) && time.Since(began) < m.Hold {
		time.Sleep(200 * time.Millisecond)
		m.strays(ctx)
		err = m.boxes.Wake(ctx, l.Status.Sandbox)
	}
	if err != nil {
		if !errors.Is(err, errFull) {
			m.strange()
		}
		return err
	}
	m.mu.Lock()
	m.turn(l, to)
	m.mu.Unlock()
	log.Printf("%s woke in %s: %s", l.Name, time.Since(began).Round(time.Millisecond), why)
	return nil
}

var errCloses = errors.New("the thread is being closed")

func (m *Manager) closes(l *live) bool {
	m.mu.Lock()
	defer m.mu.Unlock()
	return l.leaves
}

// act lets each sandbox act as the GitHub account that its project names now. A person can name one, or another one, while
// its sessions are at work.
func (m *Manager) act(ctx context.Context) error {
	var errs []error
	for _, l := range m.all() {
		m.mu.Lock()
		box, acts, leaves := l.Status.Sandbox, l.acts, l.leaves
		m.mu.Unlock()
		p, there, err := m.store.Project(ctx, l.Project)
		if err != nil || !there || box == "" || leaves || acts != nil && *acts == p.Account {
			errs = append(errs, err)
			continue
		}
		if err := m.boxes.Act(ctx, box, p.Account); err != nil {
			errs = append(errs, fmt.Errorf("%s does not act as %q yet: %w", l.Name, p.Account, err))
			continue
		}
		m.mu.Lock()
		if l.Status.Sandbox == box {
			l.acts = &p.Account
		}
		m.mu.Unlock()
	}
	return errors.Join(errs...)
}

// strays puts sandboxes back to sleep that run although nobody here woke them. Substrate wakes one for any request, and it
// would hold a place that others wait for. The caller holds m.moves.
func (m *Manager) strays(ctx context.Context) {
	found, err := m.boxes.Look(ctx)
	if err != nil {
		log.Print(err)
		return
	}
	for _, l := range m.all() {
		if !l.box.TryLock() { // it is being woken
			continue
		}
		m.mu.Lock()
		box, on := l.Status.Sandbox, l.place != asleep
		m.mu.Unlock()
		if box != "" && !on && found[box].Is == runs {
			log.Printf("%s was woken by something else, and sleeps again", l.Name)
			if err := m.boxes.Sleep(ctx, box); err != nil {
				log.Printf("%s: %v", l.Name, err)
			}
		}
		l.box.Unlock()
	}
}

// start makes the sandbox of a thread and begins the session in it. What the session does then stands in its state.
func (m *Manager) start(ctx context.Context, l *live) error {
	fail := func(step string, err error) error {
		m.mu.Lock()
		defer m.mu.Unlock()
		l.doing, l.wants = Doing{State: Failed, Since: time.Now().UTC(), Step: step, Error: err.Error()}, time.Time{}
		return nil
	}
	p, there, err := m.store.Project(ctx, l.Project)
	if err != nil {
		return err
	}
	if !there {
		return fail(noProject, fmt.Errorf("there is no project %s", l.Project))
	}
	id := make([]byte, 8)
	if _, err := rand.Read(id); err != nil {
		return err
	}
	box, port := "t-"+hex.EncodeToString(id), m.freePort()
	repos := []map[string]string{}
	for _, r := range p.Repos {
		repos = append(repos, map[string]string{"url": "https://github.com/" + r.Name, "folder": r.Folder})
	}
	body, err := json.Marshal(map[string]any{"project": p.Name, "repos": repos, "idea": l.Idea, "model": l.Model, "inbox_port": port, "inbox_url": m.inboxFor()})
	if err != nil {
		return err
	}
	shut, err := m.listen(port, m.between(l, box, port))
	if err != nil {
		return fail("sandbox", err)
	}
	// Written down before there is a sandbox: a manager that is cut off here would else begin a second one, and nobody would
	// know of the first.
	m.mu.Lock()
	was := l.Status
	now := was
	now.Sandbox, now.Port, now.State, now.Since = box, port, Starting, time.Now().UTC()
	m.mu.Unlock()
	if err := m.store.SaveStatus(ctx, l.Name, now); err != nil {
		shut()
		return fmt.Errorf("its sandbox could not be written down, so none is made: %w", err)
	}
	m.mu.Lock()
	l.Status, l.shut = now, shut
	m.mu.Unlock()
	undo := func(err error) error {
		if gone := m.boxes.Delete(context.WithoutCancel(ctx), box); gone != nil {
			log.Printf("%s: the sandbox %s is left over: %v", l.Name, box, gone) // it keeps its name, so the next try removes it
		} else {
			shut()
			m.mu.Lock()
			l.Status, l.shut, l.told = was, func() {}, false
			m.mu.Unlock()
		}
		if errors.Is(err, errFull) {
			return err
		}
		return fail("sandbox", err)
	}
	if err := m.boxes.Create(ctx, box, p.Account); err != nil {
		return undo(err)
	}
	if err := m.boxes.Wake(ctx, box); err != nil {
		return undo(err)
	}
	if err := m.call(ctx, box, "POST", "/start", body, nil); err != nil {
		return undo(err)
	}
	m.mu.Lock()
	l.doing = Doing{State: "starting", Since: time.Now().UTC(), Busy: true}
	m.turn(l, working)
	m.mu.Unlock()
	log.Printf("%s starts in %s", l.Name, box)
	return m.tell(ctx, l)
}

func (m *Manager) freePort() int {
	m.mu.Lock()
	defer m.mu.Unlock()
	used := map[int]bool{}
	for _, l := range m.threads {
		used[l.Status.Port] = true
	}
	port := firstPort
	for used[port] {
		port++
	}
	return port
}

// tell writes what became of a thread into the store, when it is something else than what stands there.
func (m *Manager) tell(ctx context.Context, l *live) error {
	m.mu.Lock()
	now := l.Status
	now.Awake, now.Title, now.Phase, now.Notes = l.place != asleep, l.doing.Thread, l.doing.Phase, slices.Clone(l.doing.Notes)
	if l.loss != "" && !slices.Contains(now.Notes, l.loss) {
		now.Notes = append(now.Notes, l.loss)
	}
	if now.Awake && !l.owes.IsZero() && time.Since(l.owes) > time.Minute {
		now.Notes = append(now.Notes, "It has not said what it does since "+l.owes.UTC().Format("15:04")+" UTC, so this may be old. Look into its Inbox or its terminal.")
	}
	now.Step, now.Error, now.Questions, now.Talk = l.doing.Step, l.doing.Error, l.doing.Questions, l.doing.Talk
	switch {
	case !l.wants.IsZero():
		now.State = WaitsForPlace
	case l.doing.State == Idle && l.doing.Questions > 0:
		now.State = WaitsForYou
	case l.doing.State != "":
		now.State = l.doing.State
	}
	if now.State != l.Status.State {
		now.Since = time.Now().UTC()
	}
	same := reflect.DeepEqual(now, l.Status) && l.told
	// Its sandbox and its port stay what they are, and others read them without waiting for this.
	s := &l.Status
	s.Awake, s.State, s.Since, s.Step, s.Error, s.Title, s.Phase, s.Notes = now.Awake, now.State, now.Since, now.Step, now.Error, now.Title, now.Phase, now.Notes
	s.Questions, s.Talk = now.Questions, now.Talk
	l.told = true
	m.mu.Unlock()
	if same {
		return nil
	}
	if err := m.store.SaveStatus(ctx, l.Name, now); err != nil {
		m.mu.Lock()
		l.told = false
		m.mu.Unlock()
		return fmt.Errorf("%s: what became of it could not be written down: %w", l.Name, err)
	}
	return nil
}
