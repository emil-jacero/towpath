# How it works: swap a booking

A flat can give a time away or swap it, and the times change hands only after the other flat says yes. Nothing to approve.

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

Here is one case. Flat 3 holds Wednesday 07-10 and asks for the Thursday 16-19 of flat 5 in a swap.

## A flat gives a time, or asks for a swap

Flat 3 names its own time and the time it wants. The offer ends two hours before the earlier of the two, and a swap offer goes to the flat that holds the wanted time.

{{laundry/offers.py:22-28}}

## The flats see the offer

Flat 5 sees the offer with both times and no flat name, and flat 3 sees its own offer the same way. The name of the other flat stays hidden until the yes.

{{laundry/offers.py:134-141}}

## The flat that was asked says yes

Only flat 5 can say yes. The check uses the flat that is signed in, not what the page sends, and the rules are checked again inside the write lock.

{{laundry/offers.py:51-52}}
{{laundry/offers.py:53-58}}

## Both times change hands

Wednesday goes to flat 5 and Thursday goes to flat 3. Each old booking is closed as `moved`, and the new flat gets a booking of its own.

{{laundry/offers.py:60-63}}

## Other offers with these times end

Any other open offer with either time ends in the same step. Nobody can say yes to a time that has a new holder.

{{laundry/bookings.py:58-62}}

## The list of the month

The list counts the Wednesday time once, for flat 5, which holds it now.

{{laundry/bookings.py:106-110 changed}}
