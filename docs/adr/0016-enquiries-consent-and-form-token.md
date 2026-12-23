# 0016. Enquiries: consent, honeypot, time token and rate limit

Status: Proposed. Implemented in Φ3-T5.

## Context
The plan asks for `POST /api/v1/enquiries` "with consent, rate limit, honeypot and a
time token, without third parties" (§2.4, Φ3), stored in `contact_messages` with
`consent_version` and `retention_until` (§2.3). The web form already sent a honeypot
(`website`) and the privacy note's version (`PRIVACY_NOTE_VERSION`).

## Decision
**Time token.** `GET /v1/enquiries/token` returns `{issued}.{hmac}`: the issue time in
epoch seconds and an HMAC-SHA256 of it, truncated to 128 bits. The key is derived from
the rate-limit key (`HMAC(ratelimit_key, label)`), so it needs no setting of its own and
the browser never sees it. `POST` refuses a token:
- not signed by this key, or older than 2 h: 422 `form_token_invalid`;
- younger than 3 s: 422 `form_too_fast`, with `Retry-After`;
- already used: 422 `form_token_invalid`. Its signature is kept in Redis
  (`SET NX`, until the token would expire), so each token stores one enquiry.

The web app fetches the token when the form mounts and keeps it for 90 minutes. On
`form_token_invalid` or `form_too_fast` it fetches a new one if needed, waits 3.5 s and
sends once more; any other refusal is shown as before.

A token carries no client binding. Tying it to the address would break a visitor whose
address changes between loading and sending (mobile networks); the rate limit already
counts per client.

**Consent.** The body carries `consent: true` (the ticked checkbox) and
`consent_version`. Without the first: 422 `consent_required`. A version not in
`CONSENT_VERSIONS` (`enquiries/router.py`): 422 `unknown_consent_version`. A new version
of the privacy note is added there before the web app sends it. The full consent
register (`consents`, `/v1/consents`) is Φ7; until then the version lives on the row.

**Honeypot.** A filled `website` gets the same 204 as a stored enquiry, and nothing is
stored, so the answer tells a bot nothing. The token is spent first, so a bot cannot
probe with one token.

**Order of checks.** Rate limit (router dependency) → body validation → consent →
email (`invalid_email`, which the form shows on the field) → token → honeypot → insert.

**Rate limit.** A third policy, `enquiry`: 5 per client per hour (`ratelimit.py`).
Refused and invalid requests count too. A person sends one enquiry, perhaps a
correction.

**What is stored.** The form's fields, the locale, `consent_version`, `received_at`
(the `Now` clock) and `retention_until = received_at + 365 days`. No address, user
agent or token. The 365 days are provisional (brief/legal.md §5, open question on
retention); the job that deletes past `retention_until` is Φ7's `retention.py`.

**No third parties.** No captcha service, no email provider: the enquiry is only stored.

## Consequences
- Without `ILEKTRON_RATELIMIT_KEY`, a restart (each `--reload` in dev) invalidates every
  issued token as well as the counts; the web app recovers with one retry.
- While Redis is down, the limit and the single-use check fail open; the signature and
  the age checks still hold.
- A sender is not notified and nobody is emailed yet; reading enquiries is an admin
  feature for later.
- A legitimate sender who fails server validation five times in an hour is locked out
  until the window ends.
