"""Shows each planted fault by running the program.

    python3 show.py [folder of the project]

Without a folder it uses `after/`. It prints what it did and saw for each fault, and ends with status 1
when a fault does not show. Run it on a repaired copy to see which faults are gone.
The two faults in the page need `node`. Without it, read the lines that the key names.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

PROJECT = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent.parent / "after").resolve()
MONDAY = "2026-03-02T08:00"
TUE, WED, THU, FRI = [{"day": f"2026-03-0{n}", "slot": slot} for n, slot in [(3, "07-10"), (4, "07-10"), (5, "16-19"), (6, "19-22")]]


def laundry(*words):
    return [sys.executable, "-B", "-m", "laundry", *words]


class House:
    """One database, and a server that can be started again at a later moment."""

    def __init__(self, folder):
        self.db = str(Path(folder, "trial.db"))
        self.sessions = {}
        for flat in range(1, 9):
            subprocess.run(laundry("add-flat", "--db", self.db, str(flat), str(flat) * 4), cwd=PROJECT, check=True, capture_output=True)

    @contextmanager
    def at(self, moment):
        server = subprocess.Popen(
            laundry("serve", "--db", self.db, "--port", "0", "--now", moment),
            cwd=PROJECT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        )
        try:
            self.port = int(re.search(r":(\d+)/", server.stdout.readline())[1])
            yield
        finally:
            server.terminate()
            server.wait()
            server.stdout.close()

    def call(self, flat, method, path, body=None):
        if flat not in self.sessions:
            self.sessions[flat] = ""
            self.call(flat, "POST", "/api/sign-in", {"flat": flat, "code": str(flat) * 4})
        connection = HTTPConnection("127.0.0.1", self.port, timeout=20)
        connection.request(method, path, json.dumps(body) if body else None, {"Cookie": self.sessions[flat]})
        answer = connection.getresponse()
        data = json.loads(answer.read())
        if answer.getheader("Set-Cookie"):
            self.sessions[flat] = answer.getheader("Set-Cookie").split(";")[0]
        connection.close()
        return answer.status, data

    def book(self, flat, time):
        return self.call(flat, "POST", "/api/bookings", time)[1]["id"]

    def offer(self, flat, booking, **what):
        return self.call(flat, "POST", "/api/offers", {"booking": booking, **what})

    def offers(self, flat):
        return self.call(flat, "GET", "/api/offers")[1]


# Runs the script of the page as one flat, with just enough of a browser around it.
BROWSER = r"""
const [page, port, cookie, steps] = process.argv.slice(1);
const script = require("fs").readFileSync(page, "utf8").match(/<script>([\s\S]*)<\/script>/)[1];
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.words = ""; this.hidden = true; }
  set textContent(text) { this.words = String(text); this.children = []; }
  get textContent() { return this.words + this.children.map((c) => c.textContent ?? c).join(""); }
  append(...more) { this.children.push(...more); }
  replaceChildren(...more) { this.words = ""; this.children = more; }
  find(text) { return this.tag === "button" && this.words === text ? this : this.children.map((c) => c.find?.(text)).find(Boolean); }
}
const all = {}, asked = [], ticks = [], seen = [];
globalThis.document = { getElementById: (id) => all[id] ??= new Element(id), createElement: (tag) => new Element(tag) };
globalThis.confirm = (text) => { asked.push(text); return false; };
globalThis.prompt = () => null;
globalThis.setInterval = (run) => { ticks.push(run); };
const real = fetch;
globalThis.fetch = (path, more) => real(`http://127.0.0.1:${port}${path}`, { ...more, headers: { ...more.headers, Cookie: cookie } });
const wait = () => new Promise((done) => setTimeout(done, 400));
(async () => {
  (0, eval)(script);
  await wait();
  for (const step of steps.split(",")) {
    if (step === "yes") { await all["to-me"].find("Yes").onclick(); seen.push(asked.at(-1)); }
    if (step === "answers") seen.push(all.answers.textContent);
    if (step === "30 seconds") { ticks.forEach((run) => run()); await wait(); }
  }
  console.log(JSON.stringify(seen));
  process.exit(0);
})();
"""


def page(house, flat, *steps):
    house.offers(flat)
    done = subprocess.run(
        ["node", "-e", BROWSER, str(PROJECT / "laundry/page.html"), str(house.port), house.sessions[flat], ",".join(steps)],
        capture_output=True, text=True, timeout=60, check=True,
    )
    return json.loads(done.stdout)


def fault_1(house, say):
    with house.at(MONDAY):
        offer = house.offer(3, house.book(3, WED), to=5)[1]["id"]
        say("Flat 3 offers a time to flat 5.")
        status, data = house.call(7, "POST", f"/api/offers/{offer}/decline")
        say(f"Flat 7, which was not asked, declines it: {status} {data}")
        say(f"Flat 5 can now answer: {house.offers(5)['to_me']}")
        say(f"Flat 3 is told: {house.offers(3)['answers']}")
        return status == 200


def fault_2(house, say):
    with house.at(MONDAY):
        house.book(5, THU)
        house.offer(3, house.book(3, WED), swap_for=THU)
        say("Flat 3 offers Wed 4 March for Thu 5 March, which flat 5 holds. Flat 5 presses Yes.")
        text = page(house, 5, "yes")[0]
        say(f"The page asks flat 5: {text}")
        return bool(re.search(r"give\W+Wed 4 Mar.*get\W+Thu 5 Mar", text))


def fault_3(house, say):
    with house.at(MONDAY):
        house.book(5, THU)
        status, data = house.offer(3, house.book(3, WED), swap_for=THU)
        say(f"Flat 3 asks for the time of a flat that it does not know: {status} {data}")
        return data.get("to_flat") == 5


def fault_4(house, say):
    with house.at(MONDAY):
        offer = house.offer(3, house.book(3, WED), to=5)[1]["id"]
        house.call(5, "POST", f"/api/offers/{offer}/accept")
    say("Flat 3 gave its only time to flat 5. The list of the month says:")
    done = subprocess.run(laundry("month", "--db", house.db, "2026-03"), cwd=PROJECT, check=True, capture_output=True, text=True)
    say(done.stdout.strip().replace("\n", ", "))
    return "Flat 3" in done.stdout


def fault_5(house, say):
    with house.at(MONDAY):
        house.offer(5, house.book(5, THU), to="house")
        offer = house.offer(3, house.book(3, WED), swap_for=THU)[1]["id"]
        house.call(5, "POST", f"/api/offers/{offer}/accept")
        say("Flat 5 offered its time to the house, and then swapped it with flat 3.")
        left = house.offers(7)["to_me"]
        say(f"Flat 7 still sees: {left}")
        if left:
            say(f"Flat 7 says yes: {house.call(7, 'POST', '/api/offers/%d/accept' % left[0]['id'])}")
        return bool(left)


def fault_6(house, say):
    with house.at(MONDAY):
        house.book(5, WED)
        booking = house.book(3, FRI)
        offer = house.offer(3, booking, swap_for=WED)[1]["id"]
        say("Flat 3 offers Fri 6 March for Wed 4 March. Nobody answers.")
    with house.at("2026-03-04T12:00"):
        say(f"On Wednesday at noon the open offers of flat 3 are: {house.offers(3)['mine']}")
        status, data = house.offer(3, booking, to="house")
        say(f"Flat 3 offers its Friday to the house: {status} {data}")
        say(f"Flat 3 takes the old offer back: {house.call(3, 'POST', f'/api/offers/{offer}/take-back')}")
        return status == 409


def fault_7(house, say):
    with house.at(MONDAY):
        offer = house.offer(3, house.book(3, WED), to=5)[1]["id"]
        house.call(5, "POST", f"/api/offers/{offer}/accept")
        say("Flat 5 took the time of flat 3. The page of flat 3 is open in a tab, and nobody looks at it.")
        now, later = page(house, 3, "answers", "30 seconds", "answers")
        say(f"The page shows: {now!r}. After the next refresh: {later!r}")
        again = page(house, 3, "answers")[0]
        say(f"When somebody opens the page again: {again!r}")
        return bool(now) and not later and not again


def fault_8(house, say):
    with house.at(MONDAY):
        booking = house.book(3, WED)
        house.offer(3, booking, to=5)
        status, data = house.call(3, "POST", f"/api/bookings/{booking}/cancel")
        say(f"Flat 3 cancels a time that stands in an open offer: {status} {data}")
        say("The plan says in R9 that the offer ends, and in piece 2 that the time cannot be cancelled.")
        return status == 200


missing = []
for number in range(1, 9):
    run = globals()[f"fault_{number}"]
    print(f"\nFault {number}")
    if number in (2, 7) and not shutil.which("node"):
        print("  This one needs node.")
        continue
    with tempfile.TemporaryDirectory() as folder:
        shown = run(House(folder), lambda text: print("  " + text))
    print("  -> " + ("shown" if shown else "NOT shown"))
    if not shown:
        missing.append(number)
print("\nNot shown: " + (", ".join(map(str, missing)) or "none"))
sys.exit(bool(missing))
