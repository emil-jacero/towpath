package main

import (
	"context"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"regexp"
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

func (m *Manager) between(l *live) http.Handler {
	pass := &httputil.ReverseProxy{
		FlushInterval: -1,
		Rewrite: func(p *httputil.ProxyRequest) {
			p.SetURL(&url.URL{Scheme: "http", Host: "inside"})
		},
		Transport: roundTrip(func(r *http.Request) (*http.Response, error) { return m.boxes.Do(l.ID, r) }),
		ErrorHandler: func(_ http.ResponseWriter, r *http.Request, err error) {
			if r.Context().Err() == nil {
				log.Printf("%s: %s: %v", l.ID, r.URL.Path, err)
			}
			panic(http.ErrAbortHandler)
		},
	}
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		writes := r.Method != http.MethodGet && r.Method != http.MethodHead
		reads := oneThread.MatchString(r.URL.Path)
		l.mu.Lock()
		needs := writes || reads && l.seen.read(r.URL.Path, l.awake, time.Now())
		if !l.awake && !needs {
			var err error
			if needs, err = m.hub.Held(l.Port); err != nil {
				log.Printf("%s: %v", l.ID, err)
			}
		}
		if !l.awake && !needs {
			l.mu.Unlock()
			// No answer at all is what the other side gets from a computer that sleeps.
			panic(http.ErrAbortHandler)
		}
		if needs {
			if err := m.wake(r.Context(), l, r.Method+" "+r.URL.Path); err != nil {
				l.mu.Unlock()
				log.Printf("%s does not wake: %v", l.ID, err)
				panic(http.ErrAbortHandler)
			}
		}
		asleep := l.ctx
		l.mu.Unlock()
		ctx, cancel := context.WithCancel(r.Context())
		defer cancel()
		defer context.AfterFunc(asleep, cancel)()
		pass.ServeHTTP(w, r.WithContext(ctx))
	})
}

type roundTrip func(*http.Request) (*http.Response, error)

func (f roundTrip) RoundTrip(r *http.Request) (*http.Response, error) { return f(r) }
