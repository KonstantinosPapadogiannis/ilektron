# Stations whose map position and address disagree

Research for decision 3 of Φ5-T1 (`design/mockup-map-station/README.md`), 2026-12-25.
The question: what should a production charging app do when the operator's own data puts a
charger in one place and its address in another?

## Method, and its limit

- Products: their help pages and blog posts, read through a web search index on 2026-12-25.
  None was opened in a browser. Where nothing was found the text says so.
- Law: the AFIR text as summarised by NAPCORE and industry pages, and the data.gov.gr page of
  the ΜΥΦΑΗ dataset, fetched on 2026-12-25.
- The three stations: reverse lookups of their points on Nominatim (© OpenStreetMap
  contributors, ODbL), the public pages of the two businesses, and queries on the dev
  database (4,390 active stations, not test).
- Nothing was sent to any operator or to the ministry.

## What the products do

| Product | How a wrong place gets fixed | Who decides |
|---|---|---|
| PlugShare | «Edit» on the station, or «Report Inaccuracy» when the listing is locked ([help](https://help.plugshare.com/hc/en-us/articles/6152091644819-Edit-Public-Charging-Location-Station-Details)) | Some networks' listings are locked or reviewed by PlugShare's admin team first |
| Zapmap | «Suggest edit» on the station in the app ([help](https://help.zapmap.com/support/solutions/articles/48001276663-how-can-i-suggest-an-update-to-a-charging-location-)) | Zapmap's data team |
| Chargemap | «Alert the community» → «The displayed data is wrong», a form with the station's data ([blog](https://blog.chargemap.com/reporting-information-to-the-chargemap-community/)) | Its moderation team. It stopped manual station additions and takes new stations from the operators' feeds ([blog](https://chargemap.com/en-gb/blog/articles/removal-manual-addition-charging-stations)) |
| Open Charge Map | Anyone edits; the edit waits in a queue for the country's editor ([guidance](https://www.openchargemap.org/about/guidance)) | A human editor per country |
| Google Maps | «Suggest an edit» | Not found in Google's own pages. A listings vendor says public edits may not override an operator's feed ([LocalClarity](https://support.localclarity.com/portal/en/kb/articles/how-can-i-specify-my-ev-charging-stations-in-my-google-business-profile)) |

Common ground: a report on the station page, and a person who checks it before anything
changes. None of them was found moving a pin by itself. Open Charge Map shows how such
errors arise: a point geocoded from the nearest house, 50 m off
([Medium](https://medium.com/comsystoreply/the-most-complete-map-of-charging-stations-1ebbf91e4ef3)),
and an OSM forum thread shows coordinates copied between databases without review
([OSM forum](https://community.openstreetmap.org/t/a-new-hope-for-ev-charging-stations-on-osm/147284)).

## Who must fix it

- AFIR, Regulation (EU) 2023/1804, Article 20: the operator of a public charger makes its
  static data, location included, available through the national access point. A
  supplementing act sets the quality criteria (completeness, accuracy, consistency,
  timeliness), and static data has to be updated within 24 hours of a change
  ([NAPCORE](https://napcore.eu/wp-content/uploads/2023/12/AFIR-and-Napcore.pdf),
  [EVRoaming NAP extension](https://evroaming.org/wp-content/uploads/2026/09/OCPI-nap-extension-1.0.pdf)).
- In Greece the access point is ΜΥΦΑΗ, kept by the Ministry of Infrastructure and Transport.
  The dataset page says: «Η ορθότητα και ακρίβεια των δεδομένων που παρέχονται στους
  τελικούς χρήστες αποτελεί αποκλειστική ευθύνη του αντίστοιχου φορέα»
  ([data.gov.gr](https://data.gov.gr/dataset/dimosios-prosvasima-simeia-fortisis)). It
  points to yme.gov.gr for the operators' contact details and gives no form for reporting
  errors.

So the fix belongs to the operator, in ΜΥΦΑΗ. We republish its data and must not change it.
A pin we moved ourselves would be our guess shown as the operator's data, and the next sync
would put the old point back.

## What the three cases really are

| Station | Operator | Address in the feed | Where the pin falls | Public record | Verdict |
|---|---|---|---|---|---|
| Kokkonis Mercedes Benz | BLINK | 6ο χιλιόμετρο Σερρών-Θεσσαλονίκης, Λευκώνας 62100 | Ανάληψη, Χερσονήσου, Crete, on the OSM amenity «Blink - Stella Fitness Park». It is the same point, to the metre, as BLINK's own station «Stella Fitness Park» (GR-BLK-S5cc76d67-…) | The workshop is at 5ο χλμ Σέρρες-Θεσσαλονίκη, Σέρρες 621 00 ([Mercedes-Benz Greece](https://www.mercedes-benz.gr/locate-us/kokkonis-badeka/)) | **The pin is wrong**, very likely copied from the Stella Fitness Park record. The address is right. |
| VW Kapageridis | DEI Blue | ΔΕΗ blue - ΔΕΘ (private), Athina 15351 | Πατρών, Κόρινθος 201 31 | The dealership is at Πατρών 160, Κόρινθος ([kapageridis.gr](http://www.kapageridis.gr/company.php)) | **The address is wrong.** The pin is where the business is. |
| ROLOI CAFEE, ARGOS | DEI Blue | Stock ABB - Test, Metamorfosi 14452 | The Κορίνθου–Άργους road, Άργος 212 31 | Not looked up | **The address is wrong**: it reads like a test leftover. The pin matches the name. |

The other five stations the 60 km check flagged (`docs/evidence/f5-t1/positions.log`) are
lone island or village stations whose pin fits the place in their address.

What each case costs a driver:

- **Wrong pin.** Our map shows two chargers at the Stella Fitness Park car park in Crete.
  One is real. The other shows the status and price of a charger that is in Serres. The
  Serres charger appears nowhere near Serres. A plan from Heraklion could pick the ghost:
  it is not in the top 20 from the airport today, but nothing stops it.
- **Wrong address.** Navigation goes to the pin, which is right. The station page and the
  list show an address 80 to 100 km away from where the car is sent, which makes a driver
  doubt the whole page.

## A sharper check: two stations on the same point

The 60 km check gave eight candidates and five were fine. A second rule looks for stations
within 5 m of each other. It found 58 pairs. Nearly all of them are one site entered twice:
two operators at one fuel station, an indoor and an outdoor car park, «1» and «2».

Only two pairs have addresses in different postal areas (first two digits):

- Stella Fitness Park (70014) and Kokkonis Mercedes Benz (62100): the wrong pin above.
- Gioldasis Bakery (BLINK, Φιλιππιάδα 48200) and GIOLDASIS ARTOPOIEIMATA, ARTA (DEI Blue,
  Arta 45500). Both give the same address, «9ο χλμ Ε.Ο. Άρτας Ιωαννίνων». Only the town
  label differs, so this pair is fine.

The two rules together give a short list of candidates for a person to check, not a
verdict. An automatic public warning would still have been wrong on five of eight.

## Beyond the three: the whole dataset

The owner asked whether every other station is right. It is not. The dev database on
2026-12-25 (4,390 active stations, 42 operators) shows the following.

| What | Stations | Mostly from | Does a driver see it? |
|---|---|---|---|
| Postal code missing, «0» or not five digits | 68 | BLINK: 59 of its 307 give «0» | No: the API does not serve postal codes |
| City given as «Greece» | 26 | EV Loader, of its 245 | Yes, as the town on the card and page |
| No address at all | 3 | EV Loader, ERMIS, EKO | Yes, an empty address line |
| Point given to 100 m or worse (three decimals or fewer) | 17 | DEI Blue 9 | Only on the spot: the pin can be a block away |
| Postal area unlike every neighbour within 8 km (at least 3 neighbours) | 35 | DEI Blue 13, ERMIS 9 | Only where the town is wrong too |

The last check is a candidate list and has not been read one by one. At a first look it
mixes three things:

- Plain postal typos, with the pin and town right: «Masoutis - Katerini» 61100 for 601 00,
  «elin Stathmoi - Irakleio» 14564 (a Kifisia code), «Chargespot - Autoline» in Thessaloniki
  with 11851. DEI Blue repeats 14452 and 14564 at stations far from Attica.
- Correct codes on an area border: «University of Crete Iraklio» 70013 is the Voutes campus.
- A wrong town that a driver does see: VW Kapageridis («Athina»), ROLOI CAFEE («Metamorfosi»)
  and «G065 AB Melissia», whose pin is in Melissia, Attica, and whose town reads «Chalkida»,
  34100.

What no check on the data can find: a pin that is right to the street but 20 to 200 m off,
on the wrong side of a road, at the middle of a building and not at its car park. Only
someone on the spot sees that: a photo, a driver's report or a visit. That is the reason
every product above has a report button.

## What follows for us

1. **Detect automatically, decide by hand.** A check proposes candidates, a person checks
   each one, and only a confirmed case reaches the app. This is how PlugShare, Zapmap and
   Open Charge Map work. The checked cases are kept in a list in the repo, like
   `config/exclusions.yaml`.
2. **Two kinds, two treatments.** A wrong pin can send a car to the wrong place, so it
   gets a clear warning and is not picked in plans or rankings. A wrong address does not
   change where the car goes, so it gets a softer note and keeps working as usual.
3. **Never move a pin or rewrite an address.** We show the operator's data, with our note
   next to it.
4. **The note goes away by itself.** It is tied to the exact point and address that were
   checked. When the operator changes either one, the note no longer applies and the
   station is checked again.
5. **Fix at the source.** A short message to the operator, with the evidence above. The
   ministry only if the operator does not answer.
6. **Later, reports from drivers.** Every product above relies on a «report a problem»
   button. For us that is M14 (P2), and it needs a legal check first (DSA).
