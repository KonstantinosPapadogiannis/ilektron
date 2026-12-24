# How EV charging maps show stations, status and prices

Research for Φ5-T1 (plan §9), 2026-12-24. The question: how do the products a Greek driver
or fleet desk already knows lay out a charger map with its list, its filters, a status that
can be old, and a station page with prices? The answers decide `/map`, `/stations/:id` and
`/handover/:point`.

## Method, and its limit

The work ran in a cloud container whose network does not reach these products' sites, so
**none of them was opened in a browser this time**. What follows comes from their own help
pages, release notes and public station pages, read through a web search index on
2026-12-24. Each finding links its page. Where the search gave nothing, the text says
«not found», which is not the same as «the product does not have it».

One first-hand source exists: the visits of 2026-12-17 with Playwright, noted in
`design/mockup-states/README.md` (loading and failure states of Zap-Map, ABRP and
Electroverse). They are quoted below where they matter.

## Zapmap

- **Filters** ([Zapmap FAQ](https://www.zapmap.com/faqs)): EV model, connector, power, network, location type, payment,
  access. They open in a panel and need «Apply». Some are Premium only.
- **Available now** ([help article](https://help.zapmap.com/support/solutions/articles/48001276656-how-can-i-find-available-ev-chargers-)) is not in
  that panel: it is its own button on the map.
- **Status** ([FAQ](https://www.zapmap.com/faqs), [what is live data](https://www.zapmap.com/ev-guides/what-is-live-data)):
  green available, blue charging, red out of service, grey unknown. «Unknown» is a state of its own.
- **Station page** ([example](https://www.zapmap.com/charge-points/east-finchley/02r7nzt)): an «Updated» date for
  the page, the device and its connector with kW, and prices per kWh by time band. The page
  has no live status and sends the reader to the app or the web map for it.
- **What went wrong there:** that page's price line prints a raw key,
  `tariff.price_component.SURCHARGE`, and many sibling pages show no price, only a note that
  charges may apply.

## Chargemap

- **Filters** ([app update](https://blog.chargemap.com/?p=4613)): a tap applies at once, with no confirm step, and the map keeps
  showing how many filters are on. The key has separate groups for pass compatibility,
  power, and status.
- **Station page prices** ([support article](https://support.chargemap.com/l/en/article/amoapmndfg-how-much-does-charging-cost-with-the-chargemap-pass),
  [terms of sale](https://chargemap.com/en-us/about/cgv)): «See rates» on the station opens rates per connector, taxes included, and a
  simulator that prices a session.
- **Whose price:** the figure is the Chargemap Pass price, with a service charge on top, and may differ
  from the one on the charger. The support page has to warn that prices written in some
  descriptions are not theirs.

## PlugShare

- **Pins** ([map icons](https://help.plugshare.com/hc/en-us/articles/6136612709267)): colour mixes several meanings: green public, orange high power,
  brown restricted, grey in use, plus a wrench for closed or coming soon.
- **Filters** ([guide](https://help.plugshare.com/hc/en-us/articles/6136655353491-Guide-To-PlugShare-Map-Filters)): networks, «Available now», PlugScore, minimum kW, stalls, amenities.
  «Available now» removes networks that send no live data.
- **Unknown power** ([minimum power](https://help.plugshare.com/hc/en-us/articles/7980050214803-Minimum-Power-Data-and-Filters)): a location with no recorded kW counts as zero, so any minimum hides it.
- **Price:** the only price filter found is «free charging». How a price is shown: not found.

## Electromaps

- **Filters** ([FAQ](https://www.electromaps.com/en/faqs)): connector, power, type of place, «only real time». A number next to the button
  means that filters are hiding stations; «Reset» brings everything back. That is a
  recurring support question, so people do lose stations to a filter they forgot.
- **Status** ([how real time works](https://www.electromaps.com/en/blog/charging-station-data-on-electromaps-how-does-real-time-operation-actually-work)):
  grey points send no real-time data, green ones do. A change takes about 1–2 minutes to appear.
- **Station page** ([example, Soesterberg](https://www.electromaps.com/en/charging-stations/netherlands/soest/soesterberg/50five-exploitatie2507-amersfoortsestraat)): one line with start fee, €/kWh and
  €/minute, marked «prices excl. VAT» on the Dutch pages read, with no VAT note on a
  [Spanish one](https://www.electromaps.com/en/charging-stations/spain/barcelona/ripollet/amb-moli-den-ginestar-carrer-moli-den-ginestar). Status is only in the app.

## A Better Routeplanner

- **Charger finder** ([7.1 release notes](https://abetterrouteplanner.com/resources/article/2026-05-12_abrp-7-1)): filters by speed, network, plug, charge card and amenities. Results
  are cards. The redesigned charger page puts **plugs and live availability at the top**, «so
  you know immediately whether a stop is worth it».
- **Paywall** ([Premium](https://abetterrouteplanner.com/premium)): live availability is listed as a Premium feature.
- **Price** on the charger page: not found.

## Octopus Electroverse

- **Pins** ([pin guide](https://electroverse.com/community/electroverse-features/charging-location-pins-on-octopus-electroverse-map)): colour is the **top speed** of the place in four bands (up to 7, 8–49, 50–149,
  150 kW and over), grey is out of order, black is outside their network.
- **Filters** ([map guide](https://electroverse.com/community/electroverse-features/how-to-use-the-electroverse-map-)): socket, number of points, speed, network, way to pay.
- **Station tab** ([live availability](https://electroverse.com/community/electroverse-features/live-charger-availability-in-octopus-electroverse-app)): first the summary, «3/5 available», then each charger's status. The
  article says that not every operator shares live data.
- **Price** is in the details, per kWh. No price filter was found.

## Google Maps

- **Filters** ([help](https://support.google.com/maps/answer/9773205?hl=en), [2024 update](https://blog.google/products-and-platforms/products/maps/new-ways-to-power-up-your-electric-vehicle-adventures-with-google-maps/)): plug, payment network, speed. «Fast charge» means 50 kW and over. The plugs of
  the user's own car can be saved.
- **Results:** a list next to the map with the ports per plug and their top speed, and how
  many are free where the operator shares it.
- **Age of the status and price:** not found.

## The map and the list, for everyone

No W3C page about map alternatives came up. The guidance found agrees with itself:
[Minnesota IT Services](https://mn.gov/mnit/about-mnit/accessibility/maps/web.jsp) asks for keyboard access to everything interactive and recommends a
table or list; a [best-practice guide](https://mgifford.github.io/ACCESSIBILITY.md/examples/MAPS_ACCESSIBILITY_BEST_PRACTICES.html) asks for a non-map alternative beside every embedded map, a table when the
map shows places.

## Summary

| Product | Pin colour means | Unknown status | Age of the status | Price on the station page | VAT |
|---|---|---|---|---|---|
| Zapmap | status | own colour | date of the page only | per kWh, by time band | not found |
| Chargemap | power, status, pass | not found | not found | per connector, with a simulator | included |
| PlugShare | access, power and use, mixed | not found | not found | not found | not found |
| Electromaps | live data or not | grey | not found | start, kWh, minute | «excl.» or unsaid |
| ABRP | network logo and speed (route stops) | not found | not found | not found | not found |
| Electroverse | top speed | own colour | not found | per kWh | not found |
| Google Maps | not found | not found | not found | not found | not found |

## What follows for us

1. **Print the age of every status.** None of the pages read shows when a status was
   reported. ΜΥΦΑΗ gives us the time per charger, so each row says «Ελεύθερος, από 13:15».
   This is the clearest thing we can do better.
2. **«No recent update» is a state, not a gap** (Zapmap, Electroverse). When the N1 rule
   masks an operator, the row says so and gives the last time we have. It never shows as
   free, and never as out of order.
3. **One mark per meaning on a pin.** PlugShare's colour carries four. On ours the number is the
   top kW, the fill is DC or AC, as on the slip, and a yellow lamp on top means a charger is
   free now, like a taxi's roof light. No colour scale, and the list says the same in words.
4. **The list is a full page, not a caption.** Everything a pin can do, a row does. At 390 px
   list and map are two views of one address, with the list first in the reading order.
5. **Filters apply at once and stay in view** (Chargemap), each one a chip that can be
   removed, and **the page always says how many stations they hide** (Electromaps).
6. **An unknown is not a zero** (PlugShare). A station without a declared power or price is
   counted out loud when a filter leaves it out: «2 σταθμοί δεν δηλώνουν ισχύ».
7. **The filters live in the address,** so a fleet desk can send «150 kW and over, CCS2, free
   now, near the airport» to a driver as a link.
8. **Availability first on the station page** (ABRP, Electroverse): «8 από 14 ελεύθεροι»
   above everything, never behind a paywall or an app.
9. **Prices with VAT, always said** (Electromaps shows why). The big figure includes VAT, the
   line under it gives the net price and the rate. If the operator declares no VAT, we say
   exactly that and add none.
10. **Say whose price it is** (Chargemap). Ours is the one the operator declares in ΜΥΦΑΗ.
    A card or an app may charge another.
11. **A worked example beats a rate card** (Chargemap's simulator): one session, line by line
    from M1, with its assumptions written on it.
12. **No price is a sentence** (Zapmap). «Τιμή μη διαθέσιμη», why, and a link to the operator
    where ΜΥΦΑΗ gives one. Never an empty cell, never a raw key.
