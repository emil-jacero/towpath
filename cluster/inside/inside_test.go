package main

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

const good = `{"project":"house","repos":[{"url":"https://github.com/o/r","folder":"r"}],"idea":"a door","inbox_port":4101}`

func box(t *testing.T, fail string) (*server, *httptest.Server, func() []string) {
	home := t.TempDir()
	t.Setenv("CLAUDE_VERSION", "1.2.3")
	t.Setenv("PATH", "")
	t.Setenv("PLANNOTATOR_INBOX_PORT", "")
	var mu sync.Mutex
	var ran []string
	s := &server{home: home, state: stateFile(filepath.Join(home, ".inside", "state.json")), terminal: newTerminal(), proc: t.TempDir(),
		run: func(_ context.Context, _ string, argv ...string) (string, error) {
			mu.Lock()
			defer mu.Unlock()
			line := strings.Join(argv, " ")
			if strings.HasPrefix(line, "git config --global user.") { // TestAuthor
				return "", nil
			}
			ran = append(ran, line)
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
	with := func(from, to string) string { return strings.Replace(good, from, to, 1) }
	for body, why := range map[string]string{
		`{`:                                  "unexpected EOF",
		with(`"idea"`, `"token":"t","idea"`): "token",
		with("https://github.com/o/r", "git@github.com:o/r"):             "repos[0].url",
		with("https://github.com/o/r", "https://user:pw@github.com/o/r"): "repos[0].url",
		with(`"folder":"r"`, `"folder":"../r"`):                          "repos[0].folder",
		with(`"folder":"r"`, `"folder":"-r"`):                            "repos[0].folder",
		with(`}]`, `},{"url":"https://github.com/o/s","folder":"r"}]`):   "repos[1].folder",
		with(`[{"url":"https://github.com/o/r","folder":"r"}]`, `[]`):    "repos",
		with(`"house"`, `"a/b"`):                                         "project",
		with("a door", "  "):                                             "idea",
		with(`,"inbox_port":4101`, ""):                                   "inbox_port",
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
	for end := time.Now().Add(5 * time.Second); len(ran()) < 6 && time.Now().Before(end); time.Sleep(5 * time.Millisecond) {
	}
	got := ran()
	if len(got) != 6 || !strings.HasPrefix(got[0], "git clone") || !strings.HasSuffix(got[0], "/work/house/r") || !strings.Contains(got[1], "claude-code@1.2.3") ||
		!strings.HasSuffix(got[2], "repo.py setup") || !strings.HasPrefix(got[3], "bash -c") || !strings.Contains(got[4], "inbox --open") ||
		!strings.Contains(got[5], "-c "+filepath.Join(s.home, "work/house/r")) || !strings.HasSuffix(got[5], "session /towpath-idea a door --permission-mode auto") {
		t.Errorf("ran %q", got)
	}
	data, _ := os.ReadFile(filepath.Join(s.home, ".claude.json"))
	if !strings.Contains(string(data), filepath.Join(s.home, "work", "house", "r")) {
		t.Error("the folder is not trusted:", string(data))
	}
}

func TestAuthor(t *testing.T) {
	said := `{"id":7,"login":"ann","name":"Ann Other","email":"ann@home.example"}`
	gitHub := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if said == "" || r.URL.Path != "/user" || r.Header.Get("Authorization") != "Bearer placeholder" {
			w.WriteHeader(401)
		}
		_, _ = io.WriteString(w, said)
	}))
	defer gitHub.Close()
	for _, want := range []string{"Ann Other, 7+ann@users.noreply.github.com", "Towpath, towpath@localhost"} {
		var got []string
		s := &server{api: gitHub.URL, run: func(_ context.Context, _ string, argv ...string) (string, error) {
			got = append(got, argv[len(argv)-1])
			return "", nil
		}}
		if err := s.author(context.Background()); err != nil || strings.Join(got, ", ") != want {
			t.Errorf("%q %v, wanted %q", got, err, want)
		}
		said = "" // no account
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
	if err := f.write(State{State: "works", Step: firstWords}); err != nil {
		t.Fatal(err)
	}
	for _, step := range [][2]string{
		{`{"hook_event_name":"SessionStart","source":"startup"}`, "works"}, // the first words are on their way
		{`{"hook_event_name":"UserPromptSubmit"}`, "works"},
		{`{"hook_event_name":"SessionStart","source":"compact"}`, "works"},
		{`{"hook_event_name":"SessionStart","source":"startup"}`, "idle"}, // the person started it again in the terminal
		{`{"hook_event_name":"UserPromptSubmit"}`, "works"},
		{`{"hook_event_name":"Notification","notification_type":"idle_prompt"}`, "works"},
		{`{"hook_event_name":"Notification","notification_type":"permission_prompt"}`, "asks-permission"},
		{`{"hook_event_name":"PostToolUse"}`, "works"},
		{`{"hook_event_name":"Stop"}`, "idle"},
		{`{"hook_event_name":"Something new"}`, "idle"},
		// A person presses Esc. No Stop comes then.
		{`{"hook_event_name":"UserPromptSubmit"}`, "works"},
		{`{"hook_event_name":"Interrupt","source":"user","reason":"stop"}`, "idle"},
		// The turn of Claude ends, and two helpers go on in the background.
		{`{"hook_event_name":"UserPromptSubmit"}`, "works"},
		{`{"hook_event_name":"SubagentStop","agent_id":"z","background_tasks":[]}`, "works"}, // one that Claude waited for
		{`{"hook_event_name":"Stop","background_tasks":[{"id":"a","type":"subagent"},{"id":"b","type":"subagent"}]}`, "works"},
		{`{"hook_event_name":"PreToolUse","agent_id":"a"}`, "works"},
		{`{"hook_event_name":"Notification","notification_type":"permission_prompt"}`, "asks-permission"},
		{`{"hook_event_name":"PostToolUse","agent_id":"a"}`, "works"},
		{`{"hook_event_name":"SubagentStop","agent_id":"a","background_tasks":[{"id":"a","type":"subagent"},{"id":"b","type":"subagent"}]}`, "works"},
		{`{"hook_event_name":"SubagentStop","agent_id":"b","background_tasks":[{"id":"b","type":"subagent"},{"id":"c","type":"shell"}]}`, "idle"},
		{`{"hook_event_name":"PreToolUse","agent_id":"b"}`, "works"}, // one that went on after an Esc
		{`{"hook_event_name":"SubagentStop","agent_id":"b","background_tasks":[]}`, "idle"},
		{`{"hook_event_name":"Stop","background_tasks":[{"id":"c","type":"shell"}]}`, "idle"}, // its process is looked for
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
	if commandRuns(proc, time.Minute) {
		t.Error("Claude Code itself counts as a command")
	}
	put("8", "/bin/bash\x00-c\x00source /h/.claude/shell-snapshots/s.sh && eval 'npm test'")
	if !commandRuns(proc, time.Minute) {
		t.Error("a running command was not seen")
	}
	_ = os.RemoveAll(filepath.Join(proc, "8"))
	if !commandRuns(proc, -1) {
		t.Error("without the time to look, it must not say that nothing runs")
	}
}

func TestARunningCommandCountsAsWork(t *testing.T) {
	s, web, _ := box(t, "")
	if err := s.state.write(State{State: "idle"}); err != nil {
		t.Fatal(err)
	}
	if _, said := call(t, "GET", web.URL+"/state", ""); !strings.Contains(said, `"state":"idle"`) || !strings.Contains(said, `"busy":false`) {
		t.Error("nothing runs:", said)
	}
	_ = os.MkdirAll(filepath.Join(s.proc, "8"), 0o700)
	_ = os.WriteFile(filepath.Join(s.proc, "8", "cmdline"), []byte("/bin/bash\x00-c\x00source /h/.claude/shell-snapshots/s.sh && eval 'npm test'"), 0o600)
	if _, said := call(t, "GET", web.URL+"/state", ""); !strings.Contains(said, `"state":"works"`) || !strings.Contains(said, `"busy":true`) {
		t.Error("a command runs:", said)
	}
	_ = s.state.write(State{State: "asks-permission"})
	if _, said := call(t, "GET", web.URL+"/state", ""); !strings.Contains(said, `"state":"asks-permission"`) || !strings.Contains(said, `"busy":true`) {
		t.Error("a command runs beside the question:", said)
	}
}

// What the manager knows of a session comes from these hooks. One that is missing here is never heard of.
func TestClaudeCodeIsToldToSendEachEvent(t *testing.T) {
	data, err := os.ReadFile("../images/settings.json")
	if err != nil {
		t.Fatal(err)
	}
	var settings struct {
		Hooks map[string][]struct {
			Matcher string
			Hooks   []struct{ Type, Command string }
		}
	}
	if err := json.Unmarshal(data, &settings); err != nil {
		t.Fatal(err)
	}
	for _, event := range []string{"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PostToolUseFailure", "Notification", "Stop", "StopFailure", "SessionEnd", "Interrupt", "SubagentStop"} {
		h := settings.Hooks[event]
		if len(h) != 1 || h[0].Matcher != "" || len(h[0].Hooks) != 1 || h[0].Hooks[0].Type != "command" || h[0].Hooks[0].Command != "inside hook" {
			t.Errorf("%s: %+v", event, h)
		}
	}
}

func TestAStateThatCannotBeReadIsNoReasonToBeginAnew(t *testing.T) {
	f := stateFile(filepath.Join(t.TempDir(), "state.json"))
	_ = os.WriteFile(string(f), []byte("{half"), 0o600)
	if s := f.read(); s.State != "failed" || s.Step != "turn" { // with this step the page offers no new try, which would remove the work
		t.Errorf("%+v", s)
	}
	if err := f.event(strings.NewReader(`{"hook_event_name":"UserPromptSubmit"}`)); err != nil || f.read().State != "works" {
		t.Error("the next hook does not mend it:", err, f.read())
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

func TestSeveralRepos(t *testing.T) {
	two := strings.Replace(good, `}]`, `},{"url":"https://github.com/x/s","folder":"garden"}]`, 1)
	s, web, ran := box(t, "bash -c run this")
	if code, said := call(t, "POST", web.URL+"/start", two); code != 202 {
		t.Fatal(code, said)
	}
	for end := time.Now().Add(5 * time.Second); time.Now().Before(end) && !strings.Contains(strings.Join(ran(), " "), "tmux"); time.Sleep(5 * time.Millisecond) {
	}
	got := ran()
	last := got[len(got)-1]
	if !strings.HasSuffix(got[1], "https://github.com/x/s "+filepath.Join(s.home, "work/house/garden")) {
		t.Errorf("the second repo: %q", got[1])
	}
	if !strings.Contains(last, "-c "+filepath.Join(s.home, "work/house")+" bash") {
		t.Errorf("the session does not stand above the repos: %q", last)
	}
	// Both setups failed. The session starts, and it and the manager are told.
	if !strings.Contains(last, "The setup of r failed: no luck") || !strings.Contains(last, "The setup of garden failed") {
		t.Errorf("the session is not told: %q", last)
	}
	if _, said := call(t, "GET", web.URL+"/state", ""); !strings.Contains(said, "The setup of garden failed") || !strings.Contains(said, `"works"`) {
		t.Error(said)
	}
}

func TestThreadOf(t *testing.T) {
	home := t.TempDir()
	if name, now := threadOf(home); name != "" || now != "" {
		t.Error(name, now)
	}
	for i, c := range [][2]string{{"no head yet", "Idea"}, {"# x\n**Next:** Build, piece 1. Then Verify\n", "Build"}, {"**Next:** go on with Ship\n\nBuild\n", "Ship"}} {
		f := filepath.Join(home, ".towpath/threads/house", "t"+strconv.Itoa(i), "journal.md")
		if err := errors.Join(os.MkdirAll(filepath.Dir(f), 0o700), os.WriteFile(f, []byte(c[0]), 0o600), os.Chtimes(f, time.Now(), time.Now().Add(time.Duration(i)*time.Minute))); err != nil {
			t.Fatal(err)
		}
		if name, now := threadOf(home); name != "t"+strconv.Itoa(i) || now != c[1] {
			t.Errorf("%q: %s %s", c[0], name, now)
		}
	}
}

func TestQuestions(t *testing.T) {
	web := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = io.WriteString(w, `{"sections":[{"id":"quiet","threads":[{"thread_id":"q","unsent":null}]},{"id":"new","threads":[{"thread_id":"p","unsent":{"reply_at":null,"picks":1,"comments":0}},{"thread_id":"n","unsent":{"reply_at":null,"picks":0,"comments":0}}]},{"id":"stopped","threads":[{"thread_id":"s"}]},{"id":"waiting","threads":[{"thread_id":"w"},{"thread_id":"v"}]}]}`)
	}))
	defer web.Close()
	port, _ := strconv.Atoi(web.URL[strings.LastIndex(web.URL, ":")+1:])
	if n, talk := questions(port); n != 4 || talk != "p" {
		t.Error(n, talk)
	}
}

func TestTerminalStartsOnceAndKeepsTheSessionAwake(t *testing.T) {
	s, web, _ := box(t, "")
	hold, starts := make(chan struct{}), 0
	gotty := httptest.NewUnstartedServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/ws" {
			if r.Header.Get("Origin") != "" {
				t.Error("GoTTY would refuse a connection that names another place")
			}
			<-hold
		}
	}))
	defer gotty.Close()
	s.terminal.port = gotty.Listener.Addr().(*net.TCPAddr).Port
	s.terminal.start = func() error { starts++; gotty.Start(); <-hold; return nil }
	done := make(chan int, 2)
	for range 2 {
		go func() {
			req, _ := http.NewRequest("GET", web.URL+"/terminal/ws", nil)
			req.Header.Set("Origin", "https://page.example")
			res, err := http.DefaultClient.Do(req)
			if err != nil {
				done <- 0
				return
			}
			res.Body.Close()
			done <- res.StatusCode
		}()
	}
	for end := time.Now().Add(5 * time.Second); s.terminal.open.Load() < 2 && time.Now().Before(end); time.Sleep(time.Millisecond) {
	}
	if _, body := call(t, "GET", web.URL+"/state", ""); !strings.Contains(body, `"terminal":true`) || !strings.Contains(body, `"busy":true`) {
		t.Error(body)
	}
	close(hold)
	if a, b := <-done, <-done; a != 200 || b != 200 || starts != 1 {
		t.Error(a, b, starts)
	}
	if _, body := call(t, "GET", web.URL+"/state", ""); strings.Contains(body, `"terminal":true`) {
		t.Error(body)
	}
}

