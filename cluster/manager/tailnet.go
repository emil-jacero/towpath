package main

import (
	"cmp"
	"context"
	"errors"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"

	"tailscale.com/client/local"
	"tailscale.com/envknob"
	"tailscale.com/tsnet"
)

// Tailnet is how the page stands in the tailnet of the person.
type Tailnet struct {
	Wanted  bool   `json:"wanted"`
	Address string `json:"address,omitempty"` // of the page. Empty: nobody reaches it there yet
	Why     string `json:"why,omitempty"`     // not
}

// tailnet brings the page and the Inbox to the devices of their owner, and to nobody else's. It is a device of its own there,
// with exactly two ports. Tailscale's ordinary program is not used, because in a pod it passes every port on to loopback, and
// loopback is where the Inbox trusts whoever comes.
type tailnet struct {
	name   string // of the device
	folder string // where it keeps who it is, so that a new pod is the same device
	key    string // the file with the key to join. Needed once
}

const inboxDoor = ":8443" // of the Inbox in the tailnet. The page has the ordinary one

// serve stays until ctx ends, and tries again when it cannot join.
func (t tailnet) serve(ctx context.Context, w *web, inbox string) {
	envknob.SetNoLogsNoSupport() // else its log goes to Tailscale
	for {
		err := t.once(ctx, w, inbox)
		if ctx.Err() != nil {
			return
		}
		log.Printf("tailnet: %v", err)
		w.setTailnet(Tailnet{Wanted: true, Why: err.Error()})
		select {
		case <-ctx.Done():
			return
		case <-time.After(10 * time.Second):
		}
	}
}

func (t tailnet) once(ctx context.Context, w *web, inbox string) error {
	key, err := os.ReadFile(t.key)
	if err != nil && !errors.Is(err, os.ErrNotExist) {
		return err
	}
	if err := os.MkdirAll(t.folder, 0o700); err != nil {
		return err
	}
	s := &tsnet.Server{Dir: t.folder, Hostname: t.name, AuthKey: strings.TrimSpace(string(key)), UserLogf: log.Printf}
	defer s.Close()
	if _, err := os.Stat(filepath.Join(t.folder, "tailscaled.state")); err != nil && len(key) == 0 {
		return Refused("There is no key to join your tailnet with")
	}
	joined, cancel := context.WithCancel(ctx)
	defer cancel()
	go func() { // it may wait for the person, and goes on by itself when they have done their part
		for wait := 10 * time.Second; ; wait = 5 * time.Second {
			select {
			case <-joined.Done():
				return
			case <-time.After(wait):
			}
			if why := whyNot(joined, s, len(key) > 0); joined.Err() == nil {
				w.setTailnet(Tailnet{Wanted: true, Why: why})
			}
		}
	}()
	long, stop := context.WithTimeout(ctx, 10*time.Minute) // then it reads the key again
	defer stop()
	is, err := s.Up(long)
	if err != nil {
		if errors.Is(err, context.DeadlineExceeded) {
			return Refused(whyNot(ctx, s, len(key) > 0))
		}
		return err
	}
	cancel()
	if len(is.CertDomains) == 0 {
		return Refused("Your tailnet gives no certificates. Switch on MagicDNS and HTTPS on the page DNS of Tailscale's console")
	}
	ask, err := s.LocalClient()
	if err != nil {
		return err
	}
	name := is.CertDomains[0]
	// Fetched here and not with the first visit, so that a failure is told.
	if _, _, err := ask.CertPair(long, name); err != nil {
		return Refused(fmt.Sprintf("There is no certificate for %s: %v", name, err))
	}
	ended, there := make(chan error, 2), w.onTailnet(caller(ask), inbox)
	for door, h := range map[string]http.Handler{":443": there.page, inboxDoor: there.inbox} {
		l, err := s.ListenTLS("tcp", door)
		if err != nil {
			return err
		}
		at := &http.Server{Handler: h, ReadHeaderTimeout: 10 * time.Second}
		defer at.Close()
		go func() { ended <- at.Serve(l) }()
	}
	log.Printf("the page is at https://%s", name)
	w.setTailnet(Tailnet{Wanted: true, Address: "https://" + name})
	w.mu.Lock()
	w.leave = ask.Logout
	w.mu.Unlock()
	w.computers.through(s.Dial)
	defer w.computers.through(nil)
	select {
	case <-ctx.Done():
		return ctx.Err()
	case err := <-ended:
		return err
	}
}

// caller asks Tailscale's library whose device a request comes from.
func caller(ask *local.Client) func(*http.Request) (string, error) {
	return func(r *http.Request) (string, error) {
		is, err := ask.WhoIs(r.Context(), r.RemoteAddr)
		if err != nil {
			return "", err
		}
		if is.UserProfile == nil || is.Node == nil || is.Node.IsTagged() {
			return "", errors.New("a device without a person")
		}
		return is.UserProfile.LoginName, nil
	}
}

// whyNot asks Tailscale's library in which state it stands.
func whyNot(ctx context.Context, s *tsnet.Server, key bool) string {
	ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
	defer cancel()
	ask, err := s.LocalClient()
	if err != nil {
		return err.Error()
	}
	is, err := ask.StatusWithoutPeers(ctx)
	switch {
	case err != nil:
		return err.Error()
	case is.BackendState == "NeedsMachineAuth":
		return "Your tailnet asks for your approval of this device: https://login.tailscale.com/admin/machines"
	case !key:
		return "There is no key to join with"
	}
	return "Tailscale says: " + strings.Join(append(is.Health, is.BackendState), ". ")
}

func (m *Manager) setTailnet(is Tailnet) {
	m.mu.Lock()
	defer m.mu.Unlock()
	m.tailnet = is
}

func (m *Manager) inTailnet() Tailnet {
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.tailnet
}

// inboxFor is where a session tells the person to find the Inbox.
func (m *Manager) inboxFor() string {
	if at := m.inTailnet().Address; at != "" {
		return at + inboxDoor
	}
	return m.InboxURL
}

// leaveTailnet takes the device off the list of the tailnet, so that the next Towpath gets its name.
func (w *web) leaveTailnet(rw http.ResponseWriter, r *http.Request) {
	w.mu.Lock()
	leave := w.leave
	w.mu.Unlock()
	if leave == nil {
		no(rw, Refused(cmp.Or(w.inTailnet().Why, "this Towpath is in no tailnet")))
		return
	}
	if err := leave(r.Context()); err != nil {
		no(rw, err)
		return
	}
	reply(rw, http.StatusOK, map[string]bool{"left": true})
}
