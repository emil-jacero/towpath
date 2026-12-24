// Towpath in a cluster that has Substrate: a page and an Inbox in one pod, and each thread as a session of Claude Code in
// a sandbox of its own.
//   module.cue      the settings
//   components.cue  the objects of Kubernetes
//   sandbox.cue     what a sandbox is made of, and what it may reach. The manager hands both to Substrate
//   crds.cue        the two kinds of objects that a person writes: projects and threads
package towpath

import (
	id "jacero.se/modules/towpath/identity"
	m "opmodel.dev/core@v1"
)

m.#Module

metadata: {
	name:        "towpath"
	modulePath:  id.ModulePath
	version:     id.Version
	description: "Towpath: threads of work with Claude Code in sandboxes of Substrate, started, read and answered on a page"
}

#config: {
	images: {
		// The page, the manager and the Inbox.
		pod!: string
		// What a session runs in.
		sandbox!: string
	}

	// Who may use the page. One of the two has to be said:
	// the login at Tailscale of the one person whom it answers,
	owner?: string & =~"."
	// or everybody who reaches the pod's loopback. Only for a cluster on your own computer.
	open: bool | *false
	if !open {
		owner!: string
	}

	// How many sessions work at once. One more place is for reading, and one worker stays empty, so that a question opens
	// without waiting until the one before it sleeps.
	places: int & >=1 | *3

	// How many MiB of memory each session may take, 256 of them for the sandbox itself.
	memory: int & >=2048 | *3072

	// How long a session does nothing before it sleeps.
	idle: string & =~"^[0-9]+[smh]$" | *"5m"

	// Where the person finds the Inbox, as an address for a browser.
	inboxURL: string | *""

	storage: {
		size: string | *"10Gi"
		// Without it, the one that the cluster takes by itself.
		class?: string
	}

	substrate: {
		// The version of Substrate in the cluster. The workers are taken from it.
		version: string | *"v1.1.0"

		// The gateway of Substrate reaches everything by itself, also what is inside the cluster, and a sandbox reaches what
		// the gateway does. This rule leaves it DNS, what it needs of Substrate, and public addresses. It holds for all who
		// use this Substrate. Switch it off only when another rule does the same.
		wall: bool | *true

		// Public addresses that a sandbox shall not reach either, such as those of the server itself.
		notReached: [...string]
	}

	// What stands on the page about the versions.
	about: string | *"Substrate \(substrate.version)"
}

debugValues: {
	images: {
		pod:     "registry.example.com/towpath-pod:1"
		sandbox: "registry.example.com/towpath-sandbox:1"
	}
	owner:    "ann@example.com"
	open:     false
	places:   2
	memory:   3072
	idle:     "5m"
	inboxURL: "https://towpath.example.ts.net:8443"
	storage: {
		size:  "10Gi"
		class: "fast"
	}
	substrate: {
		version: "v1.1.0"
		wall:    true
		notReached: ["192.0.2.10/32"]
	}
	about: "Substrate v1.1.0"
}
