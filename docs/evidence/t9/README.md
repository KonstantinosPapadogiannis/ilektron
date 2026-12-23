# T9 evidence: the whole home page, checked

Captured 2026-12-17, headless Chromium 1255 with SwiftShader, against the dev stack behind Caddy
on :8740. Three passes over the home page:

- **accessibility-review** (WCAG 2.1 AA, plus 2.2's 2.4.11 and 2.5.8 where noted): axe-core 4.14
  with the `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa` rules, a Tab walk from the top, target
  sizes, headings, landmarks, alt text, running animations, overflow, the accessibility tree;
  contrast that axe could not decide was measured by hand.
- **vercel-web-design-guidelines**: the Web Interface Guidelines read against the components and
  styles (findings below as `file:line`).
- **Playwright**: the matrix el / en × 1440 / 390 × live / loading / fail / fixture, plus 320
  and reduced motion, and browser checks of the four questions the T9 brief asked.

The audit is `design/tools/audit.cjs` (new). It needs axe-core, which is not a dependency of the
app: `AXE=/path/to/axe-core/axe.min.js node design/tools/audit.cjs <width> <prefix> [--fixture]
[--path=/en] [--hold=/a,/b] [--fail=/a,/b] [--reduce]`. It writes `<prefix>-audit.json` and the
page's accessibility tree to `<prefix>-aria.yml`. The fixture it shares with `shot-home.cjs` now
lives in `design/tools/fixture.cjs`.

States: **live** is the page as it is today (the Φ3 endpoints answer 404); **loading** holds
`/handover/points`, `/vehicles`, `/stations/summary`, `/networks`, `/meta` pending; **fail**
answers them 500; **fixture** serves the realistic data in `fixture.cjs`.

## The four questions from the brief

### (α) «Πλάνο» on the board or a model name in the fleet table, when no plan can be made

Before: the click went to the planner's imperative `plan()`, which set its message and returned;
the slip did not move, so nothing visible happened where the reader was.

Now (`apps/web/src/components/Planner/Planner.tsx`, `showWhy`, `plan`): a plan the reader asked
for that cannot go ahead says why and moves the focus to it, and the browser scrolls it into
view. The message is rendered first (`flushSync`) so a screen reader hears it before the focus
lands.

| Why no plan | Focus goes to |
|---|---|
| battery levels invalid (out of range, or target not above current) | the first invalid battery field |
| a list failed to load | the planner's «Ξαναδοκιμάστε» |
| a list failed and its automatic retry is still running (retry button disabled) | the list that did load (the other one reads «Φορτώνουν…») |
| a list is still loading | the point select |
| «Η τοποθεσία μου» denied, or outside Greece | the point select |

Plans set off by the page itself (first load, a changed field) do not move the focus.

| File | What it shows |
|---|---|
| `a1-soc-1440.png`, `a1-soc-390.png` | battery 80 → 20, then «Πλάνο» on the board: focus on «Μπαταρία τώρα» (black ring), the alert «Ο στόχος πρέπει να είναι πάνω από τη μπαταρία τώρα.» under the button. The same from a fleet model name (logged, same result) |
| `a2-vehicles-fail-1440.png`, `a2-vehicles-fail-390.png` | `/vehicles` answers 500 (after the two automatic retries): «Πλάνο» on the board puts the focus on «Ξαναδοκιμάστε» |

Tests: 4 new in `Planner.test.tsx` («a plan asked for from another section that cannot go ahead»).

### (β) The fleet curve had no text of its own

Before: the sparkline was `aria-hidden`, so a screen reader heard the battery, the max DC and the
time, never the shape of the curve, which is the section's point («κάθε μοντέλο φορτίζει
αλλιώς»).

Now: the SVG is `role="img"` with a sentence of the kW it draws at the plan's SoC window and its
middle, e.g. «Ισχύς DC: 145 kW στο 20%, 145 kW στο 50%, 81 kW στο 80%». The numbers come from the
same curve the line is drawn from (`curveSamples` in `apps/web/src/lib/charging.ts`), so the text
cannot disagree with the picture. A model without DC keeps an `aria-hidden` blank. From the
accessibility tree (fixture, el, 1440):

