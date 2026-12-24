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
	"io/fs"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"
)

// Thread is what is kept of a thread. The rest is asked from its sandbox.
type Thread struct {
	ID    string    `json:"id"` // also the name of the sandbox. Never used twice
	Repo  string    `json:"repo"`
	Idea  string    `json:"idea"`
	Port  int       `json:"port"` // where the Inbox of the cluster finds the Inbox of this thread
	Model string    `json:"model,omitempty"`
	Began time.Time `json:"began"`
	// Linked says that the Inbox of the cluster knows the one of this thread.
	Linked bool `json:"linked"`
}

// What the session is doing, as `inside` says it.
type Doing struct {
	State string    `json:"state"`
	Since time.Time `json:"since"`
	Busy  bool      `json:"busy"` // it must not fall asleep now
	Step  string    `json:"step,omitempty"`
	Error string    `json:"error,omitempty"`
}

type live struct {
	Thread
	mu     sync.Mutex // held while the sandbox falls asleep or wakes
	awake  bool
	quiet  time.Time // since when nobody needed the session, as far as the manager saw
	doing  Doing
	ctx    context.Context // ends when the sandbox falls asleep, and takes open streams with it
	cancel context.CancelFunc
	seen   window
}

type Manager struct {
	boxes  Sandboxes
	file   string
	idle   time.Duration
	hub    Hub
	listen func(port int, h http.Handler) error

	starting sync.Mutex // one start at a time, so that no two threads get the same port
	mu       sync.Mutex // also for Linked, which is written while both locks are held
	threads  map[string]*live
}

const firstPort = 4100

func NewManager(boxes Sandboxes, hub Hub, dir string, idle time.Duration, listen func(int, http.Handler) error) (*Manager, error) {
	m := &Manager{boxes: boxes, file: filepath.Join(dir, "threads.json"), idle: idle, hub: hub, listen: listen, threads: map[string]*live{}}
	data, err := os.ReadFile(m.file)
	if err != nil && !errors.Is(err, fs.ErrNotExist) {
		return nil, err
	}
	var kept []Thread
	if len(data) > 0 {
		if err := json.Unmarshal(data, &kept); err != nil {
			return nil, fmt.Errorf("%s: %w", m.file, err)
		}
	}
	ctx, cancel := context.WithTimeout(context.Background(), time.Minute)
	defer cancel()
	awake, err := boxes.Awake(ctx)
	if err != nil {
		return nil, err
	}
	for _, t := range kept {
		if err := m.add(t, awake[t.ID]); err != nil {
			return nil, err
		}
	}
	return m, nil
}

func (m *Manager) add(t Thread, awake bool) error {
	l := &live{Thread: t}
	l.turn(awake)
	if err := m.listen(t.Port, m.between(l)); err != nil {
		return err
	}
	m.mu.Lock()
	defer m.mu.Unlock()
	m.threads[t.ID] = l
	return nil
}

// turn notes that the sandbox is awake or asleep from now on. The caller holds l.mu, or is the only one who knows l.
func (l *live) turn(awake bool) {
	l.awake, l.quiet = awake, time.Now()
	if l.cancel != nil {
		l.cancel()
	}
	l.ctx, l.cancel = context.WithCancel(context.Background())
	if !awake {
		l.seen.sleep(time.Now())
	}
}

func (m *Manager) save() error {
	m.mu.Lock()
	defer m.mu.Unlock()
	kept := make([]Thread, 0, len(m.threads))
	for _, l := range m.threads {
		kept = append(kept, l.Thread)
	}
	sort.Slice(kept, func(i, j int) bool { return kept[i].Began.Before(kept[j].Began) })
	data, err := json.MarshalIndent(kept, "", " ")
	if err != nil {
		return err
	}
	if err := os.WriteFile(m.file+".new", data, 0o600); err != nil {
		return err
	}
	return os.Rename(m.file+".new", m.file)
}

