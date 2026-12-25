# Mockup Φ5-T1: the map, the station page and the handover point page

Plain HTML/CSS/JS on top of `../mockup-approved/styles.css`. It adds no colour and no new font. It is
for approval only: no React until the owner approves the look, the copy and the open decisions below.
Research behind it: `../research/map-station.md`.

```sh
pmtiles serve data/tiles --port=8750 --cors='*' --public-url=http://127.0.0.1:8750    # infra/tiles/fetch.sh
python3 -m http.server 8751 --bind 127.0.0.1                 # from the repo's root: glyphs are in apps/web
# http://127.0.0.1:8751/design/mockup-map-station/map.html · station.html · point.html   ?lang=el|en&state=…
node design/tools/shot-map-station.cjs docs/evidence/f5-t1            # 100 shots + overflow + errors
AXE=…/axe-core/axe.min.js node design/tools/audit-map-station.cjs docs/evidence/f5-t1/audit.json
node design/tools/check-map-complete.cjs                              # every station, on its coordinates
```

`design/vendor/` is git-ignored. It needs `maplibre-gl.mjs`, its worker and `maplibre-gl.css` from
maplibre-gl 6.22.0, and `basemaps.mjs` from @protomaps/basemaps 5.7.2, the versions of `apps/web`.
Without tiles the stations still stand in their places on a plain ground, and the page says so.

The grey bar at the top belongs to the mockup, not the product. It says where each state's data comes from.

## The data

Everything on the pages is an answer of our own API, saved by `../tools/capture-map-station.py` on
24/12/2026 at 23:34, over the live MYFAH feed fetched at 23:17.

| File | What |
|---|---|
| `all.json.gz` (425 KB) | All 44 pages of `GET /v1/stations`: the 4,345 published stations with their chargers and status. Their `/tariffs` answers are kept once per price list, with the connectors pointing to them |
| `stations`, `tariffs`, `estimates`, `nearby`, `neighbours` | The five saved station pages, word for word, with `POST /v1/cost/estimate` per kind of connector at 10, 30 and 50 kWh |
| `area`, `point-*`, `points`, `networks`, `sync`, `*-missing` | The handover point, the stations within 10 km of it, and the two real 404 answers |
| `not-in-api` | Opening hours and the operator's website, read from our database: the API doesn't give them yet |
| `position-doubts` | The four stations whose point or address was checked by hand and found wrong, with which of the two (see «Accuracy»). The API gives it as `doubt` since 6d9376b; the saved pages are older |
| `weather` | The four states of the approved M19 mockup. **Hot, 41 °C, is a test value**; cold is a real forecast step for 29/12; mild is the real plan-1 answer |

Any station opens, not only the five: `station.html?id=…`, or from the map. Those outside the five have
their cost worked out in the page from the same prices, and the grey bar says so.

| Page | States |
|---|---|
| `/map` | ready (all of Greece), with filters, loading, no match, empty area, error |
| `/stations/:id` | full (AIA Short Term 1 Parking), idle fee (Polis Park Rizari), a price missing (My market Λούτσα), VAT and power not stated (Andriopoulos Meat Market), no recent update (AVIS Airport), loading, 404, error |
| `/handover/:point` | cold, hot, mild, weather unavailable, loading, no station, 404, error |

«No recent update» was asked with the API's clock at 22:59, because rule N1 didn't apply after 23:00. Since decision 2
below (ADR 0031) it does.

## Accuracy

Checked by `../tools/check-positions.py` and `../tools/check-map-complete.cjs`; logs in
`docs/evidence/f5-t1/`.

- The API gives all 4,345 published stations of the registry (39 more are marked not to be published),
  each 0.0 m from the coordinates its operator declared.
- The map holds every one of them exactly once at every zoom level. A pin's tip is within 1 px of the
  coordinates. Groups open until only pins are left; stations that share a spot (27 places) open as a list.
