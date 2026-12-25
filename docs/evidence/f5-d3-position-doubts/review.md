# Decision 3: the 38 candidates, checked one by one (25/12/2026)

The research (`design/research/position-doubts.md`) found three stations whose point and
address disagree, and a scan of the whole dataset found 35 more whose postal area is unlike
every neighbour's. The owner approved option A on 25/12/2026: a hand-checked list, a warning
on a wrong point, a softer note on a wrong address, no emails to the operators. Before the
list is written, every candidate was checked by hand, so that the list is complete.

## The files

| File | What |
|---|---|
| `candidates.sql` | The three checks on the dev database (active stations, not tests). `far`: the 8 stations of the 60 km check in `docs/evidence/f5-t1/positions.log`. `same`: another station within 5 m whose postal area (first two digits) differs. `postal`: postal area unlike every neighbour within 8 km, with at least 3 neighbours |
| `candidates.jsonl` | Its output, 38 stations |
| `reverse.py` | One Nominatim reverse lookup per station, at most one a second, with a generic User-Agent and nothing else sent but the point |
| `reverse.jsonl` | The 38 stations with what OpenStreetMap has at their point (© OpenStreetMap contributors, ODbL) |

Rerun, from the repo root:

```sh
d=docs/evidence/f5-d3-position-doubts
docker exec -i ilektron-db-1 psql -U ilektron -d ilektron -At < $d/candidates.sql > $d/candidates.jsonl
python3 -I $d/reverse.py < $d/candidates.jsonl > $d/reverse.jsonl
```

## How each one was judged

A driver reads the station's name, its address and its town; the postal code is not served
by the API and appears nowhere. So the two questions were:

- **The point.** Does it fall where the address says? A point far from the place the
  address names, on a place the address does not name, is a wrong point.
- **What the driver reads.** Does the address, with its town, send the driver to a
  different town, one nobody would use for this place? Then the address is wrong. A town
  given as the wider area (Σποράδες, Χαλκιδική), the nearest town on the same road, or the
  neighbouring regional unit a few kilometres away is not.

A wrong postal code alone is written down but not flagged: no driver sees it. Where
OpenStreetMap's object at the point is the charger itself (the «osm» column names it), its
postcode may have been copied from the same feed, so agreeing with it proves little.

## The verdicts

**Flagged: 4.**

| Station | Operator | The feed says | The point is on | Flag |
|---|---|---|---|---|
| Kokkonis Mercedes Benz | BLINK | «6ο χιλιόμετρο Σερρών-Θεσσαλονίκης, Σερρών», Λευκώνας, 62100 | Ανάληψη, Δήμος Χερσονήσου, Crete: OSM's «Blink - Stella Fitness Park», the point of station Stella Fitness Park to the metre. The workshop is at the 5th km Σέρρες–Θεσσαλονίκη (its own site) | point |
| VW Kapageridis | DEI Blue | «ΔΕΗ blue - ΔΕΘ (private)», Athina, 15351 | Πατρών, Κόρινθος 201 31, where the dealership is (its own site: Πατρών 160, Κόρινθος) | address |
| ROLOI CAFEE, ARGOS | DEI Blue | «Stock ABB - Test», Metamorfosi, 14452 | Κορίνθου–Άργους, Άργος 212 31, as the name says | address |
| G065 AB Melissia | DEI Blue | «AB  Melissia», Chalkida, 34100 | Μελίσσια, Δήμος Πεντέλης 151 27, as the name says | address |

**Postal code wrong, nothing a driver reads is wrong: 23.** OSM's postcode at the point
differs, and so does every neighbour's postal area. Not flagged.

