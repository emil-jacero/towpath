# Risks: swap a booking

A flat can now give a time away or swap it with a neighbour. A fault would hurt in five places. The worst comes first.

```mermaid
flowchart TD
  ask["A flat gives a time, or asks for a swap<br/>NEW"]
  see["The flats see the offer<br/>CRITICAL"]
  yes["The flat that was asked says yes<br/>CRITICAL"]
  both["Both times change hands, or none<br/>CRITICAL"]
  ends["Other offers with these times end<br/>NEW"]
  month["The list of the month<br/>CHANGED"]
  ask --> see --> yes --> both --> ends
  both --> month
  classDef new fill:#14361f,stroke:#4ade80,color:#ffffff
  classDef changed fill:#3d2e0a,stroke:#fbbf24,color:#ffffff
  classDef critical fill:#451515,stroke:#f87171,color:#ffffff
  class ask,ends new
  class month changed
  class see,yes,both critical
```

**CRITICAL:** a fault there would hurt. **CHANGED:** it was there before. **NEW:** it was not.

## 1. One of the two times changes hands, and the other does not

A flat could lose its time and get nothing back. The two moves run in one transaction, so a failure of the second one should roll the first back.

**Proof:** No test. `test_a_yes_swaps_both_times` checks only the case that works. I tried it with a script that makes the second move fail. Both flats kept their own times, and the offer stayed open.

{{laundry/offers.py:59-63}}

## 2. Two flats both get the same time

Two flats say yes to the same offer at the same moment. The write lock lets only one of them through, and the unique index on bookings stops a second holder of the same time.

**Proof:** `test_two_flats_at_once_get_one_offer` in `tests/test_server.py` is a weak proof: it notices a missing lock only in some runs, 9 of 30 in the build and 11 of 30 in a second look. The trial `evidence/two-at-once.py` runs it 200 times, and each time one flat gets the time and the other is refused.

{{laundry/offers.py:49-50}}
{{laundry/store.py:24-25}}

## 3. A swap names the other flat before the yes

Each flat would see whom it is swapping with, and decision 3 of the project would be broken.

**Proof:** `test_a_swap_names_no_flat_before_the_yes` in `tests/test_server.py` checks the exact keys of a swap offer as the offering flat and the asked flat see it. It fails as soon as a flat is named.

{{laundry/offers.py:134-141}}

## 4. The list of the month counts a time twice

Jonas splits the water and power by the count. A time that changed hands would be charged to both flats.

**Proof:** `test_a_time_that_changes_hands_counts_once_in_the_month` in `tests/test_offers.py` fails as soon as the closed row is counted again.

{{laundry/bookings.py:106-110 changed}}

## 5. The page words an offer the wrong way round

The page says which time a flat gives and which it gets. Said the wrong way round, a flat would say yes to a swap it did not mean. Verify found this once, and it was repaired by reading only.

**Proof:** No test. Not tried.

{{laundry/page.html:132-138}}
