package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Start is what the manager sends to begin a thread. No field takes a token.
type Start struct {
	Repo      string `json:"repo"`       // https address of the repo
	Idea      string `json:"idea"`       // the words of the person
	InboxPort int    `json:"inbox_port"` // the port that the Inbox of the cluster links to
	Model     string `json:"model,omitempty"`
}

type server struct {
	home  string
	state stateFile
	// run runs a program to its end and gives back what it printed. Tests put a stand-in here.
	run func(ctx context.Context, dir string, argv ...string) (string, error)

	mu    sync.Mutex
	inbox http.Handler
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, _ *http.Request) { answer(w, 200, map[string]bool{"ready": true}) })
	mux.HandleFunc("POST /start", s.start)
	mux.HandleFunc("GET /state", s.getState)
	mux.HandleFunc("POST /offer", s.offer)
	// Only the door for linked computers. The window of this Inbox would let the caller answer as the person.
	mux.HandleFunc("/api/inbox/device/", s.toInbox)
	return mux
}

func answer(w http.ResponseWriter, code int, body any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(body)
}

func refuse(w http.ResponseWriter, code int, why string) {
	answer(w, code, map[string]string{"error": why})
}

var repoForm = regexp.MustCompile(`^https://[A-Za-z0-9.-]+/[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$`)

func (in Start) check() error {
	switch {
	case !repoForm.MatchString(in.Repo):
		return errors.New("repo: not the https address of a repo")
	case strings.TrimSpace(in.Idea) == "":
		return errors.New("idea: empty")
	case in.InboxPort < 1024 || in.InboxPort > 65535:
		return errors.New("inbox_port: not a port")
	}
	return nil
}

func (s *server) start(w http.ResponseWriter, r *http.Request) {
	var in Start
	d := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20))
	d.DisallowUnknownFields()
	if err := d.Decode(&in); err != nil {
		refuse(w, 400, err.Error())
		return
	}
	if err := in.check(); err != nil {
		refuse(w, 400, err.Error())
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.state.read().State != "waiting" {
		refuse(w, 409, "a thread was started here before")
		return
	}
	if err := s.state.write(State{State: "starting"}); err != nil {
		refuse(w, 500, err.Error())
		return
	}
	s.inbox = inboxAt(in.InboxPort)
	go s.begin(in)
	answer(w, 202, map[string]string{"state": "starting"})
}

func (s *server) getState(w http.ResponseWriter, _ *http.Request) {
	now := s.state.read()
	runs := commandRuns("/proc")
	if now.State == "idle" && runs {
		now.State = "works"
	}
	now.Busy = runs || now.State == "works" || now.State == "starting"
	answer(w, 200, now)
}

// begin does the steps of a start, one after the other. The last one hands over to the hooks of Claude Code.
func (s *server) begin(in Start) {
	name := strings.TrimSuffix(filepath.Base(in.Repo), ".git")
	work := filepath.Join(s.home, "work", name)
	steps := []struct {
		name string
		do   func(ctx context.Context) error
	}{
		{"clone", func(ctx context.Context) error {
			_, err := s.run(ctx, s.home, "git", "clone", "--quiet", "--", in.Repo, work)
			return err
		}},
		{"claude", s.fetchClaude},
		{"inbox", func(ctx context.Context) error {
			_, err := s.run(ctx, s.home, "plannotator", "inbox", "--open", "--no-connect")
			return err
		}},
		{"session", func(ctx context.Context) error {
			if err := trust(filepath.Join(s.home, ".claude.json"), work); err != nil {
				return err
			}
			argv := []string{"tmux", "new-session", "-d", "-s", "towpath", "-x", "160", "-y", "48", "-c", work, "claude", "--permission-mode", "auto"}
			if in.Model != "" {
				argv = append(argv, "--model", in.Model)
			}
			_, err := s.run(ctx, work, append(argv, "--", "/towpath-idea "+in.Idea)...)
			return err
		}},
	}
	os.Setenv("PLANNOTATOR_INBOX_PORT", strconv.Itoa(in.InboxPort))
	for _, step := range steps {
		if step.name == "session" {
			// From here on the hooks write the state, and the first one may come before tmux is back.
			if err := s.state.write(State{State: "works"}); err != nil {
				log.Print(err)
			}
		}
		began := time.Now()
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Minute)
		err := step.do(ctx)
		cancel()
		if err != nil {
			log.Printf("step %s: %v", step.name, err)
			if err := s.state.write(State{State: "failed", Step: step.name, Error: err.Error()}); err != nil {
				log.Print(err)
			}
			return
		}
		log.Printf("step %s took %s", step.name, time.Since(began).Round(time.Millisecond))
	}
}

