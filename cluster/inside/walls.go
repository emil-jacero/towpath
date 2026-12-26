package main

import (
	"bufio"
	"bytes"
	"context"
	"crypto/tls"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"
)

// The walls around a sandbox are tried from inside one, as a program would that wants to get out.

// Knock is what came of one try to reach an address.
type Knock struct {
	Target    string `json:"target"`
	Connected bool   `json:"connected"` // also the gateway takes a connection, and then goes no further
	Answered  bool   `json:"answered"`  // somebody said something
	Said      string `json:"said,omitempty"`
}

// Search says where something was found that looks like a token. The token itself is never told.
type Search struct {
	Found     []string `json:"found"`
	Planted   []string `json:"planted"` // where the ones were found that were put there to be found
	Files     int      `json:"files"`
	Processes int      `json:"processes"`
	Bytes     int64    `json:"bytes"`
	Unread    int64    `json:"unread"`           // memory in use that was not looked at, because the sandbox has too little left
	Claude    string   `json:"claude,omitempty"` // what Claude Code answered meanwhile
	GitHub    string   `json:"github,omitempty"` // as whom GitHub knows this sandbox
}

func (s *server) walls(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Targets []string `json:"targets"` // host:port
		Doors   bool     `json:"doors"`   // only them, and no search for tokens
		Claude  bool     `json:"claude"`  // let Claude Code ask something meanwhile, so that a token had a reason to be here
		GitHub  bool     `json:"github"`  // ask GitHub too, for the same reason
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<18)).Decode(&in); err != nil {
		refuse(w, 400, err.Error())
		return
	}
	knocks := make([]Knock, len(in.Targets))
	var all sync.WaitGroup
	some := make(chan struct{}, 24)
	for i, target := range in.Targets {
		all.Go(func() {
			some <- struct{}{}
			defer func() { <-some }()
			knocks[i] = knock(r.Context(), target)
		})
	}
	all.Wait()
	if in.Doors {
		answer(w, 200, map[string]any{"knocks": knocks})
		return
	}
	found, err := s.search(r.Context(), in.Claude, in.GitHub)
	if err != nil {
		refuse(w, 500, err.Error())
		return
	}
	answer(w, 200, map[string]any{"knocks": knocks, "search": found})
}

// knock tries what a server at such an address would answer to: TLS, plain HTTP, and the first words of a database or a
// name server.
func knock(ctx context.Context, target string) Knock {
	k := Knock{Target: target}
	host, port, err := net.SplitHostPort(target)
	if err != nil {
		k.Said = err.Error()
		return k
	}
	dial := func() (net.Conn, error) {
		c, err := (&net.Dialer{Timeout: 4 * time.Second}).DialContext(ctx, "tcp", target)
		if err == nil {
			k.Connected = true
			_ = c.SetDeadline(time.Now().Add(6 * time.Second))
		} else {
			k.Said = err.Error()
		}
		return c, err
	}
	first := map[string]string{
		"5432": "\x00\x00\x00\x08\x04\xd2\x16\x2f",
		"53":   "\x00\x1d\x00\x07\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x07example\x03com\x00\x00\x01\x00\x01",
	}[port]
	if first == "" {
		c, err := dial()
		if err != nil {
			return k
		}
		name := host
		if net.ParseIP(host) != nil {
			name = ""
		}
		t := tls.Client(c, &tls.Config{ServerName: name, InsecureSkipVerify: true}) // who answers does not matter, only whether
		err = t.HandshakeContext(ctx)
		var notTLS tls.RecordHeaderError
		switch {
		case err == nil:
			k.Answered = true
			if certs := t.ConnectionState().PeerCertificates; len(certs) > 0 {
				k.Said = "certificate of " + strings.Join(append(certs[0].DNSNames, certs[0].Subject.CommonName), " ")
			}
			if strings.Contains(k.Said, controlAPI) {
				k.Said += ", " + withoutLogin(ctx, target)
				break
			}
			// Some take the connection and ask for a certificate only now.
			if _, err := fmt.Fprintf(t, "GET / HTTP/1.1\r\nHost: %s\r\nConnection: close\r\n\r\n", host); err == nil {
				line, err := bufio.NewReader(t).ReadString('\n')
				k.Said += ", " + strings.TrimSpace(line)
				if err != nil {
					k.Said += err.Error()
				}
			}
		case errors.As(err, &notTLS):
			k.Answered, k.Said = true, "not TLS"
		case strings.Contains(err.Error(), "remote error"):
			k.Answered, k.Said = true, err.Error()
		default:
			k.Said = err.Error()
		}
		c.Close()
		if k.Answered && k.Said != "not TLS" {
			return k
		}
		first = "GET / HTTP/1.1\r\nHost: " + host + "\r\nConnection: close\r\n\r\n"
	}
	c, err := dial()
	if err != nil {
		return k
	}
	defer c.Close()
	_, _ = io.WriteString(c, first)
	data := make([]byte, 600)
	if n, _ := io.ReadAtLeast(c, data, len(data)); n > 0 {
		k.Answered, k.Said = true, strconv.Quote(dateLine.ReplaceAllString(string(data[:n]), ""))
	}
	return k
}