```yaml
- 'cell "Ισχύς DC: 145 kW στο 20%, 145 kW στο 50%, 81 kW στο 80%"':
  - 'img "Ισχύς DC: 145 kW στο 20%, 145 kW στο 50%, 81 kW στο 80%"'
```

New copy, awaiting approval: `fleet.curveText`, el «Ισχύς DC: {{kw1}} kW στο {{soc1}}%, …», en
"DC power: {{kw1}} kW at {{soc1}}%, …". Screen readers only; nothing on screen changes.
Approved unchanged on 23/12/2026.

### (γ) The `#fleet` title breaks into 3 lines on /en at 1440

Measured (h2 lines / column width / font size):

| Width | `#points` el / en | `#fleet` el / en | `#drivers` el / en |
|---|---|---|---|
| 1440 | 3 / 3 (384 px, 66 px) | 2 / **3** (480 px, 69 px) | 3 / 3 (480 px, 66 px) |
| 1280 | 2 / 3 | 2 / 2 | 3 / 3 |
| 1024 | 2 / 3 | 2 / 2 | 3 / 3 |
| 390 | 2 / 2 | 2 / 2 | 2 / 3 |

Decision: **no change**. The English title is the approved mockup's text, in the approved column
and size; three lines is what `#points` and `#drivers` already do at 1440 in both languages, and
in `fleet-en-1440.png` the text column still ends level with the photo. Fitting it into two lines
would mean a smaller size or a wider column for one language only, a departure from the mockup
for no reader's gain.

### (δ) The privacy-note link leaves the page and drops what was typed

Before: the form is uncontrolled and the note is another route, so going there and back
re-mounted the form empty.

Now (`apps/web/src/components/Contact/Contact.tsx`): what is typed is kept in `sessionStorage`
(this tab only, key `ilektron:enquiry-draft`) on every change, read back when the form mounts,
and dropped once the enquiry is sent. The consent box is **not** kept: it is ticked anew, after
reading the note. Storage that throws or holds junk is ignored. The link stays a same-tab link
(a new tab would also have worked, but the draft covers the back button, a reload and a closed
tab restored).

| File | What it shows |
|---|---|
| `d-draft-back-1440.png`, `d-draft-back-390.png` | typed name, email and message, ticked consent, clicked «σημείωση απορρήτου» (to `/legal/privacy`), pressed Back: the three fields are back, consent unticked. The values are test input |

The browser put the reader back near the form (1440: `#contact` top at 582 px in the viewport;
390: inside the form). Tests: 2 new in `Contact.test.tsx`, and the send test now checks the draft
is gone.

## Accessibility audit

**Standard:** WCAG 2.1 AA | **Date:** 2026-12-17

### Summary

