package main

import (
	"context"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"regexp"
	"strings"
	"sync"
	"time"
)

// The Inbox of the cluster is linked to `localhost:<port>` for each thread, and there the manager passes everything on to
// the Inbox in the sandbox. While the session sleeps, the other side knocks again and again. That must not wake it. A
// person who opens a question must, and so must an answer. When the Inbox of the cluster knows already that the session is
// away, it keeps the answer until the session is back, and only knocks.

var oneThread = regexp.MustCompile(`/threads/[^/]+$`)

// window remembers which threads a window shows. One that stays open reads its thread again every few seconds once the
// session sleeps, and would keep it from sleeping for good.
type window struct {
	mu     sync.Mutex
	asleep time.Time
	open   map[string]time.Time // each thread that was read while the session was awake, and when it was read last
}

const pause = 10 * time.Second

// read says whether a person needs the session because of this. A thread that was read already is on their screen, also
// when their window reads it again, as it does each time the router ends its connection after five minutes.
func (w *window) read(path string, awake bool, now time.Time) (needs bool) {
	w.mu.Lock()
	defer w.mu.Unlock()
	if w.open == nil {
		w.open = map[string]time.Time{}
	}
	last, was := w.open[path]
	if awake {
		w.open[path] = now
		return !was
	}
	if was && last.Before(w.asleep) {
		last = w.asleep
	}
	if was && now.Sub(last) < pause {
		w.open[path] = now
		return false
	}
	return true
}

func (w *window) sleep(now time.Time) {
	w.mu.Lock()
	defer w.mu.Unlock()
	w.asleep = now
}

// between is the door of one thread: what the Inbox of the cluster asks at its port goes to its sandbox, or not.
func (m *Manager) between(l *live, box string, port int) http.Handler {
	pass := &httputil.ReverseProxy{
		FlushInterval: -1,
		Rewrite: func(p *httputil.ProxyRequest) {
			p.SetURL(&url.URL{Scheme: "http", Host: "inside"})
		},
		Transport: roundTrip(func(r *http.Request) (*http.Response, error) {
			return m.pass(l, box, r)
		}),
		ModifyResponse: func(r *http.Response) error {
			if r.StatusCode == 200 && strings.HasSuffix(r.Request.URL.Path, "/device/threads") {
				m.mu.Lock()
				l.listed = time.Now()
				m.mu.Unlock()
			}
			return nil
		},
		ErrorHandler: func(_ http.ResponseWriter, r *http.Request, err error) {
			if r.Context().Err() == nil {
				log.Printf("%s: %s: %v", l.Name, r.URL.Path, err)
			}
			panic(http.ErrAbortHandler)
		},
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !m.lets(r, l, port) {
			if m.placeOf(l) == asleep {
				// No answer at all is what the other side gets from a computer that sleeps.
				panic(http.ErrAbortHandler)
			}
			// It can be read, and has no place to work. The Inbox keeps the answer and brings it again.
			http.Error(w, "the session waits for a place", http.StatusServiceUnavailable)
			return
		}
		m.mu.Lock()
		awake, sleeps := l.place != asleep, l.ctx
		m.mu.Unlock()
		if !awake { // since a moment ago
			panic(http.ErrAbortHandler)
		}
		ctx, cancel := context.WithCancel(r.Context())
		defer cancel()
		defer context.AfterFunc(sleeps, cancel)()
		pass.ServeHTTP(w, r.WithContext(ctx))
	})
}

// pass hands a request to a sandbox, unless that fell asleep since the request was let in.
func (m *Manager) pass(l *live, box string, r *http.Request) (*http.Response, error) {
	began := time.Now()
	m.mu.Lock()
	if l.place == asleep {
		m.mu.Unlock()
		return nil, context.Canceled
	}
	if l.under == nil {
		l.under = map[*http.Request]time.Time{}
	}
	l.under[r] = began
	m.mu.Unlock()
	defer func() { m.mu.Lock(); delete(l.under, r); m.mu.Unlock() }()
	return m.boxes.Do(box, r)
}

// arrive waits until the requests that are on their way to a sandbox have reached it. The router of Substrate goes on with
// one that was given up meanwhile, and would wake the sandbox right after it fell asleep. One that takes longer than a
// second is there already, and only its answer is not.
func (m *Manager) arrive(l *live) {
	for {
		var on bool
		m.mu.Lock()
		for _, began := range l.under {
			on = on || time.Since(began) < time.Second
		}
		m.mu.Unlock()
		if !on {
			return
		}
		time.Sleep(5 * time.Millisecond)
	}
}

// lets says whether a request may go to the session, and wakes the session for it when a person needs it.
func (m *Manager) lets(r *http.Request, l *live, port int) bool {
	what := r.Method + " " + r.URL.Path
	writes := r.Method != http.MethodGet && r.Method != http.MethodHead
	if writes && !light(r.URL.Path) {
		// The Inbox tries again at once, so it is held here for a moment.
		for end := time.Now().Add(m.Hold); ; time.Sleep(100 * time.Millisecond) {
			if m.answer(r.Context(), l, time.Now()) {
				return true
			}
			if time.Now().After(end) || r.Context().Err() != nil || m.placeOf(l) == asleep {
				return false
			}
		}
	}
	m.mu.Lock()
	awake := l.place != asleep
	opens := !writes && oneThread.MatchString(r.URL.Path) && l.seen.read(r.URL.Path, awake, time.Now())
	if opens || writes && !strings.HasSuffix(r.URL.Path, "/seen") {
		l.quiet = time.Now()
	}
	m.mu.Unlock()
	if awake {
		return true
	}
	if !opens {
		held, err := m.hub.Held(port)
		if err != nil {
			log.Printf("%s: %v", l.Name, err)
		}
		if !held.Answer.IsZero() && m.answer(r.Context(), l, held.Answer) {
			return true
		}
		if !held.Light {
			return false
		}
		what = "a choice was picked"
	}
	if err := m.read(r.Context(), l, what); err != nil {
		log.Printf("%s does not wake: %v", l.Name, err)
		return false
	}
	return true
}

type roundTrip func(*http.Request) (*http.Response, error)

func (f roundTrip) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }
