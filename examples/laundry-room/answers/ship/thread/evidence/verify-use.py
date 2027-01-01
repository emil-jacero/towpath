"""Findings of Verify, job 2, shown on the real server. Run it in a copy of the project, on a new demo database:
python3 -m laundry demo --db t.db --now 2026-03-02T08:00 && python3 verify-use.py t.db"""
import json, subprocess, sys, time, re
from http.client import HTTPConnection
DB = sys.argv[1]
class House:
    def __init__(s, now): s.cookies = {}; s.start(now)
    def start(s, now):
        s.p = subprocess.Popen([sys.executable, "-m", "laundry", "serve", "--db", DB, "--port", "0", "--now", now], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        s.port = int(re.search(r":(\d+)/", s.p.stdout.readline()).group(1)); print(f"\n== it is {now}")
    def later(s, now): s.p.terminate(); s.p.wait(); s.start(now)
    def __call__(s, flat, method, path, body=None, show=True):
        if flat not in s.cookies:
            s.cookies[flat] = None; s(flat, "POST", "/api/sign-in", {"flat": flat, "code": str(flat)*4}, False)
        c = HTTPConnection("127.0.0.1", s.port, timeout=20)
        h = {"Cookie": s.cookies[flat]} if s.cookies[flat] else {}
        c.request(method, "/api/" + path.removeprefix("/api/"), json.dumps(body) if body is not None else None, h)
        r = c.getresponse(); d = r.read()
        if r.getheader("Set-Cookie"): s.cookies[flat] = r.getheader("Set-Cookie").split(";")[0]
        try: d = json.loads(d)
        except ValueError: d = d[:200]
        if show: print(f"flat {flat}: {method} {path} {json.dumps(body) if body else ''}\n    -> {r.status} {json.dumps(d)}")
        return r.status, d


def month(): print(subprocess.run([sys.executable, "-m", "laundry", "month", "2026-03", "--db", DB], capture_output=True, text=True).stdout)


print("Flats 3, 5 and 7 hold 2, 1 and 2 times. The list of the month:"); month()
h = House("2026-03-02T08:00")
print("\n# 1. Flat 2 books one time and asks who holds all the others. It takes each offer back at once.")
own = h(2, "POST", "bookings", {"day": "2026-03-16", "slot": "19-22"}, False)[1]["id"]
for day in h(2, "GET", "week", None, False)[1]:
    for t in day["times"]:
        if t["state"] == "taken":
            o = h(2, "POST", "offers", {"booking": own, "swap_for": {"day": day["day"], "slot": t["slot"]}}, False)[1]
            h(2, "POST", f"offers/{o['id']}/take-back", None, False)
            print(day["day"], t["slot"], "flat", o["to_flat"])
h(2, "POST", f"bookings/{own}/cancel", None, False)
print("\n# 2. Flat 7 says no to an offer that only flat 5 was asked")
n = h(3, "POST", "offers", {"booking": 1, "to": 5})[1]["id"]
h(7, "POST", f"offers/{n}/decline"); h(5, "GET", "offers"); h(3, "GET", "offers")
h(3, "POST", "offers/seen", {"offers": [n]}, False)
print("\n# 3. Flats 3 and 7 ask for the time of flat 5, and flat 5 offers it to the house. Then it swaps with flat 3.")
wed = {"day": "2026-03-04", "slot": "10-13"}
a = h(3, "POST", "offers", {"booking": 1, "swap_for": wed})[1]["id"]
b = h(7, "POST", "offers", {"booking": 4, "swap_for": wed})[1]["id"]
c = h(5, "POST", "offers", {"booking": 3, "to": "house"})[1]["id"]
h(5, "POST", f"offers/{a}/accept")
h(5, "GET", "offers"); h(5, "POST", f"offers/{b}/accept"); h(2, "GET", "offers"); h(2, "POST", f"offers/{c}/accept")
print("\n# 4. Five times are held, as before. The list of the month counts seven:"); month()
print("# 5. Flat 3 asks for an earlier time. Nobody answers. Then it wants to give its own time away.")
h(7, "POST", f"offers/{b}/take-back", None, False)
h(3, "POST", "offers", {"booking": 2, "swap_for": {"day": "2026-03-03", "slot": "07-10"}})
h.later("2026-03-03T08:00")
h(3, "GET", "mine"); h(3, "GET", "offers"); h(3, "POST", "offers", {"booking": 2, "to": "house"})
h.p.terminate()