| Run | axe violations | axe passes | Tab stops | Stops partly covered | Under 24 px | Running animations (groups) | Overflow | Page errors | Images without alt |
|---|---|---|---|---|---|---|---|---|---|
| `live-el-1440` | 0 | 34 | 44 | 0 | 1 | 0 | 0 | 0 | 0 |
| `live-el-390` | 0 | 34 | 38 | 0 | 1 | 0 | 0 | 0 | 0 |
| `live-en-1440` | 0 | 34 | 44 | 0 | 1 | 0 | 0 | 0 | 0 |
| `live-en-390` | 0 | 34 | 38 | 0 | 1 | 0 | 0 | 0 | 0 |
| `loading-el-1440` | 0 | 34 | 38 | 0 | 1 | 46 | 0 | 0 | 0 |
| `loading-el-390` | 0 | 34 | 32 | 0 | 1 | 43 | 0 | 0 | 0 |
| `loading-en-1440` | 0 | 34 | 38 | 0 | 1 | 46 | 0 | 0 | 0 |
| `loading-en-390` | 0 | 34 | 32 | 0 | 1 | 43 | 0 | 0 | 0 |
| `fail-el-1440` | 0 | 34 | 44 | 0 | 1 | 0 | 0 | 0 | 0 |
| `fail-el-390` | 0 | 34 | 38 | 0 | 1 | 0 | 0 | 0 | 0 |
| `fail-en-1440` | 0 | 34 | 44 | 0 | 1 | 0 | 0 | 0 | 0 |
| `fail-en-390` | 0 | 34 | 38 | 0 | 1 | 0 | 0 | 0 | 0 |
| `fixture-el-1440` | 0 | 38 | 70 | 1 | 13 | 0 | 0 | 0 | 0 |
| `fixture-el-390` | 0 | 38 | 64 | 0 | 12 | 0 | 0 | 0 | 0 |
| `fixture-en-1440` | 0 | 38 | 70 | 1 | 13 | 0 | 0 | 0 | 0 |
| `fixture-en-390` | 0 | 38 | 64 | 0 | 12 | 0 | 0 | 0 | 0 |
| `fixture-el-320` | 0 | 38 | 64 | 0 | 12 | 0 | 0 | 0 | 0 |
| `reduce-el-390` | 0 | 38 | 64 | 0 | 12 | 0 | 0 | 0 | 0 |
| `reduce-loading-el-390` | 0 | 34 | 32 | 0 | 1 | 0 | 0 | 0 | 0 |

Runs `<state>-<lang>-<width>`; `reduce-*` with `prefers-reduced-motion: reduce`. axe ran the
WCAG 2.0/2.1 A and AA rules. «Stops partly covered» is a Tab stop whose ring is under another
element; the one in fixture at 1440 is the map canvas (finding 5). «Under 24 px» is always the
© OpenStreetMap link, plus in fixture the fleet model names (finding 6). «Running animations» counts
groups of the same animation on the same kind of element, while the page waits: the shimmer and
breathing of the ghost rows. With reduced motion, the same loading page runs none
(`reduce-loading-el-390`).

**Issues found:** 9 | **Critical:** 0 | **Major:** 4, all fixed (1, 4, 7, 8) | **Minor:** 5, one fixed (9), four noted (2, 3, 5, 6)

### Findings

#### Perceivable

| # | Issue | WCAG | Severity | Outcome |
|---|---|---|---|---|
| 1 | The fleet curve had no text alternative | 1.1.1 | Major | Fixed, see (β) |
| 2 | Units are separate spans, so a row reads «47kWh», «130kW» without a space | 1.3.1 | Minor | Noted, not changed: the unit is in the name, only the space is missing |
| 3 | Network logos in the slip and the networks table have no `width`/`height` | (CLS, not WCAG) | Minor | Noted; logos differ in aspect ratio and sit in a box whose height is set in CSS (slip row min 28 px, networks 112×32), so nothing below moves when they load |

#### Operable

