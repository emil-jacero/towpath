package main

import (
	"os"
	"os/exec"
	"strings"
	"syscall"
	"testing"
)

// The test starts itself anew as a process that gets the orphans of all below it, as the first one of a sandbox does.
func TestFirstClearsAwayWhatEnded(t *testing.T) {
	const orphans = `i=0; while [ $i -lt 30 ]; do (true &); i=$((i+1)); done; sleep 1
for s in /proc/[0-9]*/status; do cat $s 2>/dev/null; done | awk -v me=$PPID '/^State:/ {z = $2} /^PPid:/ && $2 == me && z == "Z" {n++} END {print n+0}'
exit 7`
	if os.Getenv("AS_FIRST") != "" {
		if _, _, e := syscall.RawSyscall6(syscall.SYS_PRCTL, 36 /* PR_SET_CHILD_SUBREAPER */, 1, 0, 0, 0, 0); e != 0 {
			os.Exit(99)
		}
		program := exec.Command("sh", "-c", orphans)
		program.Stdout = os.Stdout
		if os.Getenv("AS_FIRST") == "lazy" { // as it was: nobody waits for the orphans
			_ = program.Run()
			os.Exit(program.ProcessState.ExitCode())
		}
		code, _ := first(program)
		os.Exit(code)
	}
	for how, left := range map[string]bool{"lazy": true, "first": false} {
		c := exec.Command("/proc/self/exe", "-test.run=^TestFirstClearsAwayWhatEnded$")
		c.Env = append(os.Environ(), "AS_FIRST="+how)
		out, _ := c.Output()
		if got := strings.TrimSpace(string(out)); (got != "0") != left || c.ProcessState.ExitCode() != 7 {
			t.Errorf("%s: %q dead processes left, wanted some: %t, and it ended with %d", how, got, left, c.ProcessState.ExitCode())
		}
	}
}
