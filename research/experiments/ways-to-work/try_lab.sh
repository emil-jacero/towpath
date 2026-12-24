#!/bin/sh
# Tries lab.py without any agent: three repos, a part from its folder to the merge, and the check of the whole.
set -eu
here=$(cd "$(dirname "$0")" && pwd) T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/ws/parts" "$T/ws/trees" "$T/far"
for n in greeter page bot; do
  cp -r "$here/start/$n" "$T/seed-$n"; git -C "$T/seed-$n" init -q -b main; git -C "$T/seed-$n" add .; git -C "$T/seed-$n" commit -qm start
  git clone -q --bare "$T/seed-$n" "$T/far/$n.git"; git clone -q "$T/far/$n.git" "$T/ws/$n"
done
export LAB="$T" LAB_WAY=1 LAB_FOLDER="$T/ws" LAB_PLANNOTATOR=/bin/false
lab() { python3 -B "$here/lab.py" "$@"; }
work() { cat > "$T/ws/trees/part-$1/$2"; git -C "$T/ws/trees/part-$1" commit -qam "part $1"; lab pr "$1" "part $1"; }
lab tree 1 > /dev/null; ! lab pr 1 early 2> /dev/null
work 1 greeter.py <<'P'
def greeting(language):
    return {"en": "Hello", "sv": "Hej", "de": "Hallo"}.get(language)
P
lab merge 1
lab tree 2 > /dev/null; lab tree 3 > /dev/null
work 2 page.py <<'P'
import os, sys
sys.path.insert(0, os.environ["GREETER"])
import greeter
def render(language="en"):
    return "<html><body>\n" + (greeter.greeting(language) or "") + "\n<p>The club is open on Friday.</p>\n</body></html>"
P
work 3 bot.py <<'P'
import os, sys
sys.path.insert(0, os.environ["GREETER"])
import greeter
LANGUAGES = ["en", "sv", "de"]
def answer(language="en"):
    return (greeter.greeting(language) or "Welcome") + "! The club is open on Friday."
P
! lab check | grep -q "ok   the switch"
lab tree 4 > /dev/null
{ cat "$T/ws/trees/part-4/page.py"; printf 'sys.path.insert(0, os.environ["BOT"])\nimport bot\ndef switch():\n    return "<select>" + "".join(f"<option>{l}</option>" for l in bot.LANGUAGES) + "</select>"\n'; } > "$T/new"; work 4 page.py < "$T/new"
lab test 4; lab merge 2; lab merge 3; lab merge 4; lab check
