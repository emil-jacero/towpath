#!/usr/bin/env python3
"""Shows which addresses Plannotator asks for, in containers without a network.   python3 tests/quiet.py [seconds, 50]

Four run at once: fresh, and with a record that looks a month old; each as Towpath sets it up, and once unlocked. The
unlocked ones must be caught, or the silence of the others would prove nothing. The usage totals leave only 5 to 55
minutes after a start: 3500 seconds show them too. PROGRAM=<file> takes Plannotator from there.
"""
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import CACHE, REPO, VERSIONS, build  # noqa: E402

SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 50
IMAGE = "towpath-test/quiet"
MAKERS = ("plannotator.ai", "api.github.com", "github.com")
# Writes down each address that is asked of the proxy, and each name that is looked up. Lets nothing through.
LISTEN = r"""use IO::Socket::INET; $| = 1; $SIG{CHLD} = 'IGNORE';
if (!fork) { my $u = IO::Socket::INET->new(LocalAddr => '127.0.0.1', LocalPort => 53, Proto => 'udp') or die "53: $!";
  while ($u->recv(my $q, 512)) { my ($n, $i) = ('', 12); while (my $l = ord substr $q, $i, 1) { $n .= substr($q, $i + 1, $l) . '.'; $i += $l + 1 } $n =~ s/\.$//;
    print "name $n\n"; $u->send(substr($q, 0, 2) . "\x81\x83" . substr($q, 4)) } }
my $s = IO::Socket::INET->new(LocalAddr => '127.0.0.1', LocalPort => 18080, Listen => 50, ReuseAddr => 1) or die "18080: $!";
while (my $c = $s->accept) { my $l = <$c>; print "proxy $1\n" if $l =~ m{^\w+ (?:https?://)?([^/:\s]+)};
  print $c "HTTP/1.1 502 Logged\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"; close $c }
"""
INSIDE = r"""cd /try/project; git init -q; echo '# A note' > note.md; perl /try/listen.pl > /try/asked 2>&1 & sleep .5
export HTTP_PROXY=http://127.0.0.1:18080 HTTPS_PROXY=http://127.0.0.1:18080 http_proxy=http://127.0.0.1:18080 https_proxy=http://127.0.0.1:18080 NO_PROXY=localhost,127.0.0.1
plannotator inbox --no-open --no-connect > /try/inbox.log 2>&1 &
sleep 4; echo '{"subject":"a","body":"Hello.","project_path":"/try/project"}' | plannotator inbox call send_message - > /dev/null 2>&1
plannotator annotate note.md > /try/annotate.log 2>&1 & sleep 3
url=$(grep -oE 'http://localhost:[0-9]+' /try/annotate.log | head -n 1)
echo "star $(curl -s --noproxy '*' -X POST -H "Origin: $url" -H 'Content-Type: application/json' -d '{}' "$url/api/star-ask/claim")" > /try/star
sleep $SECONDS_LEFT; plannotator inbox stop > /dev/null 2>&1
"""


def one(old, locked):
    now = datetime.now(timezone.utc)
    with tempfile.TemporaryDirectory(prefix="quiet-", dir=CACHE.resolve()) as folder:
        home = Path(folder)
        for name in ("project", "data/usage", "bin"):
            (home / name).mkdir(parents=True)
        config = {}
        if old:
            month = now - timedelta(days=30)
            (home / "data/ping.json").write_text(json.dumps({"firstWeek": f"{month - timedelta(days=month.weekday()):%F}", "day": f"{now - timedelta(days=1):%F}", "sent": ["inbox"]}))
            (home / f"data/usage/{now - timedelta(days=1):%F}.txt").write_text("@inbox\ninbox.person.used 1\n")
        if locked:
            config["starAsk"] = {"answer": "not-now", "answeredAt": f"{now:%FT%TZ}", "surface": "inbox"}  # what the installer writes
            config["inboxReveals"] = {"personal_agents": {"shownAt": f"{now:%FT%TZ}"}}
        (home / "data/config.json").write_text(json.dumps(config))
        (home / "listen.pl").write_text(LISTEN)
        (home / "managed.json").write_text("{}")
        (home / "bin/gh").write_text('#!/bin/sh\necho "gh $*" >> /try/asked-gh\nprintf "HTTP/2.0 404 Not Found\\n\\n"; exit 1\n')
        (home / "bin/gh").chmod(0o755)
        free = [] if locked else ["-v", f"{home}/managed.json:/etc/plannotator/managed-settings.json:ro", "-e", "NO_ANON_PING=", "-e", "PLANNOTATOR_UPDATE_CHECK=", "-e", "PLANNOTATOR_AUTO_UPDATE="]
        subprocess.run(["docker", "run", "--rm", "--init", "--network", "none", "--dns", "127.0.0.1", "--sysctl", "net.ipv4.ip_unprivileged_port_start=0",
                        "--user", f"{home.stat().st_uid}:{home.stat().st_gid}", "--security-opt", "label=disable", "-v", f"{home}:/try", *free,
                        "-e", "HOME=/try", "-e", "PLANNOTATOR_DATA_DIR=/try/data", "-e", "PLANNOTATOR_BROWSER=none", "-e", f"SECONDS_LEFT={SECONDS}",
                        "-e", "PATH=/try/bin:/opt/plannotator:/usr/bin:/bin", IMAGE, "sh", "-c", INSIDE], check=True, stdout=subprocess.DEVNULL)
        text = lambda name: (home / name).read_text() if (home / name).exists() else ""
        assert "http" in text("inbox.log") and "http" in text("annotate.log"), text("inbox.log") + text("annotate.log")
        asked = sorted({line.split(maxsplit=1)[1] for line in text("asked").splitlines()})
        return asked, sorted(set(text("asked-gh").splitlines())), text("star").strip(), sorted(p.name for p in (home / "data/usage").glob("*"))


if __name__ == "__main__":
    build(IMAGE, "plannotator")
    kinds = [(old, locked) for locked in (True, False) for old in (False, True)]
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda kind: one(*kind), kinds))
    good = True
    for (old, locked), (asked, gh, star, usage) in zip(kinds, results):
        makers = [a for a in asked if a.endswith(MAKERS)]
        fine = not (asked or gh) if locked else bool(makers) and (bool(gh) or not old)
        good &= fine
        print(f"{'ok  ' if fine else 'FAIL'} {'as Towpath sets it up' if locked else 'unlocked, to compare':22}{'a month old' if old else 'fresh':12} {SECONDS} s  "
              f"asked for: {', '.join(asked) or 'nothing'}; GitHub's program: {', '.join(gh) or 'not called'}; {star}; usage: {', '.join(usage) or 'none kept'}")
    subprocess.run(["docker", "rmi", IMAGE], stdout=subprocess.DEVNULL)
    sys.exit(not good)
