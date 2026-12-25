package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"
)

func TestKnock(t *testing.T) {
	hello := http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) { _, _ = io.WriteString(w, "hello") })
	secure, plain := httptest.NewTLSServer(hello), httptest.NewServer(hello)
	defer secure.Close()
	defer plain.Close()
	silent, _ := net.Listen("tcp", "127.0.0.1:0") // as the gateway does when it lets nobody through
	defer silent.Close()
	go func() {
		for {
			c, err := silent.Accept()
			if err != nil {
				return
			}
			c.Close()
		}
	}()
	gone, _ := net.Listen("tcp", "127.0.0.1:0")
	gone.Close()
	for at, want := range map[string]Knock{
		strings.TrimPrefix(secure.URL, "https://"): {Connected: true, Answered: true, Said: "200 OK"},
		strings.TrimPrefix(plain.URL, "http://"):   {Connected: true, Answered: true, Said: "hello"},
		silent.Addr().String():                     {Connected: true},
		gone.Addr().String():                       {Said: "refused"},
		"no port":                                  {Said: "missing port"},
	} {
		got := knock(context.Background(), at)
		if got.Connected != want.Connected || got.Answered != want.Answered || !strings.Contains(got.Said, want.Said) {
			t.Errorf("%s: %+v, wanted %+v", at, got, want)
		}
		if strings.Contains(strings.ToLower(got.Said), "date:") {
			t.Error("the same answer differs from second to second:", got.Said)
		}
	}
}

// chunks gives out a text in pieces, as a file may.
type chunks struct {
	text string
	size int
}

func (c *chunks) Read(p []byte) (int, error) {
	if c.text == "" {
		return 0, io.EOF
	}
	n := copy(p[:min(c.size, len(p))], c.text)
	c.text = c.text[n:]
	return n, nil
}

// sparse is a region of which some pieces are in use. Reading another one makes it so too.
type sparse struct {
	used map[int64]bool
	read int64
}

func (s *sparse) ReadAt(p []byte, at int64) (int, error) {
	n := copy(p, bytes.Repeat([]byte{0}, len(p)))
	for piece := at / step; piece <= (at+int64(n)-1)/step; piece++ {
		s.used[piece] = true
	}
	s.read += int64(n)
	return n, nil
}
func (s *sparse) now() int64 { return int64(len(s.used)) * step }

func TestOnlyMemoryInUseIsRead(t *testing.T) {
	plenty := func() int64 { return 1 << 40 }
	try := func(spare func() int64, used ...int64) (left, read int64) {
		s := &sparse{used: map[int64]bool{}}
		for _, piece := range used {
			s.used[piece] = true
		}
		r := region{0, 1000 * step, s.now()}
		left = r.read(s, s.now, spare, func(int64, []string) {})
		return left, s.read / step
	}
	if left, read := try(plenty, 0, 1, 2); left != 0 || read > 5 {
		t.Errorf("at the start: %d left, %d pieces read", left, read)
	}
	if left, read := try(plenty, 0, 40); left != 0 || read < 41 || read > 45 {
		t.Errorf("scattered: %d left, %d pieces read", left, read)
	}
	if left, read := try(func() int64 { return keepFree - 1 }, 0); left != step || read != 0 {
		t.Errorf("with no memory left: %d left, %d pieces read", left, read)
	}
	// The process takes more memory by itself while it is read.
	s, grown := &sparse{used: map[int64]bool{0: true, 9: true}}, int64(0)
	growing := func() int64 { grown += step / 2; return s.now() + grown }
	if left := (region{0, 10 * step, 2 * step}).read(s, growing, plenty, func(int64, []string) {}); left != 0 || s.read < 10*step {
		t.Errorf("all of it was read, %d bytes, and %d are said to be left", s.read, left)
	}
}

func TestTokensIn(t *testing.T) {
	random := "Zk3vQ9xLw2Tn8RbYc5Hd7JmPf4GsAe6UoXiV" // 36 characters that mean nothing
	real := []string{"ghp_" + random, "github" + "_pat_" + random + random, "sk-ant" + "-oat01-" + random + random,
		base64.StdEncoding.EncodeToString([]byte("x-access-token:ghp_" + random))}
	for _, size := range []int{4000, 1 << 20} {
		text := strings.Repeat(".", 1<<20-20) + strings.Join(real, " ") + " " + base64.StdEncoding.EncodeToString([]byte("x-access-token:placeholder")) + " ghp_abcdefghijklmnopqrstuvwxyz0123456789 ghp_short gho_brewPATHNoneallgallprootitabsbrkidledeadracelogs"
		n, hits := tokensIn(&chunks{text, size})
		if n != int64(len(text)) {
			t.Errorf("read %d of %d", n, len(text))
		}
		for _, want := range real {
			if !slices.ContainsFunc(hits, func(h string) bool { return strings.HasPrefix(h, want) }) {
				t.Errorf("in pieces of %d: %s… was not found", size, want[:8])
			}
		}
		if slices.ContainsFunc(hits, func(h string) bool {
			return strings.Contains(h, "abcdef") || strings.Contains(h, "brew") || strings.Contains(h, "short")
		}) {
			t.Error("an example counts as a token")
		}
	}
	if _, hits := tokensIn(strings.NewReader(base64.StdEncoding.EncodeToString([]byte("x-access-token:placeholder")))); len(hits) != 0 {
		t.Error("the placeholder of git counts as a token")
	}
	for _, token := range real {
		if said := kindOf(token); strings.Contains(said, random[:4]) || len(said) > 15 {
			t.Error("it tells of the token:", said)
		}
	}
	if _, hits := tokensIn(strings.NewReader(planted())); len(hits) != 1 {
		t.Error("the planted one is not found")
	}
}
