# Model search in the planner (step 2)

A mockup of the planner's vehicle field as a search over the whole catalogue. The catalogue holds
1,270 models, and 23 of them are checked by hand (`FLEET` in `apps/web/src/lib/fleet.ts`). It was
drafted on 2026-12-23. Nothing in `apps/web` uses it yet, because it is waiting for approval.

## How it is built

`design/tools/shot-planner-search.cjs` injects `combobox.js` and `combobox.css` into the live home
page behind Caddy (:8740). The script hides the planner's `<select name="vehicle">` and puts the
search field in its grid cell.

Every vehicle row comes from the live API. The search asks `/api/v1/vehicles?query=…&limit=21`,
and the 23 checked models come from `/api/v1/vehicles?ids=…`.

Two parts of the page are not live:

- `/handover/points` is answered with the ten points of the reference board, from `fixture.cjs`.
  That endpoint is Φ4-T2 and does not exist yet.
- The page asks `/handover/plan` on its own, and gets a 404 (that endpoint is Φ4-T4). So the
  slip behind the list shows its failure state.

To make the shots, run each of these:

```sh
AXE=/path/to/axe-core/axe.min.js node design/tools/shot-planner-search.cjs 1440 design/mockup-planner-search
AXE=… node design/tools/shot-planner-search.cjs 390 design/mockup-planner-search
AXE=… node design/tools/shot-planner-search.cjs 1440 design/mockup-planner-search --path=/en
AXE=… node design/tools/shot-planner-search.cjs 390 design/mockup-planner-search --path=/en
```

The files are named `<width>[-en]-<state>.png`. Each run also writes a report to
`<width>[-en]-report.json`, with the axe results, the ARIA state and the keyboard checks.

## States

| state | What it shows | How the script gets there |
|---|---|---|
| `closed` | the field holding the default vehicle | Tab from the point, Tab out, Shift+Tab back |
| `browse` | the 23 checked models, under a prompt line | Down three times on the empty field: the list opens and the third row is active |
| `kona` | both groups: checked first, then the catalogue | type «kona», then move to the second catalogue row |
| `audi`, `audi-end` | more than 20 matches: the first 20, with a line saying so | type «audi»; the second shot scrolls the list to its end |
| `nologo` | a make with no logo file (CUPRA when approved; Sono since Task B) | type «sono» |
| `opel` | «Opel / Vauxhall» written as Opel, and the source's names | type «opel» |
| `vinfast` | the spelling VinFast | type «vinfast» |
| `multiply` | a file drawn with `mix-blend-mode: multiply` on the active row: its white takes the row's yellow (Task B) | type «porsche», then press Down |
| `none` | nothing matches (the IONIQ 9 is not in the catalogue; «corsa» when approved) | type «ioniq 9» |
| `loading` | the first answer is on its way | type «ioniq» while the answer is held |
| `error` | the search failed with a 500 | type «ioniq 5» |
| `chosen` | a catalogue model chosen with the keyboard | type «kona 39», press Down, then Enter |
| `audi-1c` | question 7: the 1C rows marked as estimated | type «audi» with the proposal switched on |

## What the reference sites do

These notes come from screenshots taken on 2026-12-23. Each site's vehicle picker was tried with
«kona» and with a query that matches nothing.

- **ABRP («Add vehicle»).** One field searches makes and models.
  - Results are grouped under the make, with its logo and a count («Hyundai, 1 model»). Each
    model row shows a car photo.
  - Choosing a model leads to its years (2026 to 2019), then to its versions.
  - A «Missing vehicle model?» link sits under every list. When nothing matches («konazzqx»), that
    link is all the list shows: no sentence says that nothing matched.
- **Chargeprice («My Vehicle»).** First an A–Z list of makes with its own «Search brand» field,
  then the make's models, each with a count of versions (Ioniq 5: 17).
  - The first field matches makes only. «kona» finds nothing and shows only «Report Missing
    Vehicle».
- **EV Database.** A filter field over the whole list. «kona» gives «10 vehicles found».
  - Each card shows the battery, the fast-charge kW, the model years (MY24-25) and whether the
    car is still on sale.
  - Estimated values carry an asterisk, and a footnote explains it («* = estimated»).
  - With no match: «No results, adjust the search parameters or click 'Reset'.», plus a «Missing
    a Vehicle?» link.
