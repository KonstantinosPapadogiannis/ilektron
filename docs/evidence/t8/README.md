# T8 evidence: the contact form

Captured 2026-12-17 with `design/tools/shot-contact.cjs` (new; walks `#contact` through its
states) and `design/tools/shot-home.cjs` (now also crops `#contact`), headless Chromium 1255
with SwiftShader, against the dev stack behind Caddy on :8740. The design is «Πείτε μας για τον
στόλο σας» from `design/mockup-approved/`. Only `/enquiries` is stubbed in the state shots; the
name and address typed into the form are test input.

Departures from the mockup, decided by Κωνσταντίνος on 17/12:

- A required, unchecked consent checkbox above the button, linking to the privacy note
  (`/legal/privacy`, `/en/legal/privacy`; the draft page itself ships with the legal pages).
  The body carries `consent_version` (`PRIVACY_NOTE_VERSION` in `apps/web/src/lib/privacy.ts`)
  for the API to store in `consents`.
- A honeypot field `website`, off screen, `aria-hidden`, `tabindex=-1`, labelled.
- A 429 gets its own message (rate limit). Its wording, the consent wording and the honeypot
  label are new copy awaiting approval. All three were approved on 23/12/2026: the
  consent wording in a revised form (ADR 0016), the other two unchanged.

| File | State |
|---|---|
| `live-1440-contact.png` | the form as the live page shows it (it needs no data to render) |
| `contact-invalid-1440.png`, `-390.png`, `-en-1440.png` | sent empty: name, email and consent marked, each message tied to its field with `aria-describedby`, focus on the name field |
| `contact-sending-1440.png`, `-390.png` | `/enquiries` never answers: the button reads «Αποστολή…», is `aria-disabled` and keeps the focus (a `disabled` button dropped it to `<body>`); the form is `aria-busy`; the status says it to screen readers only |
| `contact-error-1440.png`, `-390.png` | 500: the mockup's «Δεν στάλθηκε…» in the live status, typed values kept, button usable again, focus still on it |
| `contact-rate-1440.png`, `-390.png` | 429: the rate-limit message |
| `contact-sent-1440.png`, `-390.png`, `-en-1440.png` | 204: the form is replaced by the yellow note «Το λάβαμε», `role=status`, focused. At 390 the page grows shorter, so the sticky header lands over the photo in the clipped shot; on the page it sits where it always does |
| `contact-390.png`, `reference-vs-app-390.png` | the form at 390; left the approved mockup (`design/reference-mobile-full.png`, y 10443), right the app |

Every run: horizontal overflow 0, no page errors, no console errors from the form.

## Against the reference

`compare -metric AE -fuzz 8%`, same size crops, from the section's top down to the textarea
(everything below moves down by the consent row, which the mockup does not have):

| Crop | Reference | Pixels that differ |
|---|---|---|
| `#contact`, 1440×790 | desktop, y 7399 | 68 of 1,137,600 (0.006%) |
| `#contact`, 390×880 | mobile, y 10443 | 11,153 of 343,200 (3.2%) |

At 390 the photo is 16:10 of 358 px, 223.75 px high, and rounds 1 px differently from the
reference, so everything under it sits 1 px off; the diff image is outlines only.
The fleet-size buttons follow the mockup's 560 px rule: four equal columns in one row.

## Tests

`apps/web/src/components/Contact/Contact.test.tsx` (7 tests): labels on every field, the
unchecked consent and its link per language, the honeypot hidden and untabbable; errors tied to
fields and the first one focused, nothing sent; the exact POST body with `consent_version` and
an empty `website`; the sending state (no second POST on a second click); a 500 and a 429
announced with the values kept; a 422 `invalid_email` put on the email field.
`pnpm vitest run`: 186 passed; `pnpm typecheck` and `pnpm build` clean.

## For Φ3

`POST /api/v1/enquiries` with `{name, company, email, phone, fleet_size, message, locale,
consent_version, website}`. Answer 201/204 on success; drop silently (still 2xx) when `website`
is not empty; 429 with a rate limit; 422 with `code: "invalid_email"` for an address it
rejects. Store the consent with its version in `consents`, and notify.
