package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// Hub is the Inbox that the person reads. It knows the Inbox of each thread as a computer of its own.
type Hub interface {
	Link(ctx context.Context, code string, port int) error
	Unlink(ctx context.Context, port int) error
	// Held says what the person did in a thread that waits here until its session is back.
	Held(port int) (Held, error)
	// Run names the run of the Inbox. A new one knows no list of a thread.
	Run() string
	// Poke lets the Inbox look at once whether a thread is there, and not at its next knock.
	Poke(port int)
	// Port finds the thread that the Inbox knows under this id. Zero: none.
	Port(id string) int
}

// Held is what waits for a session that is away.
type Held struct {
	Light  bool      // something that Claude does not notice, such as a choice that was picked and not sent
	Answer time.Time // since when an answer waits. Zero: none does
}

// light says whether a write leaves Claude in peace.
func light(route string) bool {
	last := route[strings.LastIndex(route, "/")+1:]
	return last == "seen" || last == "picks" || last == "draft"
}

// inbox is the Plannotator Inbox in the same pod. Its folder is shared with the manager.
type inbox string

// Link lets the Inbox of the cluster see the one of a thread, and not the other way round: a session must not see or
// answer the threads of others.
func (inbox) Link(ctx context.Context, code string, port int) error {
	ctx, cancel := context.WithTimeout(ctx, time.Minute)
	defer cancel()
	out, err := exec.CommandContext(ctx, "plannotator", "inbox", "link", code, "--address", "localhost:"+strconv.Itoa(port), "--one-way").CombinedOutput()
	if err != nil {
		// The code is a secret for as long as it holds.
		return fmt.Errorf("%w: %s", err, strings.ReplaceAll(strings.TrimSpace(string(out)), code, "<code>"))
	}
	return nil
}

func (dir inbox) Unlink(ctx context.Context, port int) error {
	id, err := dir.link(port)
	if err != nil || id == "" {
		return err
	}
	ctx, cancel := context.WithTimeout(ctx, time.Minute)
	defer cancel()
	if out, err := exec.CommandContext(ctx, "plannotator", "inbox", "unlink", id).CombinedOutput(); err != nil {
		return fmt.Errorf("its Inbox is still linked: %w: %s", err, strings.TrimSpace(string(out)))
	}
	return nil
}

func (dir inbox) Run() string {
	var now struct {
		PID       int
		StartedAt string `json:"startedAt"`
	}
	data, err := os.ReadFile(filepath.Join(string(dir), "inbox", "inbox.json"))
	if err != nil || json.Unmarshal(data, &now) != nil || now.PID == 0 {
		return ""
	}
	return strconv.Itoa(now.PID) + " " + now.StartedAt
}

func (dir inbox) Poke(port int) {
	id, err := dir.link(port)
	if err != nil || id == "" {
		return
	}
	res, err := (&http.Client{Timeout: 5 * time.Second}).Get("http://localhost:" + os.Getenv("PLANNOTATOR_INBOX_PORT") + "/api/inbox/m/" + id + "/health")
	if err == nil {
		res.Body.Close()
	}
}

// link finds the id of the thread that is linked at a port, or nothing.
func (dir inbox) link(port int) (string, error) {
	all, err := dir.links()
	return all[port], err
}

func (dir inbox) Port(id string) int {
	all, _ := dir.links()
	for port, one := range all {
		if one == id {
			return port
		}
	}
	return 0
}

// links are the ids of all threads that are linked, by their ports.
func (dir inbox) links() (map[int]string, error) {
	data, err := os.ReadFile(filepath.Join(string(dir), "inbox", "machines.json"))
	if errors.Is(err, fs.ErrNotExist) {
		return nil, nil
	}
	var known struct {
		Links []struct {
			ID        string
			Transport struct{ URL string }
		}
	}
	if err == nil {
		err = json.Unmarshal(data, &known)
	}
	if err != nil {
		return nil, fmt.Errorf("the links of the Inbox cannot be read: %w", err)
	}
	all := map[int]string{}
	for _, l := range known.Links {
		if port, err := strconv.Atoi(l.Transport.URL[strings.LastIndex(l.Transport.URL, ":")+1:]); err == nil && all[port] == "" {
			all[port] = filepath.Base(l.ID)
		}
	}
	return all, nil
}

// Held reads what the Inbox keeps for a computer that is away: one line for each change of an entry, and the last line of
// an entry counts. Plannotator describes it in docs/agent-guides/inbox-machines.md.
func (dir inbox) Held(port int) (Held, error) {
	id, err := dir.link(port)
	if err != nil || id == "" {
		return Held{}, err
	}
	f, err := os.Open(filepath.Join(string(dir), "inbox", "outbox", id+".jsonl"))
	if errors.Is(err, fs.ErrNotExist) {
		return Held{}, nil
	}
	if err != nil {
		return Held{}, err
	}
	defer f.Close()
	type entry struct {
		Key, Route, State string
		Since             time.Time `json:"queued_at"`
	}
	last := map[string]entry{}
	for lines := bufio.NewReader(f); ; {
		line, err := lines.ReadBytes('\n')
		var e entry
		// The last line can be half written.
		if json.Unmarshal(line, &e) == nil && e.Key != "" {
			last[e.Key] = e
		}
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			return Held{}, err
		}
	}
	var out Held
	for _, e := range last {
		switch {
		case e.State != "queued" && e.State != "sending" || strings.HasSuffix(e.Route, "/seen"):
			// That a thread was seen can wait: who opens one wakes the session by reading it.
		case light(e.Route):
			out.Light = true
		case out.Answer.IsZero() || e.Since.Before(out.Answer):
			out.Answer = e.Since
		}
	}
	return out, nil
}