- **Fastned.** An A–Z index of makes in boxes. A make with no data (Changan) is plain text, not a
  link.
- **Charging Times.** A plain select («MINI Aceman — SE»), with one line under it: «49.2 kWh
  battery», the figure that matters most for a charge.
- **GOV.UK accessible-autocomplete and the WAI-ARIA APG editable combobox.** These set the pattern:
  - the input is the combobox, and the list is a listbox named by `aria-controls`;
  - `aria-activedescendant` follows the arrow keys while the focus stays in the field;
  - a polite status says how many results there are, or that there are none.
- Two sites gave nothing to learn from. car.gr answered 403, and we left it alone. carwow covered
  its picker with a cookie wall.

### What follows for Ilektron

1. **One field for make and model together** (ABRP, EV Database), not a make step and then a model
   step (Chargeprice).
   - Our search already matches across make, model and version.
   - A fleet manager knows the model's name.
2. **Each row shows the figures that decide a charge**: usable kWh and DC kW, as Charging Times
   and EV Database do. Each row also shows the year.
   - 345 rows share their display name with another row.
   - Year, kWh and DC tell them all apart, except two rows of Kia e-Soul 39.2 kWh (2022). Those
     differ only in the on-board charger: one row has none recorded, the other has 11 kW.
3. **An estimate is marked on the row itself, in words.** EV Database's asterisk needs a footnote
   to be understood. We use the fleet table's dashed stroke and «εκτιμώμενη καμπύλη».
4. **Checked models and the catalogue stay apart**, as two groups, with the checked ones first.
   - There are no car photos as in ABRP: we have no licensed photos.
   - Logos exist for 23 makes only.
5. **When nothing matches, a sentence says so and says why** (ABRP says nothing).
   - There is no «missing vehicle» link, because nothing stands behind it yet.
6. **ARIA follows the APG and GOV.UK**, with the keys listed under Behaviour.

## Behaviour

**Opening and searching**
- A click, or Down on the field, opens the 23 checked models in name order, with a prompt to type.
- Typing searches the catalogue 180 ms after the last key.
  - The search asks for 21 rows, shows 20, and uses the 21st only to know that there are more.
- A checked model that matches the query always appears in the checked group, even when it falls
  outside the page of 20. It is matched in the browser by the API's own rule.

**Keys**
- Up and Down move through the rows. Alt+Down opens the list without moving.
- Enter chooses the active row.
- Escape closes the list and puts the chosen vehicle back in the field.
- Tab closes the list and moves on. In the error state, Tab goes to «Ξαναδοκιμάστε» first.
- A mouse press inside the list keeps the focus in the field, so a click chooses without closing
  the list first.

**Loading and failure**
- The grey skeleton rows appear only for the first answer. Later answers keep the old rows on
  screen until the new ones arrive (`aria-busy` on the listbox).
- When the search fails, the vehicle chosen before stays chosen, and the message names it.

**Choosing a catalogue model**
- A catalogue model, once chosen, adds a line in ink to the planner's hint. The field's
  `aria-describedby` points to that line too.
- The line says the model has not been checked by us. If its curve is estimated, it says that
  too.

## New copy, for approval

In the app this goes to `el.json` and `en.json`.