| Station | Operator | Feed | OSM at the point | Note on the town |
|---|---|---|---|---|
| Kosmoplus Market Xanthi | BLINK | 69133 | 671 00, Ξάνθη | |
| Gioldasis Bakery | BLINK | 48200 | 471 00, Άρτα | Town «Φιλιππιάδα», the next town up the Άρτα–Ιωάννινα road; the address names the 9th km of that road |
| B26 Sklavenitis Agios Dimitrios | DEI Blue | 14452 | 172 36, Άγιος Δημήτριος | |
| Eco Beach and magic garden Hotel, Rodos | DEI Blue | 19007 | 851 09, Ρόδος | |
| elin Avranas - Sifnos | DEI Blue | 28436 | 840 03, Σίφνος | |
| elin Italmetano - Ioannina | DEI Blue | 42200 | 455 00, Κατσικάς, Δήμος Ιωαννιτών | |
| elin Stathmoi - Irakleio | DEI Blue | 14564 | 712 01, Ηράκλειο | |
| GIOLDASIS ARTOPOIEIMATA, ARTA | DEI Blue | 45500 | 471 00, Άρτα | Same point as Gioldasis Bakery; both give the same road |
| Paidiki Chara - Ntrafi | DEI Blue | 10909 | 153 49, Ντράφι | |
| Parking Akrotiri Station, Chania | DEI Blue | 43150 | 735 00, Δήμος Χανίων | |
| EKO Kalypso R200 - Kremasti Rodos | EKO Charge&Go | 18198 | 851 04, Κρεμαστή | |
| EKO Kalypso R282 - Corfu | EKO Charge&Go | 46100 | 491 00, Κέρκυρα | |
| AVIN Πάργα | ERMIS | 46030 | 480 60, Μόρφι | Town «ΠΑΡΓΑ», the nearest town; the address names the Μόρφη–Ανθούσα road |
| CASTELLO BOUTIQUE RESORT & SPA | ERMIS | 71304 | 721 00, Σίσι, Δήμος Αγίου Νικολάου | Address «ΣΙΣΙ» is right; town «ΗΡΑΚΛΕΙΟ» is the regional unit that starts a few km west |
| Masoutis - Katerini | ERMIS | 61100 | 601 34, Περίσταση, by Κατερίνη | |
| Masoutis - Ηρακλείτσα | ERMIS | 63044 | 640 07, Νέα Ηρακλείτσα | Also in the 60 km check, because of the postal code |
| Montiva GuestHouse | ERMIS | 63100 | 361 00, Δήμος Καρπενησίου | |
| Olympion Sunset Hotel | ERMIS | 54626 | 630 77, Σκάλα Φούρκας | Town «ΧΑΛΚΙΔΙΚΗ», the wider area |
| PASIONIKOS PARKING | ERMIS | 68100 | 351 31, Λαμία | |
| Hotel Alkyon | EV Loader | 24270 | 370 02, Σκιάθος | Town «Sporades», the wider area; also in the 60 km check |
| Livanates Marina | EVZIIIN | 84005 | 350 07, Λιβανάτες | |
| Metropolitan Expo - Airport Athens | Fortisis | 10675 | 190 04, Σπάτα | |
| Chargespot - Autoline | Protergia | 11851 | 546 28, Μενεμένη | |

**Fine: 11.** Hotel Almira, Ierou Naou Square and Chargespot - Aegialis came from the 60 km
check, which measured the distance to the postal code's centroid: their points are in
Αρκούδι, Τραγάνα and Αμοργός, where their addresses say. Stella Fitness Park came from the
5 m check: it is the station whose point Kokkonis copies, and its own address is right. The
other seven (University of Crete Iraklio, AVIN Άγιος Γεώργιος Φερρών, DETOX - ENGAIA,
My market - Αυλίδα, Αθηνάδης Cash & Carry, Chromata Vythou, Chargespot - Knossos Boutique
Hotel) came from the postal check; their point is where their address says, and their postal
code is the one OSM has there or OSM has none. Four of those eleven (Stella Fitness Park,
University of Crete, Αθηνάδης, Knossos) agree with an OSM object that is the charger itself,
so their postal code is not proven right, only not shown wrong.

## What follows

The list of decision 3 holds four stations: one wrong point, three wrong addresses. The
23 wrong postal codes need nothing from us while the postal code is not shown; if a later
screen shows it, they need the same review again.

## Not proven here

- The point was compared with OpenStreetMap and the businesses' own pages, not visited.
- Only these 38 were checked by hand. A station whose point and address are both wrong in
  the same way, or whose postal area matches its neighbours by chance, passes all three
  checks.
