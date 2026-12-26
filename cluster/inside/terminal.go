package main

import (
	"context"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os/exec"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
)

const gottyPort = 7001

// terminal passes the connection of a terminal on to GoTTY, which shows the running session. Only the connection: the page
// with its scripts comes from the pod of the manager, because whatever runs in here could change it.
type terminal struct {
	open atomic.Int32 // how many look at it now
	mu   sync.Mutex
	runs bool
	// start runs GoTTY until it ends. Tests put a stand-in here.
	start func() error
	port  int
}

func newTerminal() *terminal {
	// Without --reconnect: GoTTY 1.11 sends its greeting over the old connection then, and the terminal stays black. The page
	// of the manager connects again by itself.
	return &terminal{port: gottyPort, start: func() error {
		// tmux gives every window the size of the one that was used last.
		c := exec.Command("gotty", "--address", "127.0.0.1", "--port", "7001", "--permit-write", "--quiet",
			"--title-format", "Towpath", "tmux", "attach-session", "-t", "towpath")
		c.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
		return c.Run()
	}}
}

func (t *terminal) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	t.open.Add(1)
	defer t.open.Add(-1)
	if !t.ready(r.Context()) {
		refuse(w, 502, "the terminal does not start")
		return
	}
	host := at("127.0.0.1", t.port)
	(&httputil.ReverseProxy{Rewrite: func(p *httputil.ProxyRequest) {
		p.SetURL(&url.URL{Scheme: "http", Host: host})
		p.Out.URL.Path, p.Out.Host = "/ws", host
		p.Out.Header.Del("Origin") // the manager looked at it already, and here it names another place
	}}).ServeHTTP(w, r)
}

// ready starts GoTTY when it does not run, and waits until it answers.
func (t *terminal) ready(ctx context.Context) bool {
	t.mu.Lock()
	if !t.runs {
		t.runs = true
		go func() {
			_ = t.start()
			t.mu.Lock()
			t.runs = false
			t.mu.Unlock()
		}()
	}
	t.mu.Unlock()
	for end := time.Now().Add(5 * time.Second); time.Now().Before(end) && ctx.Err() == nil; time.Sleep(50 * time.Millisecond) {
		if res, err := http.Get("http://" + at("127.0.0.1", t.port) + "/"); err == nil {
			res.Body.Close()
			return true
		}
	}
	return false
}