- None is outside Greece. Three are more than 5 m into the water, and they are the docks of Astir Marina.
- Four were checked by hand and found wrong **by their operators** (ADR 0033). Kokkonis Mercedes Benz has a
  Serres address and its point is another station's charger in Crete: the point is wrong. VW Kapageridis
  (Corinth, town «Athina»), ROLOI CAFEE (Argos, town «Metamorfosi») and G065 AB Melissia (Attica, town
  «Chalkida») stand where they are, and only their address or town is wrong. We don't move a station or
  rewrite an address by guess: the row, the card and the page carry one of two notes, and a wrong point is
  left out of every automatic pick.
- 17 stations are declared to 100 m or worse (three decimals or fewer).

## Why it looks like this

- **`/map`, list and map as equals.** Side by side from 861 px, two views with one switch on a phone. The
  list does everything the map does, so the pins stay out of the Tab order.
- **One mark, one meaning.** The number on a pin is its top kW; black is DC, white is AC; the yellow lamp of
  the wordmark's «i» means free now. A round mark counts stations. Yellow never means anything else there.
- **Filters** sit in one bar, apply at once and live in the address: `?kw=50&plug=T2_COMBO&net=nrg&free=1&max=0.55&open=1&near=ath-airport&sort=price&view=map&station=ID`.
  All of them are asked of the same charger. What a filter leaves out because the operator says nothing is
  counted out loud. With no match, each filter shows how many stations come back without it.
