package main

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

const good = `{"repo":"https://github.com/o/r","idea":"a door","inbox_port":4101}`

func box(t *testing.T, fail string) (*server, *httptest.Server, func() []string) {
	home := t.TempDir()
	t.Setenv("CLAUDE_VERSION", "1.2.3")
	t.Setenv("PATH", "")
	t.Setenv("PLANNOTATOR_INBOX_PORT", "")
	var mu sync.Mutex
	var ran []string
	s := &server{home: home, state: stateFile(filepath.Join(home, ".inside", "state.json")),
		run: func(_ context.Context, _ string, argv ...string) (string, error) {
			mu.Lock()
			defer mu.Unlock()
			ran = append(ran, strings.Join(argv, " "))
			if fail != "" && strings.Contains(ran[len(ran)-1], fail) {
				return "", errors.New("no luck")
			}
			return "run this: plannotator://link?v=1&code=123456 now", nil
		}}
	web := httptest.NewServer(s.routes())
	t.Cleanup(web.Close)
	return s, web, func() []string { mu.Lock(); defer mu.Unlock(); return append([]string(nil), ran...) }
}

func call(t *testing.T, method, url, body string) (int, string) {
	t.Helper()
	req, _ := http.NewRequest(method, url, strings.NewReader(body))
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer res.Body.Close()
	data, _ := io.ReadAll(res.Body)
	return res.StatusCode, string(data)
}

func until(t *testing.T, s *server, want string) State {
	t.Helper()
	for end := time.Now().Add(5 * time.Second); time.Now().Before(end); time.Sleep(5 * time.Millisecond) {
		if now := s.state.read(); now.State == want {
			return now
		}
	}
	t.Fatalf("state is %+v, wanted %s", s.state.read(), want)
	return State{}
}

func TestStartRefuses(t *testing.T) {
	for body, why := range map[string]string{
		`{`: "unexpected EOF",
		`{"repo":"https://github.com/o/r","idea":"x","inbox_port":4101,"token":"t"}`: "token",
		`{"repo":"git@github.com:o/r","idea":"x","inbox_port":4101}`:                 "repo",
		`{"repo":"https://user:pw@github.com/o/r","idea":"x","inbox_port":4101}`:     "repo",
		`{"repo":"https://github.com/o/r","idea":"  ","inbox_port":4101}`:            "idea",
		`{"repo":"https://github.com/o/r","idea":"x"}`:                               "inbox_port",
	} {
		s, web, ran := box(t, "")
		if code, said := call(t, "POST", web.URL+"/start", body); code != 400 || !strings.Contains(said, why) {
			t.Errorf("%s: %d %s", body, code, said)
		}
		if s.state.read().State != "waiting" || len(ran()) != 0 {
			t.Errorf("%s: something was started", body)
		}
	}
}

func TestStartRunsOnce(t *testing.T) {
	s, web, ran := box(t, "")
	if code, said := call(t, "POST", web.URL+"/start", good); code != 202 {
		t.Fatal(code, said)
	}
	until(t, s, "works")
	if code, _ := call(t, "POST", web.URL+"/start", good); code != 409 {
		t.Error("a second start gave", code)
	}
	for end := time.Now().Add(5 * time.Second); len(ran()) < 4 && time.Now().Before(end); time.Sleep(5 * time.Millisecond) {
	}
	got := ran()
	if len(got) != 4 || !strings.HasPrefix(got[0], "git clone") || !strings.Contains(got[1], "claude-code@1.2.3") ||
		!strings.Contains(got[2], "inbox --open") || !strings.HasSuffix(got[3], "-- /towpath-idea a door") {
		t.Errorf("ran %q", got)
	}
	data, _ := os.ReadFile(filepath.Join(s.home, ".claude.json"))
	if !strings.Contains(string(data), filepath.Join(s.home, "work", "r")) {
		t.Error("the folder is not trusted:", string(data))
	}
}

