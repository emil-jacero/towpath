// Command manager looks after the sessions of Towpath in a cluster: it starts them, puts them to sleep, wakes them, and
// stands between their Inboxes and the one that the person reads. It runs in one pod with that Inbox and listens on
// loopback only.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"log"
	"net"
	"net/http"
	"os"
	"strconv"
	"time"
)

func main() {
	listen := flag.Int("port", 8080, "the port of the manager, on loopback")
	dir := flag.String("data", "/data/manager", "where the list of the threads is kept")
	hub := flag.String("inbox", os.Getenv("PLANNOTATOR_DATA_DIR"), "the folder of the Inbox that the person reads")
	idle := flag.Duration("idle", 5*time.Minute, "how long a session does nothing before it sleeps")
	login := flag.String("substrate", "/var/run/ate", "the files to log in to Substrate")
	atespace := flag.String("atespace", "towpath", "where Substrate keeps the sandboxes")
	template := flag.String("template", "", "the template of a sandbox")
	egress := flag.String("egress", "/etc/towpath/egress.json", "what a sandbox may reach")
	flag.Parse()
	if err := os.MkdirAll(*dir, 0o700); err != nil {
		log.Fatal(err)
	}
	boxes, err := newSubstrate(*login, *atespace, *template, *egress)
	if err != nil {
		log.Fatal(err)
	}
	m, err := NewManager(boxes, inbox(*hub), *dir, *idle, serveOn)
	if err != nil {
		log.Fatal(err)
	}
	go m.Watch(context.Background(), 2*time.Second)
	log.Print("ready")
	log.Fatal(http.ListenAndServe(net.JoinHostPort("127.0.0.1", strconv.Itoa(*listen)), m.routes()))
}

// serveOn returns once the port is open, so that nothing links to one that is not there yet.
func serveOn(port int, h http.Handler) error {
	l, err := net.Listen("tcp", net.JoinHostPort("127.0.0.1", strconv.Itoa(port)))
	if err != nil {
		return err
	}
	go func() { log.Print(http.Serve(l, h)) }()
	return nil
}

func (m *Manager) routes() http.Handler {
	mux := http.NewServeMux()
	say := func(w http.ResponseWriter, code int, body any) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(code)
		_ = json.NewEncoder(w).Encode(body)
	}
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { say(w, 200, map[string]bool{"ok": true}) })
	mux.HandleFunc("GET /threads", func(w http.ResponseWriter, _ *http.Request) {
		type row struct {
			Thread
			Awake bool  `json:"awake"`
			Doing Doing `json:"doing"`
		}
		rows := []row{}
		for _, l := range m.all() {
			l.mu.Lock()
			rows = append(rows, row{l.Thread, l.awake, l.doing})
			l.mu.Unlock()
		}
		say(w, 200, rows)
	})
	mux.HandleFunc("POST /threads", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Repo, Idea, Model string }
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20)).Decode(&in); err != nil {
			say(w, 400, map[string]string{"error": err.Error()})
			return
		}
		t, err := m.Start(r.Context(), in.Repo, in.Idea, in.Model)
		switch {
		case errors.Is(err, errFull):
			say(w, 503, map[string]string{"error": err.Error()})
		case err != nil:
			say(w, 502, map[string]string{"error": err.Error()})
		default:
			say(w, 201, t)
		}
	})
	return http.NewCrossOriginProtection().Handler(mux)
}
