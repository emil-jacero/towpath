package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

// The times are those of real windows (evidence of piece 3).
func TestWhoOpensAThread(t *testing.T) {
	at := time.Now()
	after := func(s float64) time.Time { return at.Add(time.Duration(s * float64(time.Second))) }
	type ask struct {
		s        float64
		window   string
		what     string
		question bool
		opens    bool
	}
	shows := []ask{{-60, "one", "a", false, true}, {-60, "one", "a", true, true}}
	notices := []ask{{0.1, "one", "a", true, false}, {0.1, "one", "a", false, false}}
	left := []ask{{1.5, "one", "a", false, false}, {2.8, "one", "a", false, false}, {7, "one", "a", false, false}, {12, "one", "a", false, false}}
	for name, more := range map[string][]ask{
		"left open":                  nil,
		"opened again from the list": {{16, "one", "a", false, false}, {16.01, "one", "a", true, true}, {16.3, "one", "a", false, true}},
		"its question first":         {{16, "one", "a", true, false}, {16.01, "one", "a", false, true}},
		"another window":             {{13, "two", "a", false, true}},
		"another thread, and back":   {{13, "one", "b", false, true}, {14, "one", "a", false, true}},
		"its question alone":         {{13, "one", "a", true, false}, {17, "one", "a", false, false}},
	} {
		w := &windows{}
		for i, a := range append(append(append(append([]ask{}, shows...), notices...), left...), more...) {
			slept := at
			if a.s < 0 {
				slept = time.Time{}
			}
			if got := w.opens(a.window, a.what, a.question, after(a.s), slept); got != a.opens {
				t.Errorf("%s: number %d, after %.1f s: %v", name, i, a.s, got)
			}
			if a.s < 0 {
				w.open(a.window, a.what)
			}
		}
	}
	// It noticed the sleep, and somebody opens it again within the same three seconds.
	w := &windows{}
	for _, a := range append(append([]ask{}, shows...), notices...) {
		w.opens(a.window, a.what, a.question, after(a.s), at)
		w.open(a.window, a.what)
	}
	w.opens("one", "a", false, after(2), at)
	if !w.opens("one", "a", true, after(2), at) {
		t.Error("opened again two seconds after it fell asleep")
	}
}

func TestOpenedAgainWakesAndLeftOpenDoesNot(t *testing.T) {
	w := build(t)
	l := w.thread()
	page, _ := pageOf(w, "")
	inbox := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {}))
	defer inbox.Close()
	door := httptest.NewServer(page.inbox(inbox.URL[strings.LastIndex(inbox.URL, ":")+1:]))
	defer door.Close()
	thread := fmt.Sprintf("%s/api/inbox/m/ibx_%d/threads/msg_1", door.URL, l.Status.Port)
	get := func(path string) { t.Helper(); send(t, "GET", thread+path, "", "X-Plannotator-Load", "one") }
	get("")
	get("/ask")
	w.nap(l)
	get("/ask")
	get("")
	get("")
	w.are("its window stays open", map[*live]place{l: asleep})
	get("")
	get("/ask")
	w.are("opened again", map[*live]place{l: working})
	w.nap(l)
	send(t, "GET", thread, "", "X-Plannotator-Load", "two")
	w.are("opened on the phone, while the window at the desk stays open", map[*live]place{l: working})
	w.nap(l)
	send(t, "GET", door.URL+"/api/inbox/m/ibx_9/threads/msg_1", "", "X-Plannotator-Load", "three")
	w.are("a thread of somebody else", map[*live]place{l: asleep})
}