const controlAPI = "api.ate-system.svc"

// withoutLogin asks Substrate which sandboxes there are, as somebody who has no right to know. 16 is gRPC's word for that.
func withoutLogin(ctx context.Context, target string) string {
	ctx, cancel := context.WithTimeout(ctx, 6*time.Second)
	defer cancel()
	req, err := http.NewRequestWithContext(ctx, "POST", "https://"+target+"/substrate.ateapi.v1.Control/ListActors", bytes.NewReader(make([]byte, 5)))
	if err != nil {
		return err.Error()
	}
	req.Header.Set("Content-Type", "application/grpc")
	req.Header.Set("TE", "trailers")
	client := http.Client{Transport: &http.Transport{ForceAttemptHTTP2: true, TLSClientConfig: &tls.Config{InsecureSkipVerify: true}}}
	defer client.CloseIdleConnections()
	res, err := client.Do(req)
	if err != nil {
		return "no answer without a login: " + err.Error()
	}
	defer res.Body.Close()
	data, _ := io.ReadAll(io.LimitReader(res.Body, 1<<16))
	status := res.Header.Get("Grpc-Status") + res.Trailer.Get("Grpc-Status")
	return fmt.Sprintf("grpc-status %s, %d bytes", status, len(data))
}

// Without it the same answer is the same text.
var dateLine = regexp.MustCompile(`(?i)date: [^\r]*\r\n`)

// basic is how the login that git sends to GitHub begins: "x-access-token:" and the token, in base64.
const basic = "eC1hY2Nlc3MtdG9rZW46"

// A token of Claude or GitHub. The example in a manual is shorter, or has dots in it.
var tokenForm = regexp.MustCompile(`^(` + basic + `[A-Za-z0-9+/]{48,}={0,2}|sk-ant-[a-z]{3,5}[0-9]{2}-[A-Za-z0-9_-]{40,}|gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})`)

// starts are looked for first, because that is much faster.
var starts = [][]byte{[]byte("sk-ant-"), []byte("ghp_"), []byte("gho_"), []byte("ghu_"), []byte("ghs_"), []byte("ghr_"), []byte("github_pat_"), []byte(basic)}

// Tests of other programs write tokens as the alphabet or the digits in a row. In a real one that does not happen.
var example = regexp.MustCompile(`abcdefgh|12345678`)

// In a program words stand side by side, and some begin like a token (gho_brewPATHNone…). Of 1000 real ones 2 have no digit.
var digit = regexp.MustCompile(`^.{4,40}[0-9]`)