// Start makes a sandbox and begins the thread in it. It comes back when the sandbox has taken the thread on. What the
// session does then stands in its state.
func (m *Manager) Start(ctx context.Context, repo, idea, model string) (Thread, error) {
	m.starting.Lock()
	defer m.starting.Unlock()
	id := make([]byte, 8)
	if _, err := rand.Read(id); err != nil {
		return Thread{}, err
	}
	t := Thread{ID: "t-" + hex.EncodeToString(id), Repo: repo, Idea: idea, Model: model, Began: time.Now().UTC(), Port: m.freePort()}
	if err := m.boxes.Create(ctx, t.ID); err != nil {
		return Thread{}, fmt.Errorf("the sandbox could not be made: %w", err)
	}
	undo := func(err error) (Thread, error) {
		m.mu.Lock()
		delete(m.threads, t.ID)
		m.mu.Unlock()
		return Thread{}, errors.Join(err, m.boxes.Delete(context.WithoutCancel(ctx), t.ID), m.save())
	}
	if err := m.boxes.Wake(ctx, t.ID); err != nil {
		return undo(fmt.Errorf("the sandbox did not start: %w", err))
	}
	body, err := json.Marshal(map[string]any{"repo": repo, "idea": idea, "inbox_port": t.Port, "model": model})
	if err != nil {
		return undo(err)
	}
	if err := m.ask(ctx, t.ID, "POST", "/start", body, nil); err != nil {
		return undo(err)
	}
	if err := m.add(t, true); err != nil {
		return undo(err)
	}
	return t, m.save()
}

func (m *Manager) freePort() int {
	m.mu.Lock()
	defer m.mu.Unlock()
	taken := map[int]bool{}
	for _, l := range m.threads {
		taken[l.Port] = true
	}
	port := firstPort + 1
	for taken[port] {
		port++
	}
	return port
}

// ask calls `inside` in a sandbox that is awake.
func (m *Manager) ask(ctx context.Context, id, method, path string, body []byte, into any) error {
	ctx, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, method, "http://inside"+path, bytes.NewReader(body))
	if err != nil {
		return err
	}
	res, err := m.boxes.Do(id, req)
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

func (m *Manager) all() []*live {
	m.mu.Lock()
	defer m.mu.Unlock()
	all := make([]*live, 0, len(m.threads))
	for _, l := range m.threads {
		all = append(all, l)
	}
	sort.Slice(all, func(i, j int) bool { return all[i].Began.Before(all[j].Began) })
	return all
}

// Watch looks after all threads until ctx ends: it links their Inboxes, and puts to sleep who has nothing to do.
func (m *Manager) Watch(ctx context.Context, every time.Duration) {
	for {
		for _, l := range m.all() {
			if err := m.look(ctx, l); err != nil {
				log.Printf("%s: %v", l.ID, err)
			}
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(every):
		}
	}
}

func (m *Manager) look(ctx context.Context, l *live) error {
	l.mu.Lock()
	defer l.mu.Unlock()
	if !l.awake {
		return nil
	}
	var now Doing
	if err := m.ask(ctx, l.ID, "GET", "/state", nil, &now); err != nil {
		return err
	}
	if now.Busy {
		l.quiet = time.Now()
	}
	l.doing = now
	if !l.Linked && now.State != "starting" && now.State != "waiting" && (now.State != "failed" || now.Step == "turn") {
		var offer struct{ Code string }
		if err := m.ask(ctx, l.ID, "POST", "/offer", nil, &offer); err != nil {
			return err
		}
		// Linking asks the Inbox of the sandbox through the go-between, which takes the same lock.
		l.mu.Unlock()
		err := m.hub.Link(ctx, offer.Code, l.Port)
		l.mu.Lock()
		if err != nil {
			return fmt.Errorf("its Inbox could not be linked: %w", err)
		}
		m.mu.Lock()
		l.Linked = true
		m.mu.Unlock()
		if err := m.save(); err != nil {
			return err
		}
	}
	if !l.awake || time.Since(l.quiet) < m.idle {
		return nil
	}
	if err := m.boxes.Sleep(ctx, l.ID); err != nil {
		return fmt.Errorf("it does not fall asleep: %w", err)
	}
	l.turn(false)
	log.Printf("%s sleeps", l.ID)
	return nil
}

// wake makes sure that the sandbox runs. The caller holds l.mu.
func (m *Manager) wake(ctx context.Context, l *live, why string) error {
	if l.awake {
		l.quiet = time.Now()
		return nil
	}
	began := time.Now()
	// Who asked may give up meanwhile. Then the sandbox would run, and nobody here would know.
	ctx, cancel := context.WithTimeout(context.WithoutCancel(ctx), 30*time.Second)
	defer cancel()
	if err := m.boxes.Wake(ctx, l.ID); err != nil {
		return err
	}
	l.turn(true)
	log.Printf("%s woke in %s: %s", l.ID, time.Since(began).Round(time.Millisecond), why)
	return nil
}
