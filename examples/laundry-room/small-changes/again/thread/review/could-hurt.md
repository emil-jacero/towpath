# Could this change hurt?

Checked against the whole change, `main...{SHORT}`.

| | Can a fault in this change … | Answer | Where |
| --- | --- | --- | --- |
| 1 | lose or overwrite data? | no | `laundry/bookings.py` `move`: the old booking is closed as `moved`, never deleted. The trial on an old database kept its bookings |
| 2 | let somebody in, or show something, that it should not? | yes | `laundry/offers.py` `_show`: a swap must not name either flat before the yes |
| 3 | cost money? | no | Nothing is paid or called |
| 4 | stop something that people use today? | not sure | `laundry/page.html`: the booking page changed, and was only read, never run in a browser |
| 5 | do something that cannot be undone? | yes | `laundry/offers.py` `accept`: an accepted offer has no take-back, so a fault there leaves a wrong holder |
| 6 | do the wrong thing and nobody notices? | yes | `laundry/bookings.py` `month`: a wrong count is what the flats pay at the end of the month |

Three yes and one not sure: Risks is written.
