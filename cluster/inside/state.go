package main

import (
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"time"
)

// State is what the session is doing.
type State struct {
	// State is one of: waiting (nothing was started), starting, works, asks-permission, idle, failed
	State string    `json:"state"`
	Since time.Time `json:"since"`
	// Busy says that something would break off if the sandbox fell asleep now. Waiting for a permission is not busy.
	Busy bool `json:"busy"`
	// Step and Error say where it failed, and with what words. Step "turn" is a turn that Claude could not finish,
	// for example because of its token or a limit; the next message to it goes on.
	Step  string `json:"step,omitempty"`
	Error string `json:"error,omitempty"`
}

// stateFile is a file and not a variable, because the hooks of Claude Code are processes of their own.
type stateFile string

func (f stateFile) read() State {
	data, err := os.ReadFile(string(f))
	if errors.Is(err, fs.ErrNotExist) {
		return State{State: "waiting"}
	}
	var s State
	if err != nil || json.Unmarshal(data, &s) != nil {
		return State{State: "failed", Error: "the state of the session cannot be read"}
	}
	return s
}

func (f stateFile) write(s State) error {
	s.Since = time.Now().UTC()
	data, err := json.Marshal(s)
	if err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(string(f)), 0o700); err != nil {
		return err
	}
	// Hooks can run at the same time, so each writes a file of its own and moves it into place.
	tmp, err := os.CreateTemp(filepath.Dir(string(f)), "state-*")
	if err != nil {
		return err
	}
	_, err = tmp.Write(data)
	if err := errors.Join(err, tmp.Close()); err != nil {
		return err
	}
	return os.Rename(tmp.Name(), string(f))
}

// event turns an event of Claude Code into a state.
func (f stateFile) event(in io.Reader) error {
	var e struct {
		Event        string `json:"hook_event_name"`
		Notification string `json:"notification_type"`
		Said         string `json:"last_assistant_message"`
	}
	if err := json.NewDecoder(in).Decode(&e); err != nil {
		return err
	}
	next := ""
	switch e.Event {
	case "StopFailure":
		return f.write(State{State: "failed", Step: "turn", Error: e.Said})
	case "SessionStart", "Stop":
		next = "idle"
	case "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure":
		next = "works"
	case "Notification":
		if e.Notification == "permission_prompt" {
			next = "asks-permission"
		}
	}
	// The same state again keeps its time, so that "since" says when it began.
	if next == "" || f.read().State == next {
		return nil
	}
	return f.write(State{State: next})
}

// commandRuns says whether a command of the session still runs, also one in the background. Claude Code starts each
// command through a shell that reads a file of this folder.
func commandRuns(proc string) bool {
	files, _ := filepath.Glob(filepath.Join(proc, "[0-9]*", "cmdline"))
	for _, name := range files {
		if data, err := os.ReadFile(name); err == nil && strings.Contains(string(data), "/shell-snapshots/") {
			return true
		}
	}
	return false
}
