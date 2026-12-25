package main

import (
	"context"
	"crypto/tls"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"tailscale.com/derp/derpserver"
	"tailscale.com/net/netns"
	"tailscale.com/net/stun/stuntest"
	"tailscale.com/tailcfg"
	"tailscale.com/tsnet"
	"tailscale.com/tstest/integration/testcontrol"
	"tailscale.com/types/key"
	"tailscale.com/types/logger"
	"tailscale.com/types/nettype"
)

// relay is where the devices of a tailnet find each other.
func relay(t *testing.T) *tailcfg.DERPMap {
	d := derpserver.New(key.NewNode(), logger.Discard)
	s := httptest.NewUnstartedServer(derpserver.Handler(d))
	s.Config.TLSNextProto = map[string]func(*http.Server, *tls.Conn, http.Handler){}
	s.StartTLS()
	stun, stop := stuntest.ServeWithPacketListener(t, nettype.Std{})
	t.Cleanup(func() { s.CloseClientConnections(); s.Close(); d.Close(); stop() })
	return &tailcfg.DERPMap{Regions: map[tailcfg.DERPRegionID]*tailcfg.DERPRegion{1: {RegionID: 1, RegionCode: "test", Nodes: []*tailcfg.DERPNode{{
		Name: "t1", RegionID: 1, HostName: "127.0.0.1", IPv4: "127.0.0.1", IPv6: "none", STUNPort: stun.Port, STUNTestIP: "127.0.0.1",
		DERPPort: s.Listener.Addr().(*net.TCPAddr).Port, InsecureForTests: true}}}}}
}

// A small tailnet on this computer, with a device for Towpath, one of its owner and one of somebody else.
func TestOnlyTheOwnerInTheTailnet(t *testing.T) {
	netns.SetEnabled(false)
	defer netns.SetEnabled(true)
	control := &testcontrol.Server{DERPMap: relay(t), Logf: logger.Discard, AllOnline: true,
		DNSConfig: &tailcfg.DNSConfig{Proxied: true}, MagicDNSDomain: "example.ts.net"}
	control.HTTPTestServer = httptest.NewServer(control)
	defer control.HTTPTestServer.Close()
	ctx, cancel := context.WithTimeout(t.Context(), time.Minute)
	defer cancel()
	joins := func(name string) *tsnet.Server {
		s := &tsnet.Server{Dir: t.TempDir(), Hostname: name, ControlURL: control.HTTPTestServer.URL}
		t.Cleanup(func() { s.Close() })
		if _, err := s.Up(ctx); err != nil {
			t.Fatal(name, err)
		}
		return s
	}
	towpath, owner, other := joins("towpath"), joins("owner"), joins("other")
	ask, err := towpath.LocalClient()
	if err != nil {
		t.Fatal(err)
	}
	login := func(s *tsnet.Server) string {
		ip, _ := s.TailscaleIPs()
		is, err := ask.WhoIs(ctx, ip.String())
		for ; err != nil && ctx.Err() == nil; is, err = ask.WhoIs(ctx, ip.String()) {
			time.Sleep(50 * time.Millisecond) // it hears of the others a moment later
		}
		if err != nil {
			t.Fatal(err)
		}
		return is.UserProfile.LoginName
	}
	if login(owner) == login(other) {
		t.Fatal("both devices belong to", login(other))
	}

	page := &web{Manager: build(t).Manager, owner: login(owner)}
	l, err := towpath.Listen("tcp", ":443")
	if err != nil {
		t.Fatal(err)
	}
	go http.Serve(l, page.owned(caller(ask), http.HandlerFunc(func(rw http.ResponseWriter, _ *http.Request) { io.WriteString(rw, "the page") })))
	// Something on loopback that nobody published, as the Inbox is.
	inside := httptest.NewServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) { t.Error("somebody came in on loopback") }))
	defer inside.Close()

	ip, _ := towpath.TailscaleIPs()
	asks := func(s *tsnet.Server, port string, head ...string) (int, error) {
		c := s.HTTPClient()
		c.Timeout = 10 * time.Second
		r, _ := http.NewRequestWithContext(ctx, "GET", "http://"+ip.String()+":"+port+"/", nil)
		for _, h := range head {
			r.Header.Set("Tailscale-User-Login", h)
		}
		res, err := c.Do(r)
		if err != nil {
			return 0, err
		}
		res.Body.Close()
		return res.StatusCode, nil
	}
	if code, err := asks(owner, "443"); code != 200 {
		t.Error("the owner:", code, err)
	}
	if code, err := asks(other, "443"); code != 403 {
		t.Error("somebody else:", code, err)
	}
	if code, err := asks(other, "443", login(owner)); code != 403 {
		t.Error("somebody else who says that they are the owner:", code, err)
	}
	port := inside.URL[len("http://127.0.0.1:"):]
	if code, err := asks(owner, port); err == nil {
		t.Error("a port that nobody published answers", code)
	}
}