| Where | el | en |
|---|---|---|
| label | Όχημα | Vehicle |
| help (screen readers) | Γράψτε μάρκα ή μοντέλο. Με τα βέλη πάνω και κάτω κινείστε στη λίστα, με Enter επιλέγετε. | Type a make or model. Use the up and down arrows to move through the list and Enter to choose. |
| prompt | Γράψτε μάρκα ή μοντέλο για να ψάξετε σε όλο τον κατάλογο. | Type a make or model to search the whole catalogue. |
| group 1 | Ελεγμένα από εμάς | Checked by us |
| group 2 | Κατάλογος Open EV Data, χωρίς δικό μας έλεγχο | Open EV Data catalogue, not checked by us |
| row mark | εκτιμώμενη καμπύλη (as `fleet.curveEst`) | estimated curve |
| row unit | kW DC | kW DC |
| more | Βλέπετε τα πρώτα {{count}}. Γράψτε περισσότερα για να στενέψει η λίστα. | Showing the first {{count}}. Type more to narrow the list. |
| status | 1 μοντέλο. / {{count}} μοντέλα. / Ψάχνουμε… | 1 model. / {{count}} models. / Searching… |
| none | Κανένα μοντέλο για «{{query}}». | No model matches “{{query}}”. |
| none, why | Ψάχνουμε στη μάρκα, το μοντέλο και την έκδοση, όπως τα γράφει το Open EV Data. Δοκιμάστε λιγότερες λέξεις. Κάποια μοντέλα λείπουν από τον κατάλογο. | We search the make, model and version as Open EV Data writes them. Try fewer words. Some models are missing from the catalogue. |
| fail | Η αναζήτηση δεν ολοκληρώθηκε. | The search didn’t go through. |
| fail, why | Κρατάμε το όχημα που είχατε: {{name}}. | Your vehicle stays as it was: {{name}}. |
| retry | Ξαναδοκιμάστε (as `common.retry`) | Try again |
| hint, unchecked | Το {{name}} είναι από τον κατάλογο Open EV Data, χωρίς δικό μας έλεγχο. | The {{name}} comes from the Open EV Data catalogue and hasn’t been checked by us. |
| hint, estimated | Η καμπύλη φόρτισης είναι εκτιμώμενη, οπότε και τα λεπτά είναι κατά προσέγγιση. | Its charging curve is an estimate, so the minutes are approximate. |

## Brand names

Every make in the UI goes through `brandName()`. Today's map covers Skoda → Škoda,
Mercedes → Mercedes-Benz and Mini → MINI.

The counts below are of the text on each maker's site (`textContent`, with script and style
removed), read on 2026-12-23.

| Source writes | Rows | Proposed | Maker's site and what it writes |
|---|---|---|---|
| Opel / Vauxhall | 19 | **Opel** | opel.gr: «Opel» 37 times, «OPEL» 5, «Vauxhall» never. The extra rows already say «Opel». |
| Vinfast | 6 | **VinFast** | vinfastauto.eu: «VinFast» 12, «VINFAST» 6 |
| Maxus | 3 | question: **MAXUS**? | en.saicmaxus.com: «MAXUS» 60, «Maxus» 3, title «SAIC MAXUS Global». MINI is the precedent. |
| Voyah | 3 | question: **VOYAH**? | voyah-global.com: «VOYAH» 8, «voyah» 7, title «VOYAH HOMEPAGE» |
| Omoda | 1 | question: **OMODA**? | omodajaecoo.gr: «OMODA» 39, «Omoda» 3, title «Omoda & Jaecoo Ελλάδας» |
| XPENG | 14 | keep | xpeng.com: «XPENG» 17 |
| NIO | 23 | keep | nio.com: «NIO» 32 |
| Zeekr | 11 | keep | zeekr.eu: «Zeekr» 57 |
| Lucid | 11 | keep | lucidmotors.com: «Lucid» 87 |
| Hongqi | 6 | keep | hongqi-auto.com: «Hongqi» 12 |
| KGM | 1 | keep | en.kg-mobility.com: «KGM» 9 |
| SsangYong | 2 | keep | renamed KGM in 2023; the rows keep the name the source gives them |
| Sono | 1 | keep | sonomotors.com now redirects to sono-solar.com, so there is no car site to check |

## Logos

The catalogue has 65 make names: 63 from Open EV Data and 5 from the extra file, some of them in
both. «Opel» and «Opel / Vauxhall» count as two names. A logo file exists for 23 makes.

A make without a file leaves the logo slot empty, so the names still line up (see `nologo`). There
are no initials and no generic car glyph, because either would read as a logo.

This step adds no logo files. Opel, Polestar, Nissan, Ford and Fiat are still simple-icons
(question 5). Tesla and Volvo are waiting for the press-kit files.