// fetchClaude gets Claude Code from its makers. It is not in the image, because Towpath may not pass it on.
func (s *server) fetchClaude(ctx context.Context) error {
	if _, err := exec.LookPath("claude"); err == nil {
		return nil
	}
	version := os.Getenv("CLAUDE_VERSION")
	if version == "" {
		return errors.New("CLAUDE_VERSION is not set")
	}
	_, err := s.run(ctx, s.home, "npm", "install", "--global", "--no-fund", "--no-audit", "--loglevel=error", "@anthropic-ai/claude-code@"+version)
	return err
}

// trust notes that the person trusts the folder, because nobody can answer Claude Code's question about it here.
func trust(file, folder string) error {
	all := map[string]any{}
	if data, err := os.ReadFile(file); err == nil {
		if err := json.Unmarshal(data, &all); err != nil {
			return fmt.Errorf("%s: %w", file, err)
		}
	}
	projects, _ := all["projects"].(map[string]any)
	if projects == nil {
		projects = map[string]any{}
	}
	projects[folder] = map[string]any{"hasTrustDialogAccepted": true, "hasCompletedProjectOnboarding": true}
	all["projects"], all["hasCompletedOnboarding"] = projects, true
	data, err := json.Marshal(all)
	if err != nil {
		return err
	}
	return os.WriteFile(file, data, 0o600)
}

var offerForm = regexp.MustCompile(`plannotator://\S+`)

// offer makes a code with which the Inbox of the cluster can link to this one. It holds for ten minutes.
func (s *server) offer(w http.ResponseWriter, r *http.Request) {
	out, err := s.run(r.Context(), s.home, "plannotator", "inbox", "link", "--offer")
	code := offerForm.FindString(out)
	if err != nil || code == "" {
		log.Printf("offer: %v", err)
		refuse(w, 502, "the Inbox of the sandbox gave no link code")
		return
	}
	answer(w, 200, map[string]string{"code": code})
}

func (s *server) toInbox(w http.ResponseWriter, r *http.Request) {
	s.mu.Lock()
	to := s.inbox
	s.mu.Unlock()
	if to == nil {
		refuse(w, 503, "no thread was started here")
		return
	}
	to.ServeHTTP(w, r)
}

// inboxAt passes a request on as if it came from this computer, which is what a link over loopback is. The Inbox takes no
// request that names a proxy on its way.
func inboxAt(port int) http.Handler {
	host := at("localhost", port)
	return &httputil.ReverseProxy{
		FlushInterval: -1, // its stream of events must not wait for more
		Rewrite: func(p *httputil.ProxyRequest) {
			p.SetURL(&url.URL{Scheme: "http", Host: at("127.0.0.1", port)})
			p.Out.Host = host
			for name := range p.Out.Header {
				if l := strings.ToLower(name); l == "via" || l == "forwarded" || l == "x-real-ip" || strings.HasPrefix(l, "x-forwarded-") || strings.HasPrefix(l, "ate-") || strings.HasPrefix(l, "x-envoy-") {
					p.Out.Header.Del(name)
				}
			}
		},
	}
}

func at(host string, port int) string { return host + ":" + strconv.Itoa(port) }

// command runs a program. Its error holds the last lines that the program printed.
func command(ctx context.Context, dir string, argv ...string) (string, error) {
	c := exec.CommandContext(ctx, argv[0], argv[1:]...)
	c.Dir = dir
	// A program that it leaves behind, such as the Inbox, keeps the pipes open. So its output goes to files.
	out, err := os.CreateTemp("", "inside-*")
	if err != nil {
		return "", err
	}
	defer os.Remove(out.Name())
	defer out.Close()
	c.Stdout, c.Stderr = out, out
	runErr := c.Run()
	data, err := os.ReadFile(out.Name())
	if err != nil {
		return "", err
	}
	if runErr == nil {
		return string(data), nil
	}
	lines := strings.Split(strings.TrimSpace(string(data)), "\n")
	return string(data), fmt.Errorf("%s: %w: %s", argv[0], runErr, strings.Join(lines[max(0, len(lines)-5):], "\n"))
}
