package main

import (
	"context"
	"errors"
	"log"
	"slices"
	"sync"
	"time"
)

// give hands free places for work to the sessions that wait, in the order in which they began to. When none is free, a
// session that only idles away its last minutes makes room.
func (m *Manager) give(ctx context.Context) {
	m.moves.Lock()
	defer m.moves.Unlock()
	for {
		m.mu.Lock()
		var next *live
		for _, l := range m.sorted() {
			if !l.wants.IsZero() && (next == nil || l.wants.Before(next.wants)) {
				next = l
			}
		}
		sleeps := next != nil && next.place == asleep
		m.mu.Unlock()
		if next == nil || !m.room(ctx) || sleeps && !m.Memory() {
			return
		}
		if err := m.wake(ctx, next, working, "its turn"); err != nil {
			if errors.Is(err, errFull) {
				return
			}
			log.Printf("%s does not wake: %v", next.Name, err)
			m.mu.Lock()
			started := next.Status.Sandbox != ""
			if started {
				// It must not hold up those behind it. When an answer waits for it, the Inbox knocks again.
				next.doing.State, next.doing.Step, next.doing.Error, next.wants = Failed, "sandbox", err.Error(), time.Time{}
			}
			m.mu.Unlock()
			if !started {
				return
			}
			continue
		}
		m.mu.Lock()
		linked := next.Status.Linked && next.place == working
		m.mu.Unlock()
		if linked {
			// The Inbox holds the answer, and by itself it tries again only after up to 30 seconds.
			go m.hub.Poke(next.Status.Port)
		}
	}
}

// room says whether a place for work is free, and makes one free when it can. The caller holds m.moves.
func (m *Manager) room(ctx context.Context) bool {
	m.mu.Lock()
	free := m.taken(working) < m.Places
	var idle []*live
	for _, l := range m.sorted() {
		if l.place == working && !l.doing.Busy && time.Since(l.got) >= m.Grace && time.Since(l.quiet) >= m.Grace {
			idle = append(idle, l)
		}
	}
	m.mu.Unlock()
	if free {
		return true
	}
	for _, l := range idle {
		// An answer that is on its way to a session has not reached it yet.
		if w, err := m.hub.Held(l.Status.Port); err != nil || !w.Answer.IsZero() {
			continue
		}
		if err := m.sleep(ctx, l, func() bool { return true }); err != nil {
			log.Printf("%s: %v", l.Name, err)
		}
		if m.placeOf(l) == asleep {
			return true
		}
	}
	return false
}

func (m *Manager) placeOf(l *live) place {
	m.mu.Lock()
	defer m.mu.Unlock()
	return l.place
}

// read wakes a session so that a person can read what it asked. When all places for work are taken, it gets the one for
// reading, and who had that sleeps again.
func (m *Manager) read(ctx context.Context, l *live, why string) error {
	m.moves.Lock()
	defer m.moves.Unlock()
	if m.placeOf(l) != asleep {
		return nil
	}
	m.mu.Lock()
	free := m.taken(working) < m.Places
	m.mu.Unlock()
	if free && m.Memory() {
		return m.wake(ctx, l, working, why)
	}
	for _, other := range m.all() {
		if m.placeOf(other) != reading {
			continue
		}
		if err := m.sleep(ctx, other, func() bool { return true }); err != nil {
			return err
		}
		if m.placeOf(other) == reading {
			return errFull
		}
	}
	return m.wake(ctx, l, reading, why)
}

// answer says whether an answer may go to a session now, which has to work then. If not, the session waits for a place,
// since the moment that is given.
func (m *Manager) answer(ctx context.Context, l *live, since time.Time) bool {
	m.mu.Lock()
	if l.place == working {
		l.quiet = time.Now()
		m.mu.Unlock()
		return true
	}
	if l.wants.IsZero() || since.Before(l.wants) {
		l.wants = since
	}
	m.mu.Unlock()
	m.give(ctx)
	return m.placeOf(l) == working
}

// greet wakes each thread once after a start of the Inbox, because the Inbox keeps the lists of others in its memory only.
// Its guests take the places that nobody else needs, and each sleeps again as soon as its list was read.
func (m *Manager) greet(ctx context.Context) {
	run := m.hub.Run()
	if run == "" {
		return
	}
	m.moves.Lock()
	defer m.moves.Unlock()
	var all sync.WaitGroup
	defer all.Wait()

	m.mu.Lock()
	// After a restart of the pod the old Inbox can still seem to run for a moment. Who was woken for it begins again.
	another := run != m.hubRun
	if another {
		m.hubRun, m.hubSince, m.met = run, time.Now(), map[*live]bool{}
	}
	var leave []*live
	for l, since := range m.guests {
		read := l.listed.After(since)
		if !another && !read && l.place != asleep && time.Since(since) < 15*time.Second {
			continue
		}
		if !another && !read && l.place == asleep {
			delete(m.met, l) // a person needed its place
		}
		delete(m.guests, l)
		leave = append(leave, l)
		// When somebody needs it now, it stays.
		still := func() bool { return !l.quiet.After(since) && l.wants.IsZero() }
		all.Go(func() {
			if err := m.sleep(ctx, l, still); err != nil {
				log.Printf("%s: %v", l.Name, err)
			}
		})
	}
	m.mu.Unlock()
	all.Wait()

	m.mu.Lock()
	defer m.mu.Unlock()
	free, spare := m.Places-m.taken(working), 1-m.taken(reading)
	for _, l := range m.threads {
		if !l.wants.IsZero() {
			free--
		}
	}
	for _, l := range m.sorted() {
		if !l.Status.Linked || !l.wants.IsZero() || l.place != asleep || m.met[l] || l.listed.After(m.hubSince) || slices.Contains(leave, l) {
			continue
		}
		to := working
		switch {
		case free > 0 && m.Memory():
			free--
		case spare > 0:
			to, spare = reading, 0
		default:
			return
		}
		m.met[l] = true
		all.Go(func() {
			if err := m.wake(ctx, l, to, "the Inbox was started"); err != nil {
				log.Printf("%s does not wake: %v", l.Name, err)
				m.mu.Lock()
				delete(m.met, l)
				m.mu.Unlock()
				return
			}
			m.mu.Lock()
			m.guests[l] = time.Now()
			m.mu.Unlock()
			go m.hub.Poke(l.Status.Port)
		})
	}
}