Update 2026-12-24 (Task B, `design/mockup-car-logos-all/`): `combobox.js` now carries the makers'
own files for 62 makes, with their sizes, and the five spellings (Opel, VinFast, MAXUS, VOYAH,
OMODA), as `logos.ts` and `fleet.ts` do. Sono and e.GO Mobile are the only makes left without a
logo, so the `nologo` state types «sono». The shots in this folder are the approved ones, from before.

## What the data shows

1. **1C rows: DC kW equal to usable kWh.**
   - In 438 source rows, `dc_charger.max_power` equals `usable_battery_size` exactly, and
     `is_default_charging_curve` is false. In our table that is 426 rows; none of them is among
     the 23.
   - Their curves come in a few fixed shapes. All start flat at 1C, most of them (400) to 30, 40,
     50 or 70% charge, then step down. 403 of them end at the car's AC charger figure (11 kW in
     346 rows).
   - 276 of the 438 have a twin in the same file, with the same make, kWh and year, and a higher DC
     figure. For example:
     - Audi «e-tron 55 quattro» 2019: 86.5 kWh at 86.5 kW. Its twin «e-tron 55» gives 155 kW.
     - Audi «gt rs» 2021: 85 kWh at 85 kW. Its twin «GT RS» gives 268 kW.
     - Abarth «scorpionissima» 2023: 37.8 kWh at 37.8 kW. Its twin «500e Scorpionissima» gives
       85 kW.
   - For these cars the planner would count the minutes at 1C, far slower than the car charges.
     This is question 7, shown in `audi-1c`.
2. **The source's names.**
   - In 370 rows the model starts with a lower-case letter (leaving out e-…, i3…, iX…, bZ…, ID.).
     Examples: «etron 45», «sportbacketron 50», «edrive40», «combi xl». 269 of these 370 are also
     1C rows.
   - 18 of the 19 «Opel / Vauxhall» rows have no model name at all: «life m» 50kwh, «combi l»
     75kwh, «electric», «54kwh». Ampera-e is the only proper one.
   - The source marks Corsa-e and Mokka-e `"status": "pending", "error": "empty model name"`. The
     importer leaves them out, so «corsa» found nothing (`none`). Task A (d521986) then named four
     of the nameless Opel rows from Opel's and Vauxhall's releases: two Corsa Electric, a Mokka-e
     and a Mokka Electric. «corsa» and «mokka» now find 2 each, so the `none` shot types «ioniq 9».
3. **The 12 extra rows have no curve and no year.** In this mockup they are marked as estimated
   (question 8). Without a curve, the planner charges them at `dc_max_kw` (T3).
4. **Search and display names differ.** `search_key` is built from the make as the table stores
   it. So «Mercedes-Benz EQA» finds 0 rows while «mercedes eqa» finds 3. Škoda already works,
   because accents are folded: «Škoda enyaq» finds 26.
   - In the implementation, the key must include the display spellings of `brandName()` as well.

## Accessibility

- **axe-core 4.14.1** (WCAG 2.0/2.1 A and AA, 2.2 AA) ran on the planner form in all 13 states, at
  1440 and at 390, in Greek and in English. It found 0 violations.
  - One fix came out of it. axe flagged the scrolling wrapper as unreachable by keyboard
    (`scrollable-region-focusable`). Now the listbox itself scrolls: it is the combobox's popup,
    so axe's exception for popups applies, and the arrow keys reach every row.
- **Tab order**: the point select, then the search field, then the battery field (`soc_from`).
- **Enter** on the active row («Hyundai Kona Electric 39 kWh», 2021) puts that name in the field.

## Questions for approval

1. The design: one field, two groups, the yellow active row, the figures on the right, and the
   popup width on desktop and on the phone.
2. The new copy, in the table above.
3. The spellings: Opel and VinFast, and MAXUS, VOYAH and OMODA in capitals or not. The rest stay
   as they are.
4. The empty logo slot for makes without a file.
5. Whether to get the official files for Opel, Polestar, Nissan, Ford and Fiat, with a mockup
   first.
6. The source's broken names and the 18 Opel rows: show them as the source writes them (as here),
   or leave them out of the search.
7. The 426 1C rows:
   - mark them as estimated (`audi-1c`);
   - leave them out;
   - or show them as they are (as in the other shots).
8. The 12 extra rows with no curve: marked as estimated, as here.
