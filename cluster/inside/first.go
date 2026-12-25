package main

import (
	"errors"
	"os"
	"os/exec"
	"os/signal"
	"syscall"
)

// first is what the first process of the sandbox does: it starts the real program, and clears away every process that ended
// and has nobody else who would. Git alone leaves hundreds in an hour, and each one makes a look at all processes slower.
// It gives back what the program ended with. The program is a process of its own, because Go waits for its own children by
// itself, and the two would take them from each other.
func first(program *exec.Cmd) (int, error) {
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGTERM, syscall.SIGINT)
	if err := program.Start(); err != nil {
		return 1, err
	}
	go func() {
		for s := range stop {
			_ = program.Process.Signal(s)
		}
	}()
	for {
		var how syscall.WaitStatus
		switch pid, err := syscall.Wait4(-1, &how, 0, nil); {
		case errors.Is(err, syscall.EINTR):
		case err != nil:
			return 1, err
		case pid == program.Process.Pid && how.Exited():
			return how.ExitStatus(), nil
		case pid == program.Process.Pid && how.Signaled():
			return 128 + int(how.Signal()), nil
		}
	}
}
