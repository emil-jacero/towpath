package main

import (
	"log"
	"net/http"
	"regexp"
	"sync"
	"time"
)

// A window that shows a thread reads it again and again while its session sleeps, and must not wake it. A person who opens
// the thread must. The Inbox passes both on in the same way, so they are told apart here, where the window itself asks.
//
// Seen in Plannotator 0.29.51 (evidence of piece 3): who opens a thread lets the window ask for the thread and for its
// question in the same moment. A window that is left open does that too, once, when the session falls asleep.

var aThread = regexp.MustCompile(`^/api/inbox/m/([^/]+)/(threads/[^/]+?)(/ask)?$`)

const (
	together = 500 * time.Millisecond
	notices  = 3 * time.Second // so long after a session fell asleep a window can take to see it
)

type windows struct {
	mu sync.Mutex
	of map[string]*shown // by the name that each window gives itself
}

// shown is what one window shows.
type shown struct {
	thread string
	last   time.Time
	reads  time.Time // when it asked for the thread
	asks   time.Time // when it asked for its question
	saw    time.Time // the sleep that it has noticed
	wants  bool      // a person opened the thread, and the session is not awake yet
}

// opens says whether a person opens a thread with this. `slept` is when its session fell asleep last.
func (w *windows) opens(name, thread string, asks bool, now, slept time.Time) bool {
	w.mu.Lock()
	defer w.mu.Unlock()
	if w.of == nil {
		w.of = map[string]*shown{}
	}
	for n, s := range w.of {
		if now.Sub(s.last) > 24*time.Hour {
			delete(w.of, n)
		}
	}
	s := w.of[name]
	if s == nil || s.thread != thread {
		s = &shown{thread: thread, wants: true}
		w.of[name] = s
	}
	s.last = now
	if asks {
		s.asks = now
	} else {
		s.reads = now
	}
	if s.asks.IsZero() || s.reads.IsZero() || s.asks.Sub(s.reads).Abs() > together {
		return s.wants
	}
	s.asks, s.reads = time.Time{}, time.Time{}
	if !s.wants && now.Sub(slept) < notices && !s.saw.Equal(slept) {
		s.saw = slept
		return false
	}
	s.wants = true
	return true
}

// open notes that the session is awake.
func (w *windows) open(name, thread string) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if s := w.of[name]; s != nil && s.thread == thread {
		s.wants = false
	}
}

// opened wakes the session of a thread when a person opens it in the Inbox, and returns when it is awake.
func (w *web) opened(r *http.Request) {
	at := aThread.FindStringSubmatch(r.URL.Path)
	if at == nil || r.Method != http.MethodGet {
		return
	}
	port := w.hub.Port(at[1])
	var l *live
	for _, one := range w.all() {
		w.mu.Lock()
		if port != 0 && one.Status.Port == port {
			l = one
		}
		w.mu.Unlock()
	}
	if l == nil {
		return
	}
	l.seen.mu.Lock()
	slept := l.seen.asleep
	l.seen.mu.Unlock()
	name, thread := r.Header.Get("X-Plannotator-Load"), at[1]+"/"+at[2]
	if !w.windows.opens(name, thread, at[3] != "", time.Now(), slept) {
		return
	}
	w.mu.Lock()
	l.quiet = time.Now()
	w.mu.Unlock()
	if err := w.read(r.Context(), l, "a person opened it"); err != nil {
		log.Printf("%s does not wake: %v", l.Name, err) // the window asks again, and still wants it
		return
	}
	w.windows.open(name, thread)
}
