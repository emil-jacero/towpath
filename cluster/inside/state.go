package main

import (
	"encoding/json"
	"errors"
	"io"
	"io/fs"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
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

	// The rest is not kept, but looked up each time.
	Thread    string   `json:"thread,omitempty"`    // the name that the session gave its thread
	Phase     string   `json:"phase,omitempty"`     // Idea, Build, Verify, Ship or Lead
	Questions int      `json:"questions,omitempty"` // how many conversations wait for the person
	Talk      string   `json:"talk,omitempty"`      // the conversation to open: one that waits, else the newest
	Terminal  bool     `json:"terminal,omitempty"`  // somebody looks at the terminal
	Notes     []string `json:"notes,omitempty"`     // what went wrong at the start and did not stop it

	// Helpers says that the turn of Claude itself has ended, and that helpers of it go on in the background. Only for the hooks.
	Helpers bool `json:"helpers,omitempty"`
}

// firstWords is the step of a session that was started and has not taken in the words of the person yet. It works already.
const firstWords = "first words"

// stateFile is a file and not a variable, because the hooks of Claude Code are processes of their own.
type stateFile string

func (f stateFile) read() State {
	data, err := os.ReadFile(string(f))
	if errors.Is(err, fs.ErrNotExist) {
		return State{State: "waiting"}
	}
	var s State
	if err != nil || json.Unmarshal(data, &s) != nil {
		// The work is still here, and the next hook writes a new one.
		return State{State: "failed", Step: "turn", Error: "the state of the session cannot be read. Write to it, or look into its terminal"}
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
		Event        string                      `json:"hook_event_name"`
		Notification string                      `json:"notification_type"`
		Source       string                      `json:"source"`
		Said         string                      `json:"last_assistant_message"`
		Agent        string                      `json:"agent_id"` // the helper that it is about. Empty: Claude itself
		Tasks        []struct{ ID, Type string } `json:"background_tasks"`
	}
	if err := json.NewDecoder(in).Decode(&e); err != nil {
		return err
	}
	next, now := "", f.read()
	// When the last helper is done, Claude Code tells Claude, and a turn begins again. A command in the background is seen by
	// its process, see commandRuns.
	others := false
	for _, t := range e.Tasks {
		others = others || t.ID != e.Agent && (t.Type == "subagent" || t.Type == "teammate" || t.Type == "workflow")
	}
	helpers := false
	switch e.Event {
	case "StopFailure":
		return f.write(State{State: "failed", Step: "turn", Error: e.Said})
	case "Stop":
		next = "idle"
		if others {
			next, helpers = "works", true
		}
	case "SubagentStop":
		if now.Helpers && !others {
			next = "idle"
		}
	case "Interrupt", "SessionEnd": // a person pressed Esc. A helper that goes on is heard of at its next step
		next = "idle"
	case "SessionStart":
		// It also comes when Claude Code makes its memory shorter in the middle of its work, and before it has read the first
		// words of a thread.
		if e.Source != "compact" && now.Step != firstWords {
			next = "idle"
		}
	case "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure":
		next = "works"
		helpers = e.Agent != "" && (now.Helpers || now.State == "idle")
	case "Notification":
		if e.Notification == "permission_prompt" {
			next, helpers = "asks-permission", now.Helpers
		}
	}
	// The same state again keeps its time, so that "since" says when it began.
	if next == "" || now.State == next && now.Step == "" && now.Helpers == helpers {
		return nil
	}
	return f.write(State{State: next, Helpers: helpers})
}

var phase = regexp.MustCompile(`(?m)^\*\*Next:\*\*[^\n]*?\b(Idea|Build|Verify|Ship|Lead)\b`)

// threadOf reads the name and the phase of the thread from its journal. A session has one thread, and the newest counts.
func threadOf(home string) (name, now string) {
	files, _ := filepath.Glob(filepath.Join(home, ".towpath/threads/*/*/journal.md"))
	var newest time.Time
	for _, f := range files {
		info, err := os.Stat(f)
		if err != nil || !info.ModTime().After(newest) {
			continue
		}
		data, err := os.ReadFile(f)
		if err != nil {
			continue
		}
		newest, name, now = info.ModTime(), filepath.Base(filepath.Dir(f)), "Idea"
		if m := phase.FindSubmatch(data); m != nil {
			now = string(m[1])
		}
	}
	return name, now
}

// questions counts the conversations of this Inbox that wait for the person, and names the one to open.
func questions(port int) (n int, talk string) {
	if port == 0 {
		return 0, ""
	}
	res, err := (&http.Client{Timeout: 2 * time.Second}).Get("http://" + at("localhost", port) + "/api/inbox/threads")
	if err != nil {
		return 0, ""
	}
	defer res.Body.Close()
	var list struct {
		Sections []struct {
			ID      string
			Threads []struct {
				ID     string `json:"thread_id"`
				Unsent struct{ Picks int }
			}
		}
	}
	if json.NewDecoder(res.Body).Decode(&list) != nil {
		return 0, ""
	}
	for _, s := range list.Sections {
		open := s.ID == "stopped" || s.ID == "holding" || s.ID == "waiting"
		for _, t := range s.Threads {
			// The Inbox takes a question for answered once a choice is picked. The session hears of it when it is sent.
			waits := open || t.Unsent.Picks > 0
			if waits && n == 0 || talk == "" {
				talk = t.ID
			}
			if waits {
				n++
			}
		}
	}
	return n, talk
}

// commandRuns says whether a command of the session still runs, also one in the background. Claude Code starts each
// command through a shell that reads a file of this folder. With too many processes to look at in time it says yes, because
// a session that falls asleep too late loses nothing.
func commandRuns(proc string, long time.Duration) bool {
	files, _ := filepath.Glob(filepath.Join(proc, "[0-9]*", "cmdline"))
	end := time.Now().Add(long)
	for _, name := range files {
		if time.Now().After(end) {
			return true
		}
		if data, err := os.ReadFile(name); err == nil && strings.Contains(string(data), "/shell-snapshots/") {
			return true
		}
	}
	return false
}