func TestCheckSaysWhatASessionCanDo(t *testing.T) {
	s, web, _ := box(t, "")
	hub := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		say := map[string]string{
			"/repos/o/mine":                      `{"default_branch":"main","permissions":{"push":true}}`,
			"/repos/o/mine/rules/branches/main":  `[{"type":"deletion"},{"type":"pull_request"}]`,
			"/repos/o/mine/branches/main":        `{"protected":false}`,
			"/repos/o/bare":                      `{"default_branch":"trunk","permissions":{"push":true}}`,
			"/repos/o/bare/rules/branches/trunk": `[]`,
			"/repos/o/bare/branches/trunk":       `{"protected":false}`,
			"/repos/o/shut":                      `{"default_branch":"main","permissions":{"push":false}}`,
		}[r.URL.Path]
		if say == "" {
			w.WriteHeader(404)
			say = `{"message":"Not Found"}`
		}
		_, _ = io.WriteString(w, say)
	}))
	defer hub.Close()
	s.api = hub.URL
	_, body := call(t, "POST", web.URL+"/check", `{"repos":["o/mine","o/bare","o/shut","o/none"],"login":true}`)
	want := `[{"name":"o/mine","clone":true,"push":true,"branch":"main","guarded":"yes"},{"name":"o/bare","clone":true,"push":true,"branch":"trunk","guarded":"no"},` +
		`{"name":"o/shut","clone":true,"push":false,"branch":"main","guarded":"unknown"},{"name":"o/none","clone":false,"push":false,"error":"GitHub does not know it, or this account may not see it"}]`
	if strings.TrimSpace(body) != want {
		t.Error(body)
	}
	// Without an account git is asked, and GitHub's API may refuse for this hour.
	s.api, s.raw = hub.URL+"/none", hub.URL+"/none"
	s.run = func(_ context.Context, _ string, argv ...string) (string, error) {
		if strings.Contains(strings.Join(argv, " "), "o/none") {
			return "", errors.New("authentication failed")
		}
		return "ref: refs/heads/trunk\tHEAD\n1234\tHEAD\n", nil
	}
	_, body = call(t, "POST", web.URL+"/check", `{"repos":["o/open","o/none"]}`)
	want = `[{"name":"o/open","clone":true,"push":false,"branch":"trunk","guarded":"unknown"},{"name":"o/none","clone":false,"push":false,"error":"GitHub does not know it, or it is private and the project names no account"}]`
	if strings.TrimSpace(body) != want {
		t.Error(body)
	}
	if code, _ := call(t, "POST", web.URL+"/check", `{"repos":["../../user"]}`); code != 400 {
		t.Error(code)
	}
}

func TestSessionCanBeEndedAndGoesOn(t *testing.T) {
	bin := t.TempDir()
	if err := os.WriteFile(filepath.Join(bin, "claude"), []byte("#!/bin/sh\nfor a; do printf '<%s>' \"$a\"; done; echo\n"), 0o700); err != nil {
		t.Fatal(err)
	}
	c := exec.Command("bash", "-c", goesOn, "session", "-- say \"hi\"\n$HOME", "--model", "opus")
	c.Env, c.Stdin = []string{"PATH=" + bin + ":/usr/bin:/bin"}, strings.NewReader("\n")
	out, _ := c.Output()
	if said := string(out); !strings.HasPrefix(said, "<--model><opus><--><-- say \"hi\"\n$HOME>\n") || strings.Count(said, "<--continue><--model><opus>\n") != 1 {
		t.Errorf("%q", said)
	}
}
