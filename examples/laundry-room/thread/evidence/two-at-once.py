"""Two flats say yes to the same offer at the same moment, many times.

Run it in the folder of the project:  python3 ../thread/evidence/two-at-once.py
"""

import sys
import tempfile
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from laundry import bookings, flats, offers
from laundry.store import Refused, connect, prepare

ROUNDS = 200
NOW = datetime(2026, 3, 2, 8, 0)

with tempfile.TemporaryDirectory() as folder:
    path = str(Path(folder, "trial.db"))
    prepare(path)
    db = connect(path)
    for number in (3, 5, 7):
        flats.add(db, number, str(number) * 4)

    def say_yes(flat, offer, gate):
        own = connect(path)
        try:
            gate.wait()
            offers.accept(own, flat, offer, NOW)
            return "yes"
        except Refused as no:
            return no.message
        finally:
            own.close()

    seen, wrong = Counter(), 0
    with ThreadPoolExecutor(2) as pool:
        for _ in range(ROUNDS):
            booking = bookings.book(db, 3, "2026-03-04", "07-10", NOW)
            offer = offers.offer(db, 3, booking, NOW)["id"]
            gate = threading.Barrier(2)
            answers = sorted(pool.map(lambda flat: say_yes(flat, offer, gate), (5, 7)))
            seen[" / ".join(answers)] += 1
            held = [(flat, row["id"]) for flat in (3, 5, 7) for row in bookings.upcoming(db, flat, NOW)]
            wrong += len(held) != 1
            for flat, number in held:
                bookings.cancel(db, flat, number, NOW)
    db.close()

print(f"{ROUNDS} rounds, flats 5 and 7 say yes at the same moment")
for answers, count in seen.items():
    print(f"{count:4}  {answers}")
print(f"{wrong:4}  rounds after which the time had no holder or more than one")
