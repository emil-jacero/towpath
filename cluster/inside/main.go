// Command inside is the one program that a sandbox shows to the manager. It starts the session of one thread, says what
// the session is doing, and passes requests on to the Inbox of the sandbox.
//
//	inside serve            what the sandbox runs
//	inside hook             what Claude Code calls on its events, with the event on standard input
//
// It gets no token: the sandbox holds placeholders, and the gateway of the cluster puts the real ones in.
package main

import (
	"log"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
)

func main() {
	home, err := os.UserHomeDir()
	if err != nil {
		log.Fatal(err)
	}
	state := stateFile(filepath.Join(home, ".inside", "state.json"))
	switch {
	case len(os.Args) == 2 && os.Args[1] == "hook":
		// A hook that fails would show up in the session, and nothing there can help it.
		if err := state.event(os.Stdin); err != nil {
			log.Print("inside hook: ", err)
		}
	case len(os.Args) == 2 && os.Args[1] == "serve" && os.Getpid() == 1:
		again := exec.Command("/proc/self/exe", "serve")
		again.Stdin, again.Stdout, again.Stderr = os.Stdin, os.Stdout, os.Stderr
		code, err := first(again)
		if err != nil {
			log.Print(err)
		}
		os.Exit(code)
	case len(os.Args) == 2 && os.Args[1] == "serve":
		s := &server{home: home, state: state, run: command, terminal: newTerminal(), api: "https://api.github.com", raw: "https://raw.githubusercontent.com", proc: "/proc"}
		log.Fatal(http.ListenAndServe(env("INSIDE_LISTEN", ":80"), s.routes()))
	default:
		log.Fatal("usage: inside serve | hook")
	}
}

func env(name, fallback string) string {
	if v := os.Getenv(name); v != "" {
		return v
	}
	return fallback
}
