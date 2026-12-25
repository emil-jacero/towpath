package main

import (
	"context"
	"crypto/x509"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net"
	"net/http"
	"net/http/httputil"
	"net/url"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Computer is another Inbox of the person, such as the one of their laptop, whose threads they read and answer here too.
type Computer struct {
	Name    string `json:"name"`
	Address string `json:"address"` // of its door in the tailnet
	Port    int    `json:"port"`    // here on loopback, where the Inbox of the cluster finds it
}

const lastComputer = firstPort - 2 // they get the ports below those of the threads

// computers are linked one way, like the threads: the laptop learns nothing of the cluster. Only the manager is a device of
// the tailnet, so what the Inbox asks at a port here is passed on through it.
type computers struct {
	file   string
	hub    Hub
	listen func(int, http.Handler) (func(), error)
	trust  *x509.CertPool // nil: the usual ones

	busy sync.Mutex // one link at a time
	mu   sync.Mutex
	all  []Computer
	shut map[int]func()
	dial func(ctx context.Context, network, address string) (net.Conn, error) // nil: there is no tailnet now
}

// open brings back those that were linked before.
func (c *computers) open() error {
	c.shut = map[int]func(){}
	data, err := os.ReadFile(c.file)
	if errors.Is(err, fs.ErrNotExist) {
		return nil
	}
	if err == nil {
		err = json.Unmarshal(data, &c.all)
	}
	for _, one := range c.all {
		if err == nil {
			c.shut[one.Port], err = c.listen(one.Port, c.to(one))
		}
	}
	return err
}

func (c *computers) through(dial func(context.Context, string, string) (net.Conn, error)) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.dial = dial
}

func (c *computers) list() []Computer {
	c.mu.Lock()
	defer c.mu.Unlock()
	return append([]Computer{}, c.all...)
}

// to passes on what the Inbox asks at the port of a computer.
func (c *computers) to(one Computer) http.Handler {
	at, _ := url.Parse(one.Address)
	way := http.DefaultTransport.(*http.Transport).Clone()
	way.Proxy, way.ForceAttemptHTTP2 = nil, false
	way.TLSClientConfig.RootCAs = c.trust
	way.DialContext = func(ctx context.Context, network, address string) (net.Conn, error) {
		c.mu.Lock()
		dial := c.dial
		c.mu.Unlock()
		if dial == nil {
			return nil, errors.New("this Towpath is not in the tailnet now")
		}
		ctx, cancel := context.WithTimeout(ctx, 10*time.Second)
		defer cancel()
		return dial(ctx, network, address)
	}
	return &httputil.ReverseProxy{
		FlushInterval: -1,
		Transport:     way,
		Rewrite:       func(p *httputil.ProxyRequest) { p.SetURL(at) },
		ErrorHandler: func(_ http.ResponseWriter, _ *http.Request, _ error) {
			panic(http.ErrAbortHandler) // no answer at all is what a computer gives that sleeps
		},
	}
}

// doorOf reads a code of `plannotator inbox link --offer --tailscale`. The address is taken only when it is one of a tailnet,
// because the Inbox sends the secrets of the link there.
func doorOf(code string) (Computer, error) {
	u, err := url.Parse(strings.TrimSpace(code))
	if err != nil || u.Scheme != "plannotator" || u.Host != "link" || u.Query().Get("code") == "" {
		return Computer{}, Refused("this is no code of `plannotator inbox link --offer --tailscale`")
	}
	address := u.Query().Get("tailnet")
	if address == "" {
		return Computer{}, Refused("the code names no address in your tailnet. Make it with --tailscale")
	}
	if !strings.Contains(address, "://") {
		address = "https://" + address
	}
	at, err := url.Parse(address)
	if err != nil || at.Scheme != "https" || !strings.HasSuffix(at.Hostname(), ".ts.net") || at.User != nil {
		return Computer{}, Refused("the address in the code is not one of a tailnet")
	}
	name := u.Query().Get("name")
	if name == "" {
		name, _, _ = strings.Cut(at.Hostname(), ".")
	}
	return Computer{Name: name, Address: "https://" + at.Host}, nil
}

func (c *computers) link(ctx context.Context, code string) error {
	one, err := doorOf(code)
	if err != nil {
		return err
	}
	c.busy.Lock()
	defer c.busy.Unlock()
	used := map[int]bool{}
	for _, other := range c.list() {
		if other.Address == one.Address {
			return Refused(other.Name + " is linked already")
		}
		used[other.Port] = true
	}
	for one.Port = lastComputer; used[one.Port]; one.Port-- {
	}
	shut, err := c.listen(one.Port, c.to(one))
	if err != nil {
		return err
	}
	if err := c.hub.Link(ctx, strings.TrimSpace(code), one.Port); err != nil {
		shut()
		return Refused("it was not linked: " + err.Error())
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	c.all, c.shut[one.Port] = append(c.all, one), shut
	log.Printf("the Inbox of %s is linked", one.Name)
	return c.keep()
}

func (c *computers) unlink(ctx context.Context, port int) error {
	c.busy.Lock()
	defer c.busy.Unlock()
	if err := c.hub.Unlink(ctx, port); err != nil {
		return err
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	for i, one := range c.all {
		if one.Port == port {
			c.shut[port]()
			delete(c.shut, port)
			c.all = append(c.all[:i:i], c.all[i+1:]...)
			return c.keep()
		}
	}
	return Refused("there is no such computer any more")
}

// keep writes the list down. The caller holds c.mu.
func (c *computers) keep() error {
	data, err := json.Marshal(c.all)
	if err != nil {
		return err
	}
	if err := os.WriteFile(c.file+".new", data, 0o600); err != nil {
		return err
	}
	return os.Rename(c.file+".new", c.file)
}

func (w *web) linkComputer(rw http.ResponseWriter, r *http.Request) {
	var in struct{ Code string }
	if !take(rw, r, &in) {
		return
	}
	if err := w.computers.link(r.Context(), in.Code); err != nil {
		no(rw, err)
		return
	}
	reply(rw, http.StatusCreated, w.computers.list())
}

func (w *web) unlinkComputer(rw http.ResponseWriter, r *http.Request) {
	port, _ := strconv.Atoi(r.PathValue("port"))
	if err := w.computers.unlink(r.Context(), port); err != nil {
		no(rw, err)
		return
	}
	reply(rw, http.StatusOK, w.computers.list())
}