func TestFailedStartSaysWhere(t *testing.T) {
	s, web, ran := box(t, "npm")
	call(t, "POST", web.URL+"/start", good)
	if now := until(t, s, "failed"); now.Step != "claude" || now.Error != "no luck" {
		t.Errorf("%+v", now)
	}
	if len(ran()) != 2 {
		t.Error("went on after a failure:", ran())
	}
}

func TestHooks(t *testing.T) {
	f := stateFile(filepath.Join(t.TempDir(), "x", "state.json"))
	for _, step := range [][2]string{
		{`{"hook_event_name":"SessionStart"}`, "idle"},
		{`{"hook_event_name":"UserPromptSubmit"}`, "works"},
		{`{"hook_event_name":"Notification","notification_type":"idle_prompt"}`, "works"},
		{`{"hook_event_name":"Notification","notification_type":"permission_prompt"}`, "asks-permission"},
		{`{"hook_event_name":"PostToolUse"}`, "works"},
		{`{"hook_event_name":"Stop"}`, "idle"},
		{`{"hook_event_name":"Something new"}`, "idle"},
		{`{"hook_event_name":"StopFailure","last_assistant_message":"401 Invalid bearer token"}`, "failed"},
		{`{"hook_event_name":"UserPromptSubmit"}`, "works"},
	} {
		if err := f.event(strings.NewReader(step[0])); err != nil {
			t.Fatal(err)
		}
		if got := f.read().State; got != step[1] {
			t.Errorf("after %s: %s, wanted %s", step[0], got, step[1])
		}
	}
	since := f.read().Since
	_ = f.event(strings.NewReader(`{"hook_event_name":"UserPromptSubmit"}`))
	if !f.read().Since.Equal(since) {
		t.Error("the same state again got a new time")
	}
}

func TestCommandRuns(t *testing.T) {
	proc := t.TempDir()
	put := func(pid, line string) {
		_ = os.MkdirAll(filepath.Join(proc, pid), 0o700)
		_ = os.WriteFile(filepath.Join(proc, pid, "cmdline"), []byte(line), 0o600)
	}
	put("7", "node\x00/x/claude")
	if commandRuns(proc) {
		t.Error("Claude Code itself counts as a command")
	}
	put("8", "/bin/bash\x00-c\x00source /h/.claude/shell-snapshots/s.sh && eval 'npm test'")
	if !commandRuns(proc) {
		t.Error("a running command was not seen")
	}
}

func TestOnlyTheDoorOfTheInbox(t *testing.T) {
	var got *http.Request
	far := httptest.NewServer(http.HandlerFunc(func(_ http.ResponseWriter, r *http.Request) { got = r.Clone(context.Background()) }))
	defer far.Close()
	port, _ := strconv.Atoi(far.URL[strings.LastIndex(far.URL, ":")+1:])
	s, web, _ := box(t, "")
	if code, _ := call(t, "GET", web.URL+"/api/inbox/device/health", ""); code != 503 {
		t.Error("before a start:", code)
	}
	s.inbox = inboxAt(port)
	req, _ := http.NewRequest("GET", web.URL+"/api/inbox/device/health", nil)
	req.Header.Set("X-Forwarded-For", "10.0.0.1")
	req.Header.Set("ate-target-actor", "a/b")
	req.Header.Set("Authorization", "Bearer link")
	if _, err := http.DefaultClient.Do(req); err != nil {
		t.Fatal(err)
	}
	if got == nil || got.Host != "localhost:"+strconv.Itoa(port) || got.Header.Get("X-Forwarded-For") != "" || got.Header.Get("Ate-Target-Actor") != "" || got.Header.Get("Authorization") != "Bearer link" {
		t.Errorf("the Inbox got %+v", got)
	}
	for _, path := range []string{"/api/inbox/threads", "/", "/api/inbox/device/../threads", "/api/inbox/device/%2e%2e/threads"} {
		got = nil
		if code, _ := call(t, "GET", web.URL+path, ""); code == 200 && got != nil && !strings.HasPrefix(got.URL.Path, "/api/inbox/device/") {
			t.Errorf("%s reached the Inbox as %s", path, got.URL.Path)
		}
	}
}
