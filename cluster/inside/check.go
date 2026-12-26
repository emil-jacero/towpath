package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
	"time"
)

// Checked is what GitHub says of one repo, asked from where a session would ask. So it shows what a session can do there.
type Checked struct {
	Name   string `json:"name"`
	Clone  bool   `json:"clone"`
	Push   bool   `json:"push"`
	Branch string `json:"branch,omitempty"` // the main one
	// Guarded says whether the main branch takes changes only through a pull request: yes, no or unknown.
	Guarded string `json:"guarded,omitempty"`
	Setup   string `json:"setup,omitempty"` // from its towpath.toml
	Error   string `json:"error,omitempty"`
}

var ownerRepo = regexp.MustCompile(`^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9._-]+$`)

func (s *server) check(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Repos []string `json:"repos"`
		Login bool     `json:"login"` // the gateway puts in the token of an account
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&in); err != nil {
		refuse(w, 400, err.Error())
		return
	}
	out := make([]Checked, 0, len(in.Repos))
	for _, name := range in.Repos {
		if !ownerRepo.MatchString(name) {
			refuse(w, 400, "not the name of a repo: "+name)
			return
		}
		out = append(out, s.checkOne(r.Context(), name, in.Login))
	}
	answer(w, 200, out)
}

func (s *server) checkOne(ctx context.Context, name string, login bool) Checked {
	if !login {
		return s.checkPublic(ctx, name)
	}
	out := Checked{Name: name}
	var repo struct {
		Main        string `json:"default_branch"`
		Permissions struct{ Push bool }
	}
	switch code, err := s.get(ctx, s.api+"/repos/"+name, true, &repo); {
	case code == 404:
		out.Error = "GitHub does not know it, or this account may not see it"
	case code == 401:
		out.Error = "GitHub refuses the token of this account"
	case err != nil:
		out.Error = err.Error()
	}
	if out.Error != "" {
		return out
	}
	out.Clone, out.Push, out.Branch = true, repo.Permissions.Push, repo.Main
	out.Guarded = s.guarded(ctx, name, repo.Main, true)
	var text []byte
	if _, err := s.get(ctx, s.api+"/repos/"+name+"/contents/towpath.toml?ref="+url.QueryEscape(repo.Main), true, &text); err == nil {
		out.Setup = s.setupIn(ctx, text)
	}
	return out
}

var mainBranch = regexp.MustCompile(`(?m)^ref: refs/heads/(\S+)\s+HEAD$`)

// checkPublic asks as a session without an account does. GitHub answers its API only 60 times an hour then, for all who
// share an address, so what git can say is asked with git.
func (s *server) checkPublic(ctx context.Context, name string) Checked {
	out := Checked{Name: name}
	said, err := s.run(ctx, s.home, "git", "ls-remote", "--symref", "https://github.com/"+name, "HEAD")
	if err != nil {
		out.Error = "GitHub does not know it, or it is private and the project names no account"
		return out
	}
	out.Clone, out.Guarded = true, "unknown"
	if m := mainBranch.FindStringSubmatch(said); m != nil {
		out.Branch = m[1]
		out.Guarded = s.guarded(ctx, name, out.Branch, false)
		var text []byte
		if _, err := s.get(ctx, s.raw+"/"+name+"/"+out.Branch+"/towpath.toml", false, &text); err == nil {
			out.Setup = s.setupIn(ctx, text)
		}
	}
	return out
}

func (s *server) guarded(ctx context.Context, name, main string, login bool) string {
	var rules []struct{ Type string }
	var branch struct{ Protected bool }
	at := s.api + "/repos/" + name
	_, one := s.get(ctx, at+"/rules/branches/"+url.PathEscape(main), login, &rules)
	_, two := s.get(ctx, at+"/branches/"+url.PathEscape(main), login, &branch)
	if branch.Protected || slices.ContainsFunc(rules, func(r struct{ Type string }) bool { return r.Type == "pull_request" }) {
		return "yes"
	}
	if one != nil || two != nil {
		return "unknown"
	}
	return "no"
}

// setupIn asks the program that knows towpath.toml which command stands in it.
func (s *server) setupIn(ctx context.Context, text []byte) string {
	dir, err := os.MkdirTemp("", "check-*")
	if err != nil {
		return ""
	}
	defer os.RemoveAll(dir)
	file := filepath.Join(dir, "towpath.toml")
	if os.WriteFile(file, text, 0o600) != nil {
		return ""
	}
	said, err := s.run(ctx, dir, "python3", filepath.Join(s.home, ".claude/skills/towpath-guards/repo.py"), "settings", "--file", file)
	if err != nil {
		return ""
	}
	for line := range strings.Lines(said) {
		if setup, is := strings.CutPrefix(line, "cluster.setup = "); is {
			return strings.TrimSpace(setup)
		}
	}
	return ""
}

func (s *server) get(ctx context.Context, from string, login bool, into any) (int, error) {
	ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, "GET", from, nil)
	if err != nil {
		return 0, err
	}
	if login {
		req.Header.Set("Authorization", "Bearer placeholder")
	}
	raw, wantsRaw := into.(*[]byte)
	if wantsRaw {
		req.Header.Set("Accept", "application/vnd.github.raw+json")
	}
	res, err := http.DefaultClient.Do(req)
	if err != nil {
		return 0, err
	}
	defer res.Body.Close()
	data, err := io.ReadAll(io.LimitReader(res.Body, 1<<20))
	if err != nil {
		return res.StatusCode, err
	}
	if res.StatusCode != 200 {
		var said struct{ Message string }
		_ = json.Unmarshal(data, &said)
		return res.StatusCode, fmt.Errorf("GitHub answers %d: %s", res.StatusCode, said.Message)
	}
	if wantsRaw {
		*raw = data
		return 200, nil
	}
	return 200, json.Unmarshal(data, into)
}
