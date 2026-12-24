package main

import (
	"context"
	"time"
)

// Project is what a person wants a session to have in its folder.
type Project struct {
	Name    string
	Account string // of GitHub. Its token goes along with what the session asks there. None: only what is public
	Repos   []Repo
}

type Repo struct {
	Name   string // owner/repo
	Folder string
}

// Thread is what a person asked for, and Status what became of it. Both lie in the cluster, and the manager keeps no list
// of its own.
type Thread struct {
	Name    string
	Project string
	Idea    string
	Model   string
	Began   time.Time
	Closed  bool
	Status  Status
}

type Status struct {
	Sandbox string // its name in Substrate. Never used twice
	Port    int    // where the Inbox of the cluster finds the Inbox of this thread
	Linked  bool   // the Inbox of the cluster knows the one of this thread
	Awake   bool
	State   string // one of the states below
	Since   time.Time
	Step    string // where it failed
	Error   string // with what words
	Title   string // the name that the session gave its thread
	Phase   string
	Notes   []string // what went wrong at the start and did not stop it
}

const (
	WaitsForPlace = "waits-for-a-place"
	Starting      = "starting"
	Works         = "works"
	WaitsForYou   = "waits-for-you"
	AsksToAllow   = "asks-permission"
	Idle          = "idle"
	Failed        = "failed"
	Closed        = "closed"
)

// Store holds projects and threads. In a cluster these are objects of Kubernetes, which anybody with the right may change.
type Store interface {
	Project(ctx context.Context, name string) (Project, bool, error)
	Threads(ctx context.Context) ([]Thread, error)
	SaveStatus(ctx context.Context, thread string, s Status) error
	// Forget lets go of a thread that is being removed and has no sandbox any more.
	Forget(ctx context.Context, thread string) error
	// Tend keeps a project from being removed while a thread of it is open.
	Tend(ctx context.Context) error
}