- **«My location»** is never written in the address.
- **`/stations/:id`** answers in order: is it free (the black flaps), what does it charge (the slip), what
  does a charge cost (the yellow stub, M1's breakdown), where is it.
- **`/handover/:point`** keeps the top approved in M19 and adds the stations around the point.

## Display rules

1. A status always has its age: «από 19:52» for one charger, «ενημέρωση 23:01» for many.
2. Stale or unknown is «?», never 0 and never yellow.
3. Prices include VAT when the operator states a rate, with the net price and rate under them. If not, «ο ΦΠΑ δεν δηλώνεται».
4. Two price lists on one connector make a range «από–έως», with the note that the data doesn't tell them apart (N3).
5. No price is a sentence, «Τιμή μη διαθέσιμη», with a link to the operator when we have one.
6. An hourly price is shown per hour, as OCPI 2.2.1 defines it. See decision 1.
7. Distances are straight lines and say so. Under a kilometre they are in metres.

## Open decisions

**Bugs and rules that change what people see**

1. **The API charges hourly prices per minute.** OCPI 2.2.1 defines `TIME` and `PARKING_TIME` per hour;
   `domain/tariffs/engine.py` multiplies them by minutes, so they come out 60 times too high. Live example:
   Sentido Unique Blue (GR-FRZ-S157889) states 2.544 €/h and 1.01 € to start, and the API answers 153.65 €
   for one hour instead of 3.55 €. 34 stations have an hourly price and 32 an idle fee; the ranking pushes the
   first ones down. Proposal: fix it before Φ5's code, with a golden test taken from the spec.
   **Resolved 25/12/2026:** approved and done in a51d144, 5457ad6 and d72c51a (ADRs 0008, 0013, 0014 and 0030,
   `docs/evidence/f5-d1-time-charge/`).
2. **At night, silent operators look free.** N1 stops at 23:00, so at 23:17 there were 332 chargers of
   operators that had been silent since before 21:00 reading as free (246 of Blink, silent since 16/12). Proposal:
   whoever is stale at 23:00 stays stale through the night, until they send a change.
   **Resolved 25/12/2026:** option A approved and done in cfcd013 (ADR 0031, `docs/evidence/f5-d2-night-stale/`).
3. **Wrong positions.** Do we show «η θέση δεν ταιριάζει με τη διεύθυνση» (proposed), and do we tell the
   operators or MYFAH? It needs a hand-kept list in `config/`, like `exclusions.yaml`.
   **Resolved 25/12/2026:** option A approved without the emails, and done in d253b24, 6d9376b and fdd3a68:
   `config/position_doubts.yaml` holds the four, each with one of two notes (ADR 0033,
   `docs/evidence/f5-d3-position-doubts/`).
4. **«111 φορτιστές σε ακτίνα 10 χλμ.»** counts stations; they have about 300 chargers. The text is approved,
   and next to «14/14» it misleads. Proposal: «111 σταθμοί».

**What the API is missing**

5. `/stations/geo` has no power, plugs, status, price or hours, and the map needs them to filter and draw.
   Proposal: one compact answer for the whole country (the mockup's is 425 KB compressed), cached per sync.
6. The station's answer has no opening hours, website, postal code or number on the pole (`physical_reference`).
7. There is no forecast for a handover point; today it comes only with a plan.
8. `/stations?status=available` filters after paging, so pages come back short.

**Design and copy**

9. «Χάρτης» enters the header first, stays the only link on a phone, and enters the footer.
10. «Δεδομένα καιρού: MET Norway» is in the footer until «Πηγές και άδειες» exists.
11. The price filter leaves out prices whose VAT isn't stated, and says how many stations that is.
12. Prices haven't been checked against official price lists (`docs/data/tariff-validation.md`).
13. Groups: the mockup makes its own; the app would use supercluster, as the plan says.
14. All of Greece opens with the fastest stations first. The alternative is to ask for a place first.
15. The new copy in the table below.

## Copy

<!-- copy -->
### New, for approval

| Key | el | en |
|---|---|---|
| `nav.map` | Χάρτης | Map |
| `footer.weather` | Δεδομένα καιρού: MET Norway | Weather data: MET Norway |
| `status.AVAILABLE` | Ελεύθερος | Free |
| `status.CHARGING` | Σε χρήση | In use |
| `status.RESERVED` | Κρατημένος | Reserved |
| `status.BLOCKED` | Αποκλεισμένη θέση | Blocked |
| `status.OUTOFORDER` | Εκτός λειτουργίας | Out of order |
| `status.INOPERATIVE` | Προσωρινά μη διαθέσιμος | Temporarily unavailable |
| `status.PLANNED` | Δεν λειτουργεί ακόμη | Not open yet |
| `status.UNKNOWN` | Άγνωστη κατάσταση | Status unknown |
| `status.STALE` | Χωρίς πρόσφατη ενημέρωση | No recent update |
| `status.since` | από {{when}} | since {{when}} |
| `status.last` | τελευταία ενημέρωση {{when}} | last update {{when}} |
| `status.lastShort` | τελευταία {{when}} | last {{when}} |
| `status.updated` | ενημέρωση {{when}} | updated {{when}} |
| `status.free_one` | ελεύθερος | free |
| `status.free_other` | ελεύθεροι | free |
| `status.freeOf` | {{free}} από {{total}} | {{free}} of {{total}} |
| `status.matching` | από όσους ταιριάζουν | of those that match |
| `price.kwh` | {{price}} €/kWh | €{{price}}/kWh |
| `price.kwhFrom` | από {{price}} €/kWh | from €{{price}}/kWh |
| `price.kwhRange` | {{min}} έως {{max}} €/kWh | €{{min}} to €{{max}}/kWh |
| `price.hour` | {{price}} €/ώρα | €{{price}}/hour |
| `price.start` | {{price}} € έναρξη | €{{price}} to start |
| `price.withVat` | με ΦΠΑ | incl. VAT |
| `price.vatUnknown` | ο ΦΠΑ δεν δηλώνεται | VAT not stated |
| `price.net` | {{price}} € και ΦΠΑ {{vat}}% | €{{price}} plus {{vat}}% VAT |
| `price.none` | Τιμή μη διαθέσιμη | Price not available |
| `map.title` | Χάρτης φόρτισης | Charging map |
| `map.near` | Κοντά σε | Near |
| `map.me` | Στη θέση μου | My location |
| `map.all` | Όλη η Ελλάδα | All of Greece |
| `map.meFail` | Δεν πήραμε τη θέση σας. Διαλέξτε ένα σημείο από τη λίστα. | We couldn’t get your location. Choose a place from the list. |
| `map.spot` | {{n}} σταθμοί στο ίδιο σημείο | {{n}} stations at the same spot |
| `map.listTitle` | Σταθμοί | Stations |
| `map.viewLabel` | Προβολή | View |
| `map.viewList` | Λίστα | List |
| `map.viewMap` | Χάρτης | Map |
| `map.count_one` | {{n}} σταθμός στον χάρτη | {{n}} station on the map |
| `map.count_other` | {{n}} σταθμοί στον χάρτη | {{n}} stations on the map |
| `map.countOf` | {{n}} από {{total}} σταθμούς στον χάρτη | {{n}} of {{total}} stations on the map |
| `map.straight` | Αποστάσεις σε ευθεία γραμμή. | Straight-line distances. |
| `map.noPower_one` | Ένας σταθμός έμεινε έξω γιατί δεν δηλώνει ισχύ. | One station is left out because it doesn’t state its power. |
| `map.noPower_other` | {{n}} σταθμοί έμειναν έξω γιατί δεν δηλώνουν ισχύ. | {{n}} stations are left out because they don’t state their power. |
| `map.noPrice_one` | Ένας σταθμός έμεινε έξω γιατί δεν δηλώνει τιμή ανά kWh με ΦΠΑ. | One station is left out because it doesn’t state a price per kWh with VAT. |
| `map.noPrice_other` | {{n}} σταθμοί έμειναν έξω γιατί δεν δηλώνουν τιμή ανά kWh με ΦΠΑ. | {{n}} stations are left out because they don’t state a price per kWh with VAT. |
| `map.noStatus_one` | Ένας σταθμός έμεινε έξω γιατί δεν έχει πρόσφατη ενημέρωση. | One station is left out because it has no recent update. |
| `map.noStatus_other` | {{n}} σταθμοί έμειναν έξω γιατί δεν έχουν πρόσφατη ενημέρωση. | {{n}} stations are left out because they have no recent update. |
| `map.more` | Δείξτε {{n}} ακόμη | Show {{n}} more |
| `map.show` | Στον χάρτη | On the map |
| `map.showLabel` | Δείξτε τον σταθμό {{name}} στον χάρτη | Show {{name}} on the map |
| `map.open` | Σελίδα σταθμού | Station page |
| `map.close` | Κλείσιμο | Close |
| `map.pin` | {{name}}, {{kw}}, {{state}} | {{name}}, {{kw}}, {{state}} |
| `map.pinFree` | {{n}} ελεύθεροι | {{n}} free |
| `map.cluster` | {{n}} σταθμοί, {{free}} με ελεύθερο φορτιστή. Δείτε τους | {{n}} stations, {{free}} with a free charger. Show them |
| `map.legend` | Υπόμνημα | Key |
| `map.legendFree` | ελεύθερος τώρα | free now |
| `map.legendGroup` | πολλοί σταθμοί | several stations |
| `map.loading` | Φορτώνουν οι σταθμοί… | Loading the stations… |
| `map.emptyTitle` | Κανένας σταθμός δεν ταιριάζει. | No station matches. |
| `map.emptyText` | Στον χάρτη υπάρχουν {{n}} σταθμοί, αλλά κανένας με όλα τα φίλτρα μαζί. | There are {{n}} stations on the map, but none with all the filters together. |
| `map.emptyDrop` | Χωρίς «{{filter}}»: {{n}} | Without “{{filter}}”: {{n}} |
| `map.emptyAreaTitle` | Δεν υπάρχει σταθμός εδώ. | There is no station here. |
| `map.emptyAreaText` | Μετακινήστε τον χάρτη ή δείτε μεγαλύτερη περιοχή. | Move the map or look at a wider area. |
| `map.wider` | Μεγαλύτερη περιοχή | Wider area |
| `map.failTitle` | Οι σταθμοί δεν φορτώθηκαν. | The stations didn’t load. |
| `map.noGround` | Το υπόβαθρο του χάρτη δεν φορτώθηκε. Οι σταθμοί είναι στη σωστή τους θέση. | The background map didn’t load. The stations are in their right places. |
| `filter.title` | Φίλτρα | Filters |
| `filter.power` | Ισχύς | Power |
| `filter.powerAny` | Κάθε ισχύς | Any power |
| `filter.powerMin` | από {{kw}} kW | {{kw}} kW and up |
| `filter.plug` | Βύσμα | Plug |
| `filter.network` | Δίκτυο | Network |
| `filter.networkMore` | {{first}} και {{n}} ακόμη | {{first}} and {{n}} more |
| `filter.free` | Ελεύθεροι τώρα | Free now |
| `filter.price` | Τιμή | Price |
| `filter.priceAny` | Κάθε τιμή | Any price |
| `filter.priceMax` | έως {{price}} €/kWh | up to €{{price}}/kWh |
| `filter.priceNote` | Τιμές με ΦΠΑ. | Prices include VAT. |
| `filter.open` | Ανοιχτοί 24/7 | Open 24/7 |
| `filter.clear` | Καθαρισμός | Clear |
| `filter.sort` | Σειρά | Order |
| `sort.distance` | κοντινοί πρώτα | nearest first |
| `sort.power` | γρήγοροι πρώτα | fastest first |
| `sort.price` | φθηνοί πρώτα | cheapest first |
| `station.free` | Ελεύθεροι τώρα | Free now |
| `station.count.RESERVED` | Κρατημένοι | Reserved |
| `station.count.INOPERATIVE` | Προσωρινά μη διαθέσιμοι | Temporarily unavailable |
| `station.chargers` | Φορτιστές και τιμές | Chargers and prices |
| `station.see_one` | Δείτε τον φορτιστή | See the charger |
| `station.see_other` | Δείτε τους {{n}} φορτιστές | See the {{n}} chargers |
| `station.charger` | Φορτιστής {{n}} | Charger {{n}} |
| `station.noKw` | ισχύς δεν δηλώνεται | power not stated |
| `station.twoPrices` | Δύο τιμολόγια, χωρίς διάκριση στα δεδομένα. | Two price lists, and the data doesn’t say which applies. |
| `station.idle` | Παραμονή μετά τη φόρτιση: {{price}}. | Staying after the charge: {{price}}. |
| `station.idleUnclear` | Παραμονή μετά τη φόρτιση: έως {{price}}. Ο φορέας δεν δηλώνει από πότε χρεώνεται. | Staying after the charge: up to {{price}}. The operator doesn’t say when it starts. |
| `station.highVat` | Ο φορέας δηλώνει ΦΠΑ {{vat}}% στην ενέργεια, αντί για 6%. Η τελική τιμή μπορεί να διαφέρει. | The operator states {{vat}}% VAT on the energy instead of 6%. The final price may differ. |
| `station.noPriceWhy` | Ο φορέας δεν δηλώνει τιμή στο ΜΥΦΑΗ για αυτόν τον σταθμό. | The operator doesn’t state a price in MYFAH for this station. |
| `station.noPriceLink` | Δείτε την τιμή στον ιστότοπο του φορέα | See the price on the operator’s website |
| `station.source` | Κατάσταση και τιμές όπως τις δηλώνει ο φορέας στο ΜΥΦΑΗ. Με κάρτα ή εφαρμογή άλλου παρόχου η χρέωση μπορεί να διαφέρει. | Status and prices as the operator states them in MYFAH. Another provider’s card or app may charge a different price. |
| `station.stale` | Ο φορέας δεν έχει στείλει αλλαγή εδώ και πάνω από δύο ώρες, οπότε δεν δείχνουμε ποιοι φορτιστές είναι ελεύθεροι. | The operator hasn’t sent a change for over two hours, so we don’t show which chargers are free. |
| `station.where` | Πού είναι | Where it is |
| `station.address` | Διεύθυνση | Address |
| `station.hours` | Ωράριο | Opening hours |
| `station.hoursNone` | Δεν δηλώνεται | Not stated |
| `station.doubt` | Η θέση που δηλώνει ο φορέας δεν ταιριάζει με τη διεύθυνση. | The position the operator states doesn’t match the address. |
| `station.doubtAddress` | Η διεύθυνση που δηλώνει ο φορέας δεν φαίνεται σωστή. | The address the operator states doesn’t look right. |
| `station.everyDay` | Κάθε μέρα | Every day |
| `station.network` | Δίκτυο | Network |
| `station.nearby` | Κοντινοί σταθμοί | Nearby stations |
| `station.nearbyNone` | Δεν υπάρχει άλλος σταθμός σε 10 χλμ. | There is no other station within 10 km. |
| `station.nearbyMap` | Όλοι στον χάρτη | All on the map |
| `station.fromHere` | {{far}} από εδώ | {{far}} from here |
| `station.missingTitle` | Αυτός ο σταθμός δεν υπάρχει στο ΜΥΦΑΗ. | This station isn’t in MYFAH. |
| `station.missingText` | Ίσως έκλεισε ή άλλαξε κωδικό. Στον χάρτη θα βρείτε όσους λειτουργούν τώρα. | It may have closed or changed its code. The map has the ones in service now. |
| `station.missingGo` | Στον χάρτη | Open the map |
| `station.failTitle` | Ο σταθμός δεν φορτώθηκε. | The station didn’t load. |
| `station.loading` | Φορτώνει ο σταθμός… | Loading the station… |
| `cost.title` | Τι κοστίζει μια φόρτιση | What a charge costs |
| `cost.energy` | Ενέργεια | Energy |
| `cost.total` | Σύνολο με ΦΠΑ | Total incl. VAT |
| `cost.totalNoVat` | Σύνολο, ο ΦΠΑ δεν δηλώνεται | Total, VAT not stated |
| `cost.range` | {{min}} έως {{max}} € | €{{min}} to €{{max}} |
| `cost.line.ENERGY` | Ενέργεια {{kwh}} kWh | Energy, {{kwh}} kWh |
| `cost.line.TIME` | Χρόνος φόρτισης | Charging time |
| `cost.line.PARKING_TIME` | Παραμονή | Staying on |
| `cost.line.FLAT` | Χρέωση έναρξης | Start fee |
| `cost.vat` | ΦΠΑ {{vat}}% | VAT {{vat}}% |
| `cost.list` | Τιμολόγιο {{n}} | Price list {{n}} |
| `cost.note` | Για {{kwh}} kWh, χωρίς παραμονή μετά το τέλος της φόρτισης. | For {{kwh}} kWh, without staying after the charge ends. |
| `cost.byHour` | Χρεώνει και με την ώρα, οπότε το κόστος εξαρτάται από τη διάρκεια. | It also charges by the hour, so the cost depends on how long you stay. |
| `cost.none` | Χωρίς τιμή δεν βγαίνει υπολογισμός. | Without a price there is nothing to work out. |
| `point.stations` | Φορτιστές κοντά στο σημείο | Chargers near the point |
| `point.fast` | DC από 50 kW | DC from 50 kW |
| `point.all` | Όλοι και με φίλτρα, στον χάρτη | All of them, with filters, on the map |
| `distance.km` | {{km}} χλμ. | {{km}} km |
| `distance.m` | {{m}} μ. | {{m}} m |
| `point.emptyTitle` | Κανένας σταθμός σε {{km}} χλμ. από το σημείο. | No station within {{km}} km of the point. |
| `point.emptyText` | Δείτε στον χάρτη μια μεγαλύτερη περιοχή. | Look at a wider area on the map. |
| `point.noneMatch` | Κανένας σταθμός εδώ δεν ταιριάζει στα φίλτρα. | No station here matches the filters. |
| `point.missingTitle` | Δεν έχουμε αυτό το σημείο παράδοσης. | We don’t have this handover point. |
| `point.missingGo` | Δείτε όλα τα σημεία | See all the points |
| `point.failTitle` | Οι φορτιστές γύρω από το σημείο δεν φορτώθηκαν. | The chargers around the point didn’t load. |

### Already approved, reused as is

| Key | el | en |
|---|---|---|
| `header.markLabel` | ilektron, αρχική | ilektron, home |
| `header.navLabel` | Κύρια | Main |
| `header.langLabel` | Γλώσσα | Language |
| `header.cta` | Ζητήστε παρουσίαση | Book a demo |
| `nav.plan` | Πλάνο φόρτισης | Charging plan |
| `nav.points` | Σημεία παράδοσης | Handover points |
| `nav.fleet` | Μοντέλα στόλου | Fleet models |
| `nav.networks` | Δίκτυα | Networks |
| `nav.drivers` | Για οδηγούς | For drivers |
| `common.retry` | Ξαναδοκιμάστε | Try again |
| `common.error` | Δεν φτάσαμε στον διακομιστή. Ελέγξτε τη σύνδεση και ξαναδοκιμάστε. | We couldn’t reach the server. Check the connection and try again. |
| `slip.directions` | Οδηγίες | Directions |
| `slip.directionsLabel` | Οδηγίες προς {{name}} στους Χάρτες Google | Directions to {{name}} in Google Maps |
| `slip.open247` | Ανοιχτό 24/7 | Open 24/7 |
| `slip.stationFallback` | Σταθμός φόρτισης | Charging station |
| `slip.mapZoomIn` | Μεγέθυνση | Zoom in |
| `slip.mapZoomOut` | Σμίκρυνση | Zoom out |
| `slip.mapKeys` | Χάρτης: μετακίνηση με τα βέλη, ζουμ με + και − | Map: move with the arrow keys, zoom with + and − |
| `footer.navLabel` | Υποσέλιδο | Footer |
| `footer.product` | Προϊόν | Product |
| `footer.data` | Δεδομένα | Data |
| `footer.myfah` | ΜΥΦΑΗ | MYFAH (Greek charge point registry) |
| `footer.dataLegal` | Δεδομένα: ΜΥΦΑΗ, Υπουργείο Υποδομών και Μεταφορών (CC BY 4.0). Για την ακρίβεια των στοιχείων ευθύνεται ο κάθε φορέας ηλεκτροκίνησης. Χαρτογραφικό υπόβαθρο: © συντελεστές του OpenStreetMap, άδεια ODbL· Protomaps. | Data: MYFAH, Greek Ministry of Infrastructure and Transport (CC BY 4.0). Each charge point operator is responsible for the accuracy of its data. Base map: © OpenStreetMap contributors, ODbL licence; Protomaps. |
| `footer.live` | Η κατάσταση κάθε φορτιστή είναι αυτή που δηλώνει ο φορέας του στο ΜΥΦΑΗ, μαζί με την ώρα της τελευταίας ενημέρωσης. Ένας σταθμός μπορεί και πάλι να είναι κατειλημμένος ή εκτός λειτουργίας όταν φτάσει ο οδηγός. | Each charger’s status is the one its operator reports to MYFAH, shown with the time of the last update. A station may still be busy or out of order when the driver arrives. |
| `point.counts` | {{stations}} φορτιστές σε ακτίνα {{km}} χλμ., {{dc}} με DC, {{fast}} DC από 50 kW. | {{stations}} chargers within {{km}} km, {{dc}} with DC, {{fast}} DC from 50 kW. |
| `point.plan` | Πλάνο φόρτισης από εδώ | Charging plan from here |
| `point.crumbs` | Διαδρομή | Breadcrumb |
| `weather.label.point` | Πρόγνωση στο σημείο | Forecast at the point |
| `weather.today` | στις {{time}} | at {{time}} |
| `weather.issued` | Έκδοση πρόγνωσης: {{time}} | Forecast issued {{time}} |
| `weather.source` | Δεδομένα καιρού:  | Weather data:  |
| `weather.band.cold` | Κρύο | Cold |
| `weather.band.hot` | Ζέστη | Hot |
| `weather.advice.cold.slower` | Με χαμηλή θερμοκρασία η φόρτιση μπορεί να αργήσει. | In the cold, charging may take longer. |
| `weather.advice.hot.slower` | Με υψηλή θερμοκρασία η φόρτιση μπορεί να αργήσει. | In the heat, charging may take longer. |
| `weather.advice.cold.cabin` | Προθερμάνετε την καμπίνα όσο το αυτοκίνητο είναι ακόμη στον φορτιστή, πριν την παράδοση. | Warm up the cabin while the car is still plugged in, before the handover. |
| `weather.advice.hot.cabin` | Δροσίστε την καμπίνα όσο το αυτοκίνητο είναι ακόμη στον φορτιστή, πριν την παράδοση. | Cool the cabin while the car is still plugged in, before the handover. |
| `weather.unavailable.title` | Πρόγνωση καιρού μη διαθέσιμη | Weather forecast unavailable |
<!-- /copy -->
