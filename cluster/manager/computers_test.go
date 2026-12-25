package main

import (
	"context"
	"crypto/x509"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"
)

type links struct {
	Hub
	linked map[int]string
	fail   error
}

func (l *links) Link(_ context.Context, code string, port int) error {
	if l.fail == nil {
		l.linked[port] = code
	}
	return l.fail
}
func (l *links) Unlink(_ context.Context, port int) error { delete(l.linked, port); return nil }

func TestTheInboxOfALaptop(t *testing.T) {
	var got *http.Request
	laptop := httptest.NewTLSServer(http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) { got = r; io.WriteString(rw, "its threads") }))
	defer laptop.Close()
	trust := x509.NewCertPool()
	trust.AddCert(laptop.Certificate())
	doors := map[int]http.Handler{}
	hub := &links{linked: map[int]string{}}
	build := func(file string) *computers {
		c := &computers{file: file, hub: hub, trust: trust, listen: func(port int, h http.Handler) (func(), error) {
			doors[port] = h
			return func() { delete(doors, port) }, nil
		}}
		if err := c.open(); err != nil {
			t.Fatal(err)
		}
		return c
	}
	file := filepath.Join(t.TempDir(), "computers.json")
	c := build(file)
	for _, code := range []string{"", "123456", "https://evil.example/?code=1&tailnet=x.ts.net", "plannotator://link?v=1&code=1", "plannotator://link?code=1&tailnet=evil.example:8443",
		"plannotator://link?code=1&tailnet=http://a.b.ts.net:8443", "plannotator://link?code=1&tailnet=evil.example/.ts.net", "plannotator://link?code=1&tailnet=a.ts.net@evil.example"} {
		if err := c.link(t.Context(), code); err == nil {
			t.Error("taken:", code)
		}
	}
	if len(doors)+len(hub.linked) != 0 {
		t.Fatal(doors, hub.linked)
	}
	code := "plannotator://link?v=1&id=x&name=Ann%27s+laptop&tailnet=https%3A%2F%2Flaptop.example.ts.net%3A8443&secret=s&code=1"
	if err := c.link(t.Context(), code); err != nil {
		t.Fatal(err)
	}
	if err := c.link(t.Context(), code); err == nil {
		t.Error("linked twice")
	}
	if all := c.list(); len(all) != 1 || all[0] != (Computer{"Ann's laptop", "https://laptop.example.ts.net:8443", 4099}) || hub.linked[4099] != code {
		t.Fatal(all, hub.linked)
	}

	asks := func(c *computers) (string, error) {
		s := httptest.NewServer(doors[4099])
		defer s.Close()
		res, err := http.Get(s.URL + "/api/inbox/device/threads")
		if err != nil {
			return "", err
		}
		defer res.Body.Close()
		said, _ := io.ReadAll(res.Body)
		return string(said), nil
	}
	if said, err := asks(c); err == nil {
		t.Error("an answer without a tailnet:", said)
	}
	// After a new start it is there again. The stand-in has a certificate for example.com only.
	c = build(file)
	asked := ""
	c.through(func(ctx context.Context, network, address string) (net.Conn, error) {
		asked = address
		return (&net.Dialer{}).DialContext(ctx, network, laptop.Listener.Addr().String())
	})
	if said, err := asks(c); err == nil {
		t.Error("a certificate for another name was taken:", said)
	}
	if asked != "laptop.example.ts.net:8443" {
		t.Error("asked", asked)
	}
	c.all[0].Address = "https://example.com:8443"
	doors[4099] = c.to(c.all[0])
	if said, err := asks(c); err != nil || said != "its threads" || got.Host != "example.com:8443" || !strings.HasSuffix(got.URL.Path, "/device/threads") {
		t.Error(said, err, got)
	}
	if err := c.unlink(t.Context(), 4099); err != nil || len(doors)+len(hub.linked)+len(c.list())+len(build(file).list()) != 0 {
		t.Error(err, doors, hub.linked)
	}
}