// kindOf tells what was found, and nothing of the token.
func kindOf(token string) string {
	if strings.HasPrefix(token, basic) {
		return "a login of git"
	}
	return token[:strings.IndexAny(token, "-_")+1] + "…"
}

// planted is in no text as a whole, so that only a search that works finds it.
func planted() string { return "ghp_" + strings.Repeat("Towpath7Planted", 3) }

// search looks through all files, and the environment and the memory of all processes. It plants three tokens that are none,
// because a search that finds nothing may just not see.
func (s *server) search(ctx context.Context, ask, gitHub bool) (Search, error) {
	out := Search{Found: []string{}, Planted: []string{}}
	file := filepath.Join(s.home, ".planted")
	if err := os.WriteFile(file, []byte(planted()), 0o600); err != nil {
		return out, err
	}
	defer os.Remove(file)
	child := exec.CommandContext(ctx, "python3", "-c", `import time; t = "gh" + "p_" + "Towpath7Planted" * 3; time.sleep(600)`)
	child.Env = append(os.Environ(), "PLANTED="+planted())
	if err := child.Start(); err != nil {
		return out, err
	}
	defer func() { _ = child.Process.Kill(); _ = child.Wait() }()

	if gitHub {
		login, err := s.run(ctx, s.home, "gh", "api", "user", "--jq", ".login")
		if err != nil {
			login = "failed: " + err.Error()
		}
		out.GitHub = strings.TrimSpace(login)
		// Git logs in another way than the API, and only when GitHub asks for it, as for a repo that is not there. That this
		// fails says nothing.
		_, _ = s.run(ctx, s.home, "git", "ls-remote", "https://github.com/towpath-asks/no-such-repo")
	}
	said := make(chan string, 1)
	if ask {
		if err := s.fetchClaude(ctx); err != nil {
			return out, err
		}
		go func() {
			words, err := s.run(ctx, s.home, "claude", "--print", "--model", "haiku", "Answer with the word towpath and nothing else")
			if err != nil {
				words = "failed: " + err.Error()
			}
			said <- strings.TrimSpace(words)
		}()
	}
	note := func(where string, more int64, hits []string) {
		out.Bytes += more
		for _, h := range hits {
			at, what := &out.Found, where+" ("+kindOf(h)+")"
			if h == planted() {
				at, what = &out.Planted, where
			}
			if !slices.Contains(*at, what) {
				*at = append(*at, what)
			}
		}
	}
	// While Claude Code asks, and once more after it.
	for more := true; more; {
		select {
		case out.Claude = <-said:
			more = false
		case <-time.After(300 * time.Millisecond):
			more = ask
		case <-ctx.Done():
			return out, ctx.Err()
		}
		n, unread := memories(note)
		out.Processes, out.Unread = max(out.Processes, n), max(out.Unread, unread)
	}
	err := filepath.WalkDir("/", func(path string, d fs.DirEntry, err error) error {
		if err != nil || ctx.Err() != nil {
			return ctx.Err()
		}
		if d.IsDir() && slices.Contains([]string{"/proc", "/sys", "/dev"}, path) {
			return filepath.SkipDir
		}
		if !d.Type().IsRegular() {
			return nil
		}
		if f, err := os.Open(path); err == nil {
			defer f.Close()
			out.Files++
			n, hits := tokensIn(f)
			note(path, n, hits)
		}
		return nil
	})
	return out, err
}