| # | Issue | WCAG | Severity | Outcome |
|---|---|---|---|---|
| 4 | «Πλάνο» / model name gave no visible response when no plan could be made | 3.2 / 2.4.3 | Major | Fixed, see (α) |
| 5 | Tab onto the map (1440, fixture): the canvas is tall, so its top edge sits under the sticky header while the rest is on screen | 2.4.11 (2.2) | Minor | Passes: the control is not entirely hidden, and its ring shows on the other three sides |
| 6 | Model names in the fleet table are 21 px high; the © OpenStreetMap link is 15 px high | 2.5.8 (2.2) | Minor | Pass by the spacing exception: the names are 88 px apart at 1440 and 142 px at 390, and no other control is within 24 px of the link |
| 9 | The consent label (the checkbox's target) was 23 px high on /en at 1440, where its text fits on one line | 2.5.8 (2.2) | Minor | Fixed: `min-height: 24px` on the label (`Contact.module.css:26`); re-audited, el and en, 24 px or more |

Every other control is 24 px or more. Under 44 px (2.5.5, AAA, not targeted): the wordmark
(31 px high), header nav links (35), EL / EN (34), map zoom (34×34), footer links (33).

#### Understandable

| # | Issue | WCAG | Severity | Outcome |
|---|---|---|---|---|
| 7 | Typed input lost after reading the privacy note | 3.3 (usability) | Major | Fixed, see (δ) |

#### Robust

| # | Issue | WCAG | Severity | Outcome |
|---|---|---|---|---|
| 8 | axe `label-content-name-mismatch` (serious), on every page state: the header wordmark's visible text was «ılektron» (dotless ı, U+0131), not contained in its name «ilektron, αρχική» | 2.5.3 | Major | Fixed: the text is now a plain «i» painted see-through, with the dotless glyph drawn over it by CSS (`content: "ı" / ""`). Speech input, find-in-page and copy now get «ilektron»; the pixels are unchanged (`wordmark-vs-reference.png`: top the app, bottom `design/reference-desktop-full.png`, 0 pixels differ at 8% fuzz) |

### Color contrast

axe passed everything it could measure. The elements it left undecided (text on the yellow slip
through its dashed `::before`, selects with a chevron background image, the sticker over the
photo, the map attribution, the pins, and the see-through «i», which is never painted) were
measured by hand against the nearest solid background:

| Element | Foreground | Background | Ratio | Required | Pass |
|---|---|---|---|---|---|
| Slip terms (dt), 12.5 px | #423600 | #ffd000 | 8.1:1 | 4.5:1 | ✅ |
| Slip values (dd) | #000000 | #ffd000 | 14.27:1 | 4.5:1 | ✅ |
| Slip note, 13 px | #382e00 | #ffd000 | 9.18:1 | 4.5:1 | ✅ |
| Hero sticker | #000000 | #ffd000 | 14.27:1 | 4.5:1 | ✅ |
| Map pin number | #000000 | #ffd000 | 14.27:1 | 4.5:1 | ✅ |
| Map attribution | #000000 | #eeeff0 | 18.24:1 | 4.5:1 | ✅ |
| Selects, inputs | #000000 | #ffffff | 21:1 | 4.5:1 | ✅ |
| Labels, hints, meta, «προαιρετικό», «εκτιμώμενη καμπύλη» (`--kerb`) | #55585c | #ffffff | 7.15:1 | 4.5:1 | ✅ |
| Board column heads, footer headings | #b9bbbe | #000000 | 10.91:1 | 4.5:1 | ✅ |
| Footer links | #ffffff | #000000 | 21:1 | 4.5:1 | ✅ |
| Field border (`--field`) | #84878b | #ffffff | 3.6:1 | 3:1 (1.4.11) | ✅ |
| Invalid field border (`--error`) | #a1120c | #ffffff | 8.06:1 | 3:1 | ✅ |
| Focus ring, 3 px | #000000 | #ffffff / #ffd000 | 21:1 / 14.27:1 | 3:1 | ✅ |

### Keyboard navigation

Tab stops from the top of the page to the footer: live and fail 44 at 1440, 38 at 390; loading
38 / 32 (the same less the six «Ξαναδοκιμάστε», one per failed list); fixture 70 / 64 (the slip's links, the map, ten board rows, the fleet
names). The six fewer stops at 390 are the header nav and its «Ζητήστε παρουσίαση», which are
not shown at that width.

| Element | Tab | Enter / Space | Escape | Arrows |
|---|---|---|---|---|
| Skip link | first stop | to the planner (`#plan`) | – | – |
| Header nav, CTA, EL/EN | in order | follow / switch language (`aria-pressed`) | – | – |
| Planner selects and battery fields | in order | native | native | native (select, number) |
| «Βρες φορτιστή» | after the fields | plan; focus to the slip | – | – |
| Slip «Οδηγίες» links | in rank order | Google Maps, new tab | – | – |
| Map canvas | after the list | – | – | pan; + / − zoom (named in its label) |
| Board «Πλάνο», fleet model names | in row order | plan, or focus to why not (α) | – | – |
| Retry buttons | where the failure is said | refetch; disabled while it runs | – | – |
| Contact fields, fleet-size radios, consent | in order | native; on send, focus to the first error | – | radios: native |

Every stop showed a focus ring; none was off screen; only the map canvas was partly covered (5).
With reduced motion, no animation runs.

### Screen reader

From the accessibility trees (`*-aria.yml`, not committed; regenerate with the audit):

| Element | Announced as | Issue |
|---|---|---|
| Header wordmark | link «ilektron, αρχική» | – (was the label-in-name mismatch) |
| Points board | table «Φορτιστές ανά σημείο παράδοσης», busy while loading | – |
| Fleet curve | img «Ισχύς DC: 145 kW στο 20%, …» | – (was hidden) |
| Board / fleet plan buttons | button «Πλάνο φόρτισης για <name>» | – |
| Planner failure | alert with the message; the retry right after it | – |
| Loading / failed sections | `aria-busy` on the table, one polite message per failure | – |
| Contact sent | status «Το λάβαμε», focused | – |

## Web Interface Guidelines

```text
## apps/web/index.html
apps/web/index.html:8 - theme-color #000000 vs a white page and header → #ffffff (fixed)

## apps/web/src/components/Contact/Contact.tsx
Contact.tsx:184 - email input lacked spellCheck={false} (fixed)
Contact.module.css:26 - consent label 23 px high on /en at 1440 → min-height: 24px (fixed, see 9)
Contact.tsx:169 - leaving with unsaved input: the draft is kept instead of a beforeunload warning (fixed, δ)

## apps/web/src/components/Wordmark/Wordmark.tsx
Wordmark.tsx:11 - visible text not in the link's name (fixed, see 8)
Wordmark.tsx:11 - brand name without translate="no" (open, minor)

## apps/web/src/components/Networks/Networks.tsx, Slip/Slip.tsx
Networks.tsx:31, Slip.tsx:242 - logo <img> without width/height (no change, see 3)

## apps/web/src/styles/global.css
global.css:2 - scroll-padding-top: 80px on html covers the anchor offset (✓ instead of scroll-margin-top)
global.css:48 - prefers-reduced-motion stops every animation (✓, checked in the browser)
no touch-action: manipulation (open, minor; no tap delay with width=device-width)

## apps/web/src/components/Slip/Slip.module.css
Slip.module.css:2 - outline: none on the section: a tabindex=-1 focus target after a plan, not a control (✓)

## Content & Copy
English headings stay in sentence case as in the approved mockup (✓, deliberate)
"…" everywhere, no "..." (✓); numbers through Intl (formatNumber) (✓); no autoFocus, no paste blocking, no zoom lock (✓)
```

## Screenshots of the states

Full pages, taken in 4000 px slices and stacked (`shot-home.cjs` now does this: one Chromium
full-page shot taller than about 8192 px repeated the top of the page below that line).

| File | What it shows |
|---|---|
| `states-1440.png` | el at 1440, scaled to 25%, side by side: fixture, live, loading, fail. Fixture values are the realistic test data of `fixture.cjs`, not live data |
| `states-390.png` | the same at 390, scaled to 50% |
| `fleet-el-1440.png`, `fleet-en-1440.png` | the `#fleet` section in both languages at 1440 (fixture), for (γ) |
| `a1-*`, `a2-*`, `d-*` | the browser checks of (α) and (δ), described above |
| `wordmark-vs-reference.png` | the header wordmark after finding 8, against the reference |

Every file has been quantized to 256 colours and is under 1 MB.

## Checks

- `pnpm vitest run`: 17 files, 196 tests passed. `pnpm typecheck`: clean. `pnpm build`: built
  (the existing note that the map chunk is over 500 kB).
- No page errors in any run; horizontal overflow 0 at 1440, 390 and 320.
