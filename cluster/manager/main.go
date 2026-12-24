// Command manager looks after the sessions of Towpath in a cluster: it starts them, puts them to sleep, wakes them, and
// stands between their Inboxes and the one that the person reads. What there is to do stands in the cluster, as projects
// and threads. It runs in one pod with that Inbox and listens on loopback only.
package main

import (
	"bufio"
	"context"
	"errors"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"syscall"
	"time"
)

func main() {
	listen := flag.Int("port", 8080, "the port of the manager, on loopback")
	hub := flag.String("inbox", os.Getenv("PLANNOTATOR_DATA_DIR"), "the folder of the Inbox that the person reads")
	idle := flag.Duration("idle", 5*time.Minute, "how long a session does nothing before it sleeps")
	places := flag.Int("places", 3, "how many sessions work at once. One more can be read")
	memory := flag.Int("memory", 3072, "how many MiB a session may take. With less free on the server, none wakes to work")
	login := flag.String("substrate", "/var/run/ate", "the files to log in to Substrate")
	atespace := flag.String("atespace", "towpath", "where Substrate keeps the sandboxes")
	template := flag.String("template", "", "the template of a sandbox")
	egress := flag.String("egress", "/etc/towpath/egress.json", "what a sandbox may reach")
	flag.Parse()
	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGTERM, os.Interrupt)
	defer stop()
	boxes, err := newSubstrate(*login, *atespace, *template, *egress)
	if err != nil {
		log.Fatal(err)
	}
	store, err := newKubernetes(ctx)
	if err != nil {
		log.Fatal(err)
	}
	m := NewManager(boxes, inbox(*hub), store, Rules{
		Places: *places, Idle: *idle, Grace: 20 * time.Second, Hold: 3 * time.Second,
		Memory: func() bool { return hasRoom("/proc/meminfo", *memory) },
	}, serveOn)
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) { fmt.Fprintln(w, "ok") })
	if _, err := serveOn(*listen, mux); err != nil {
		log.Fatal(err)
	}
	log.Print("ready")
	m.Run(ctx, 2*time.Second)
}

// serveOn returns once the port is open, so that nothing links to one that is not there yet.
func serveOn(port int, h http.Handler) (func(), error) {
	l, err := net.Listen("tcp", net.JoinHostPort("127.0.0.1", strconv.Itoa(port)))
	if err != nil {
		return nil, err
	}
	s := &http.Server{Handler: h, ReadHeaderTimeout: 10 * time.Second}
	go func() {
		if err := s.Serve(l); !errors.Is(err, http.ErrServerClosed) {
			log.Print(err)
		}
	}()
	return func() { _ = s.Close() }, nil
}

// hasRoom reads what the server could still give away. A pod sees the numbers of its server there, and not its own. With
// several servers it would be only the one that this pod runs on.
func hasRoom(file string, mebibytes int) bool {
	free, err := available(file)
	if err != nil {
		log.Printf("free memory: %v", err)
		return false
	}
	return free >= mebibytes*1024
}

func available(file string) (kibibytes int, err error) {
	f, err := os.Open(file)
	if err != nil {
		return 0, err
	}
	defer f.Close()
	for lines := bufio.NewScanner(f); lines.Scan(); {
		if _, err := fmt.Sscanf(lines.Text(), "MemAvailable: %d kB", &kibibytes); err == nil {
			return kibibytes, nil
		}
	}
	return 0, fmt.Errorf("%s has no line MemAvailable", file)
}