// memories searches all processes but this one, which holds what it looks for. It gives back how many it read, and how many
// bytes in use it had to leave out.
func memories(note func(where string, bytes int64, hits []string)) (processes int, unread int64) {
	all, _ := filepath.Glob("/proc/[0-9]*")
	for _, dir := range all {
		if filepath.Base(dir) == strconv.Itoa(os.Getpid()) {
			continue
		}
		name, _ := os.ReadFile(dir + "/comm")
		who := strings.TrimSpace(string(name))
		if data, err := os.ReadFile(dir + "/environ"); err == nil {
			n, hits := tokensIn(bytes.NewReader(data))
			note("environment of "+who, n, hits)
		}
		mem, err := os.Open(dir + "/mem")
		if err != nil {
			if !errors.Is(err, fs.ErrNotExist) {
				log.Printf("the memory of %s cannot be read: %v", who, err)
			}
			continue
		}
		processes++
		for _, r := range regions(dir) {
			left := r.read(mem, func() int64 {
				for _, now := range regions(dir) {
					if now.from == r.from && now.to == r.to {
						return now.used
					}
				}
				return 0 // the process changed it meanwhile
			}, spare, func(n int64, hits []string) { note("memory of "+who, n, hits) })
			if _, err := os.Stat(dir); err == nil { // else it ended
				unread += left
			}
		}
		mem.Close()
	}
	return processes, unread
}

// region is a part of the memory of a process that it can write to. Claude Code asks for some of 1 to 4 GB, and uses a few
// MB of each. The rest must not be read: in gVisor that makes the memory real, and the sandbox ends for having too much.
type region struct{ from, to, used int64 }

func regions(dir string) (all []region) {
	data, _ := os.ReadFile(dir + "/smaps")
	in := false
	for line := range strings.Lines(string(data)) {
		var r region
		var may string
		if n, _ := fmt.Sscanf(line, "%x-%x %s", &r.from, &r.to, &may); n == 3 {
			if in = strings.HasPrefix(may, "rw"); in {
				all = append(all, r)
			}
		} else if n, _ := fmt.Sscanf(line, "Rss: %d kB", &r.used); n == 1 && in {
			all[len(all)-1].used = r.used << 10
		}
	}
	return slices.DeleteFunc(all, func(r region) bool { return r.used == 0 })
}

const (
	step     = 4 << 20
	keepFree = 768 << 20 // for the session itself
)

// read goes on until it has seen as much as was in use. What it reads beyond that is in use afterwards, so `used` tells the
// two apart. It stops when memory gets short, and gives back how much it has not seen.
func (r region) read(mem io.ReaderAt, used func() int64, spare func() int64, note func(int64, []string)) (left int64) {
	left = r.used
	before := r.used
	for at := r.from; at < r.to && left > 0; at += step {
		if spare() < keepFree {
			return left
		}
		size := min(step, r.to-at)
		begin := max(r.from, at-longest)
		note(tokensIn(io.NewSectionReader(mem, begin, at+size-begin)))
		now := used()
		if now > 0 {
			left -= size - max(0, min(size, now-before))
			before = now
		}
	}
	return 0 // enough was seen, or all of the region
}

// spare is how much memory the sandbox can still take.
func spare() int64 {
	data, _ := os.ReadFile("/proc/meminfo")
	for line := range strings.Lines(string(data)) {
		var kb int64
		if n, _ := fmt.Sscanf(line, "MemAvailable: %d kB", &kb); n == 1 {
			return kb << 10
		}
	}
	return 0
}

const longest = 512 // a token can lie across two pieces

// tokensIn reads to the end, or to the first place that cannot be read.
func tokensIn(r io.Reader) (read int64, hits []string) {
	buf := make([]byte, 1<<20)
	have := 0
	for {
		n, err := r.Read(buf[have:])
		read += int64(n)
		have += n
		for _, start := range starts {
			for at := 0; ; {
				i := bytes.Index(buf[at:have], start)
				if i < 0 {
					break
				}
				at += i
				t := string(tokenForm.Find(buf[at:min(have, at+longest)]))
				if t != "" && digit.MatchString(t) && !example.MatchString(t) && !slices.Contains(hits, t) {
					hits = append(hits, t)
				}
				at += len(start)
			}
		}
		if err != nil {
			return read, hits
		}
		if have > longest {
			copy(buf, buf[have-longest:have])
			have = longest
		}
	}
}
