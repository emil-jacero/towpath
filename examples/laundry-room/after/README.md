# Laundry room

The booking page for the shared laundry room of an apartment house. Each flat signs in, sees the week and books a time. A flat can give a time away or swap it with a neighbour.

It needs Python 3.11 or later and nothing else.

## Start it

```sh
python3 -m laundry add-flat 3 4711       # flat 3 signs in with the code 4711
python3 -m laundry serve --port 8080
```

The data is in `laundry.db`. Every command takes `--db` with another file. `serve --host 0.0.0.0` opens the page to the network of the house.

## Try it by hand

`demo` fills a new database with the flats 1 to 8. The code of flat 3 is 3333, and so on. A few times are booked already.

```sh
python3 -m laundry demo --db trial.db --now 2026-03-02T08:00
python3 -m laundry serve --db trial.db --now 2026-03-02T08:00
```

`--now` pretends that it is this moment, and the clock stands still there. Leave it out to use the real clock. To let time pass in a trial, stop the server and start it again with a later moment. The database keeps everything, the sessions too.

To be two flats at once, open the page in two browsers, or in a normal and a private window.

## Try it from a script

The page uses these addresses, and a script can use them too. Bodies and answers are JSON. A refused request gets a status of 400 or more, and `error` says why.

| Address | What it does |
| --- | --- |
| `POST /api/sign-in` | `{"flat": 3, "code": "3333"}`. The answer sets a cookie |
| `POST /api/sign-out` | Ends the session |
| `GET /api/mine` | The flat, and its upcoming times with their numbers |
| `GET /api/week?from=2026-03-02` | Seven days. Each time is `free`, `yours`, `taken`, `past`, or `later` when it is too far ahead to book |
| `POST /api/bookings` | `{"day": "2026-03-04", "slot": "07-10"}` books a time |
| `POST /api/bookings/<number>/cancel` | Cancels a time of your own that has not started |
| `GET /api/offers` | `mine`: your open offers. `to_me`: those that you can accept. `answers`: what became of yours, until it is marked as seen. In each, `offered` is the time of the flat that made the offer, and `wanted` the one that it asks for |
| `POST /api/offers` | `{"booking": 1, "to": 5}` gives a time to flat 5, and `"to": "house"` offers it to everybody. `{"booking": 1, "swap_for": {"day": "2026-03-04", "slot": "10-13"}}` asks for a swap |
| `POST /api/offers/<number>/<word>` | The word is `accept`, `decline` or `take-back` |
| `POST /api/offers/seen` | `{"offers": [1, 2]}` marks answers as seen |

```sh
curl -s -c flat5 -d '{"flat": 5, "code": "5555"}' localhost:8080/api/sign-in
curl -s -b flat5 localhost:8080/api/mine
curl -s -b flat5 -d '{"day": "2026-03-04", "slot": "07-10"}' localhost:8080/api/bookings
```

## The list of the month

```sh
python3 -m laundry month 2026-03
```

It prints how many times each flat held in that month. Jonas splits the costs with it.

## Run the tests

```sh
python3 -m unittest
```

They take a few seconds. They use their own databases and a free port.

## Where things are

| File | What it holds |
| --- | --- |
| `laundry/bookings.py` | The bookings, and the rules of the house |
| `laundry/offers.py` | The offers, and the rules for giving away and swapping |
| `laundry/flats.py` | The flats, and how they sign in |
| `laundry/times.py` | The times of a day |
| `laundry/store.py` | The database |
| `laundry/server.py` | The web server |
| `laundry/page.html` | The page |
| `laundry/__main__.py` | The commands |
| `docs/decisions.md` | What was decided earlier, and why |
| `docs/words.md` | The words that the project uses |
