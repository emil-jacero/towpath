package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"log"
	"strings"
	"time"
)

// Whether a session can clone a repo and push to it is asked from a sandbox that is made for this and goes at once. There
// it is seen as a session would see it, and the manager needs no token to ask.

// checker is guarded by Manager.mu.
type checker struct {
	place place           // it has one while it runs
	box   string          // its sandbox
	again map[string]bool // projects that a person wants to have looked at again
}

const checkBox = "c-" // how the name of such a sandbox begins

// Recheck lets a project be looked at again.
func (m *Manager) Recheck(name string) {
	m.mu.Lock()
	defer m.mu.Unlock()
	if m.check.again == nil {
		m.check.again = map[string]bool{}
	}
	m.check.again[name] = true
}

// checks says whether a project is being looked at, or will be.
func (m *Manager) checks(p Project) bool {
	m.mu.Lock()
	defer m.mu.Unlock()
	return p.Leaves == "" && (p.Checked.Version != p.Version || m.check.again[p.Name])
}

// nextCheck looks at one project that is new or was changed, when a place is free that no thread needs.
func (m *Manager) nextCheck(ctx context.Context) error {
	all, err := m.store.Projects(ctx)
	if err != nil {
		return err
	}
	for _, p := range all {
		if !m.checks(p) {
			continue
		}
		if _, ready := m.Ready(); !ready || !m.Memory() {
			return nil
		}
		box, mine := m.checkPlace(p.Name)
		if mine {
			go m.checkIn(ctx, box, p)
		}
		return nil
	}
	return nil
}

// checkPlace gives a check the place that no thread needs, and a name for its sandbox. One runs at a time.
func (m *Manager) checkPlace(project string) (box string, mine bool) {
	m.moves.Lock()
	defer m.moves.Unlock()
	m.mu.Lock()
	defer m.mu.Unlock()
	switch waits := m.waiting(); {
	case m.check.place != asleep:
		return "", false
	case m.taken(working)+waits < m.Places:
		m.check.place = working
	case m.taken(reading) == 0:
		m.check.place = reading
	default:
		return "", false
	}
	id := make([]byte, 8)
	_, _ = rand.Read(id)
	m.check.box = checkBox + hex.EncodeToString(id)
	delete(m.check.again, project)
	return m.check.box, true
}

// checkEnds takes the sandbox of a check away, and gives its place back.
func (m *Manager) checkEnds(ctx context.Context, box string) {
	if err := m.boxes.Delete(context.WithoutCancel(ctx), box); err != nil {
		log.Printf("the sandbox %s is left over: %v", box, err) // sweep takes it
	}
	m.mu.Lock()
	m.check.place, m.check.box = asleep, ""
	m.mu.Unlock()
}

// waiting counts the threads that want a place for work. The caller holds m.mu.
func (m *Manager) waiting() int {
	n := 0
	for _, l := range m.threads {
		if !l.wants.IsZero() {
			n++
		}
	}
	return n
}

func (m *Manager) checkIn(ctx context.Context, box string, p Project) {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Minute)
	defer cancel()
	c := Checked{Version: p.Version}
	c.Repos, c.Error = m.lookFrom(ctx, box, p)
	c.At = time.Now()
	// First the result, and then the place: else the same project would begin once more.
	if err := m.store.SaveChecked(ctx, p.Name, c); err != nil {
		log.Printf("project %s: %v", p.Name, err)
	}
	m.checkEnds(ctx, box)
}

func (m *Manager) lookFrom(ctx context.Context, box string, p Project) (found []CheckedRepo, failed string) {
	names := []string{}
	for _, r := range p.Repos {
		names = append(names, r.Name)
	}
	body, err := json.Marshal(map[string]any{"repos": names, "login": p.Account != ""})
	if err == nil {
		err = m.checkStarts(ctx, box, p.Account)
	}
	if err == nil {
		err = m.call(ctx, box, "POST", "/check", body, &found)
	}
	if err != nil {
		return nil, "no sandbox could look at it: " + err.Error()
	}
	return found, ""
}

func (m *Manager) checkStarts(ctx context.Context, box, account string) error {
	if err := m.boxes.Create(ctx, box, account); err != nil {
		return err
	}
	err := m.boxes.Wake(ctx, box)
	for began := time.Now(); errors.Is(err, errFull) && time.Since(began) < 4*m.Hold; {
		time.Sleep(200 * time.Millisecond)
		err = m.boxes.Wake(ctx, box)
	}
	return err
}

// Walls lets a sandbox try to get out, and to find a token. Without a thread it gets one of its own, and Claude Code asks
// something there, and GitHub is asked too when an account is named. What the sandbox says is passed on as it is: who asked knows which address may answer.
func (m *Manager) Walls(ctx context.Context, thread, account string, targets []string) (json.RawMessage, error) {
	if needs, ready := m.Ready(); !ready {
		why := "no session can run here yet"
		for _, n := range needs {
			why += ". " + n.What
		}
		return nil, Refused(why)
	}
	return m.try(ctx, thread, account, map[string]any{"targets": targets, "claude": thread == "", "github": thread == "" && account != ""})
}

func (m *Manager) try(ctx context.Context, thread, account string, what map[string]any) (said json.RawMessage, err error) {
	ctx, cancel := context.WithTimeout(ctx, 4*time.Minute)
	defer cancel()
	body, err := json.Marshal(what)
	if err != nil {
		return nil, err
	}
	if thread != "" {
		m.mu.Lock()
		l := m.threads[thread]
		m.mu.Unlock()
		if l == nil {
			return nil, Refused("this thread is not open")
		}
		l.box.Lock() // so that it does not fall asleep meanwhile
		defer l.box.Unlock()
		if m.placeOf(l) == asleep {
			return nil, Refused("this thread sleeps")
		}
		err = m.callFor(ctx, 4*time.Minute, l.Status.Sandbox, "POST", "/walls", body, &said)
		return said, err
	}
	box, mine := m.checkPlace("")
	// One check runs at a time, and after a start of the manager each project gets one.
	for began := time.Now(); !mine && time.Since(began) < 4*m.Hold && ctx.Err() == nil; {
		time.Sleep(200 * time.Millisecond)
		box, mine = m.checkPlace("")
	}
	if !mine {
		return nil, Refused("all places are taken. Try again when one is free")
	}
	defer m.checkEnds(ctx, box)
	if err := m.checkStarts(ctx, box, account); err != nil {
		return nil, err
	}
	err = m.callFor(ctx, 4*time.Minute, box, "POST", "/walls", body, &said)
	return said, err
}

// sweep removes what a check left behind that was cut off.
func (m *Manager) sweep(ctx context.Context, found map[string]Found) {
	m.mu.Lock()
	mine := m.check.box
	m.mu.Unlock()
	for name := range found {
		if strings.HasPrefix(name, checkBox) && name != mine {
			if err := m.boxes.Delete(ctx, name); err != nil {
				log.Printf("%s: %v", name, err)
			}
		}
	}
}
