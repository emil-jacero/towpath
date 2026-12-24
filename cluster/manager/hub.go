package main

import (
	"bufio"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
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
	// Held says whether the person did something in a thread that waits here until its session is back.
	Held(port int) (bool, error)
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

// Held reads what the Inbox keeps for a computer that is away: one line for each change of an entry, and the last line of
// an entry counts. Plannotator describes it in docs/agent-guides/inbox-machines.md.
func (dir inbox) Held(port int) (bool, error) {
	data, err := os.ReadFile(filepath.Join(string(dir), "inbox", "machines.json"))
	if errors.Is(err, fs.ErrNotExist) {
		return false, nil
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
		return false, fmt.Errorf("the links of the Inbox cannot be read: %w", err)
	}
	for _, l := range known.Links {
		if strings.HasSuffix(l.Transport.URL, ":"+strconv.Itoa(port)) {
			return waits(filepath.Join(string(dir), "inbox", "outbox", filepath.Base(l.ID)+".jsonl"))
		}
	}
	return false, nil
}

func waits(file string) (bool, error) {
	f, err := os.Open(file)
	if errors.Is(err, fs.ErrNotExist) {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	defer f.Close()
	open := map[string]bool{}
	for lines := bufio.NewReader(f); ; {
		line, err := lines.ReadBytes('\n')
		var e struct{ Key, Route, State string }
		// The last line can be half written.
		if json.Unmarshal(line, &e) == nil && e.Key != "" {
			// That a thread was seen can wait: who opens one wakes the session by reading it.
			open[e.Key] = (e.State == "queued" || e.State == "sending") && !strings.HasSuffix(e.Route, "/seen")
		}
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			return false, err
		}
	}
	for _, yes := range open {
		if yes {
			return true, nil
		}
	}
	return false, nil
}
