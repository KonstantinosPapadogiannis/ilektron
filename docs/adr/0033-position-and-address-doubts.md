# 0033. A wrong pin or a wrong address: a hand-checked list, a note, and no automatic pick for a wrong pin

Status: Accepted. Option A approved 25/12/2026 (decision 3 of Φ5), without the emails to the
operators. Implemented 25/12/2026: the worker in d253b24, the API in 6d9376b.

## Context
Every station comes from its operator with a point and an address, and we republish both as
ΜΥΦΑΗ gives them (CC BY 4.0). The operator is responsible for them:

- AFIR, Regulation (EU) 2023/1804, Article 20, puts the static data, location included, on
  the operator.
- The dataset's page on data.gov.gr says that accuracy is «αποκλειστική ευθύνη του
  αντίστοιχου φορέα».

So a fix belongs in ΜΥΦΑΗ. A pin we moved ourselves would be our guess shown as the
operator's data, and the next static sync would put the old point back
(`design/research/position-doubts.md`).

The checks found 38 candidates, and each one was checked by hand
(`docs/evidence/f5-d3-position-doubts/review.md`):

- **One wrong point.** The point of Kokkonis Mercedes Benz (BLINK) is the point of BLINK's
  Stella Fitness Park charger in Ανάληψη, Crete, to the metre. Its address, and the
  workshop's own site, put it on the Σέρρες–Θεσσαλονίκη road. The pin is 14.74 km from
  Heraklion airport, so it counted among that handover point's stations and was a
  candidate in every rank and plan around it.
- **Three wrong addresses.** On VW Kapageridis, ROLOI CAFEE, ARGOS and G065 AB Melissia
  (DEI Blue) the point is where the station is. The address is an internal label, or the
  town is another one: Athina, Metamorfosi and Chalkida.
- **23 wrong postal codes**, which the API does not serve.
- **11 that are fine.**

The products studied (PlugShare, Zapmap, Chargemap, Open Charge Map) let a check or a
driver propose a correction, and a person decides on it. None moves a pin by itself.

## Options
- **A. A hand-checked list and a note.**
  - A wrong point gets a warning and is never picked automatically.
  - A wrong address gets a softer note and works as usual.
  - Each note lifts by itself once the operator changes the value it was checked against.
  - As proposed, it also had emails to the operators.
- **B. As A, but the wrong point stays in the automatic picks.** Less work, but a handover
  plan in Crete could send a car to a charger that is not there.
- **C. No note, only emails.** Until the operators answer, a driver sees the error with no
  explanation.

Two more were ruled out from the start:
- moving the pin ourselves, for the reasons above;
- a note set by a check without a person. The 60 km check was wrong on five of its eight.

## Decision
Option A, without the emails. The owner will not write to the operators. «Greece» as a town
(26 stations, most of them EV Loader's) is not part of this decision.

**The list.** `config/position_doubts.yaml`, kept by hand. Each entry holds these fields:
- the station's id and its kind: `position` or `address`;
- the name in the feed, the date it was checked, a reason and the evidence;
- the values that were checked, copied exactly from the feed: lat, lon, address and town.

The worker loads the list at startup and refuses to start if it is malformed. An edit
therefore needs `docker restart ilektron-worker-1`.

**Where the doubt lives.** The worker keeps each entry as a row of `data_quality_issues`,
the M13 table, so no migration was needed:
- a position doubt is kind `position_doubt` with severity `warning`;
- an address doubt is kind `address_doubt` with severity `info`.

Both kinds are named once, in `ilektron_db.models.quality`, for the worker and the API.

**When it holds.** After every static sync, whatever its outcome, the worker checks every
entry against the live location. This runs in one transaction, under an advisory lock:
- If all the checked values still match, the doubt is opened, or kept with `last_seen_at`
  moved.
- If one value differs, the open doubt is closed, and the reason is written into its
  details:
  - the point moved more than 1 m (`point_changed`);
  - the address or town changed (`address_changed`), compared after collapsing runs of
    spaces and ignoring case;
  - the station is gone (`location_missing`);
  - the entry was taken off the list (`removed_from_list`).

  The worker also logs a warning asking for the entry to be checked again.
- Changing an entry's kind closes the old doubt and opens the new one.
- A failure never stops the worker.

1 m absorbs the rounding between the list's decimals and the stored point, and is far
narrower than any move that would matter.
Static changes reach `locations` only in `swap_static`, so checking after each static sync
misses nothing.

**What the API does.** It reads only the open rows, through one fragment
(`ilektron_api/doubts.py`).

- `doubt` is on `/stations`, `/stations/{id}` and `/search`: `position`, `address`, or null.
  When a station has both, `position` wins.
- `doubt` is on the rank's options, the handover plan's and the itinerary's stops, where
  only `address` or null can appear.
- **The rank's screen leaves a position doubt out** and counts it in
  `excluded.position_doubt`. That stage sits after `restricted` and before `unreachable`.
  So such a station is counted there only when the car could have charged at it.
  Otherwise it is counted at `incompatible`, `out_of_service` or `restricted`, as
  before, and those counts keep their meaning. It is never sent to OSRM. The same screen
  serves `/stations/rank`, `/handover/plan` and `/itineraries/fit`.
- **The handover points' counts leave a position doubt out.** The pin is not within the
  radius at all.
- **An address doubt changes no count and no ranking.**

Three things are deliberately left unchanged:
- **`/stations/geo` has no doubt field.** The map's pins do not need it, and adding one
  would change the ETag of the whole country's answer.
- **`/stations/summary`, `/networks` and `/status` still count the doubtful station.** It
  exists and its operator runs it; only its pin is wrong.
- **The station list and the search keep it.** A driver looking for it by name or by area
  finds it, with the note.

**The note texts**, approved 25/12/2026:
- position: «Η θέση που δηλώνει ο φορέας δεν ταιριάζει με τη διεύθυνση.» / "The position
  the operator states doesn't match the address.";
- address: «Η διεύθυνση που δηλώνει ο φορέας δεν φαίνεται σωστή.» / "The address the
  operator states doesn't look right."

They live in the mockup's copy until the Φ5 UI is built.

## Consequences
- **No pin is moved and no address rewritten.** The operator's data stays as it is, with
  our note next to it. When the operator fixes it in ΜΥΦΑΗ, the note lifts on the next
  static sync, at most an hour later. The handover points' list can lag up to 60 s more
  (ADR 0015).
- **A note that lifts this way only means the value changed, not that it is right now.**
  The worker's warning asks for the entry to be checked again. Until it is, the entry
  stays in the list and opens nothing.
- **The list is only as complete as the checks that feed it.** A pin 20 to 200 m off, or
  a point and an address wrong in the same way, passes them all. Reports from drivers
  (M14, P2) need a legal check first (DSA).
- **New stations need the same review.** The candidate checks can run in M13 later and
  propose entries, but a person still decides on each one.
- **The directions button of a station with a position doubt still leads to the
  operator's pin.** How the Φ5 page handles that is a UI decision, left for the mockup.
- Evidence: `docs/evidence/f5-d3-position-doubts/` (the hand review, the live before and
  after, the tests and the deliberate breakages).
