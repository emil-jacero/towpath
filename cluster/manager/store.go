package main

import (
	"context"
	"time"
)

// Project is what a person wants a session to have in its folder.
type Project struct {
	Name    string
	Version string // of what a person wrote in it. Another one: somebody changed it since
	Account string // of GitHub. Its token goes along with what the session asks there. None: only what is public
	Repos   []Repo
	Checked Checked
	Leaves  string // it was removed, and this is what it still waits for
}

// Checked is what GitHub said of the repos of a project.
type Checked struct {
	Version string // of the project that was looked at
	At      time.Time
	Repos   []CheckedRepo
	Error   string // why nothing could be found out
}

// CheckedRepo is one line of `POST /check` in a sandbox.
type CheckedRepo struct {
	Name    string `json:"name"`
	Clone   bool   `json:"clone"`
	Push    bool   `json:"push"`
	Branch  string `json:"branch,omitempty"`
	Guarded string `json:"guarded,omitempty"`
	Setup   string `json:"setup,omitempty"`
	Error   string `json:"error,omitempty"`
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

	Questions int    // how many conversations wait for the person
	Talk      string // the conversation of the Inbox to open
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
	Projects(ctx context.Context) ([]Project, error)
	Threads(ctx context.Context) ([]Thread, error)
	SaveStatus(ctx context.Context, thread string, s Status) error
	// Forget lets go of a thread that is being removed and has no sandbox any more.
	Forget(ctx context.Context, thread string) error
	// Tend keeps a project from being removed while a thread of it is open.
	Tend(ctx context.Context) error
	SaveChecked(ctx context.Context, project string, c Checked) error

	// What a person does on the page. The store may refuse it, with words for them.

	// SaveProject makes a project when it has no version. Else it changes that version, or gives a Newer.
	SaveProject(ctx context.Context, p Project) error
	RemoveProject(ctx context.Context, name string) error
	AddThread(ctx context.Context, t Thread) error
	CloseThread(ctx context.Context, name string) error
}

// Refused holds words for the person: what they asked for cannot be.
type Refused string

func (r Refused) Error() string { return string(r) }

// Newer says that a project was changed since the person began to, and holds what stands there now.
type Newer struct{ Project }

func (Newer) Error() string {
	return "this project was changed meanwhile, on another page or in the cluster"
}
