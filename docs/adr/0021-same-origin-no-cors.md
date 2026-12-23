# 0021. One origin, no CORS middleware

Status: Accepted. Decided at the close of Φ3 (23/12/2026).

## Context
The plan asks for "CORS μόνο για τη δική μας προέλευση" (§2.7, Ασφάλεια, and Φ3). CORS
is a browser rule: a script on a page of one origin may read a response from another
origin only if that response says so with `Access-Control-Allow-Origin`. A request that
is not "simple", such as a JSON POST, is preceded by a preflight `OPTIONS`, and the
browser stops if the preflight does not allow it.

Ilektron's browser traffic has one origin. Caddy at :8740 sends `/api/*` to the API
(`handle_path`, 127.0.0.1:8710) and everything else to the web app (Vite at
127.0.0.1:5273 in dev). The web client calls the relative base `/api/v1`
(`apps/web/src/lib/api/client.ts`), and Vite has no proxy of its own, so every call our
page makes is same-origin and CORS never applies to it.

## Decision
**No CORS middleware in the API, and no `Access-Control-*` header in Caddy.** "Only our
origin" is then the browser's default. A page of another origin can still send a simple
GET, but its script cannot read the answer. A JSON POST does not get past the preflight,
which answers 405 with no `Access-Control-Allow-*`.

**Clients that are not browsers are not affected.** curl, a server calling the API and
MCP clients such as Claude Code are processes, not pages, and the browser rule does not
apply to them. What limits them is the rate limit of ADR 0015.

**If a page of another origin ever has to call the API**, it gets an explicit allow-list,
not `*`:
- exact origins, with no wildcard and no pattern;
- only the methods and headers that page needs;
- no credentials unless an ADR allows them;
- a test that the listed origin gets the header and any other origin still gets none.

The allow-list goes in the API (Starlette's `CORSMiddleware` with `allow_origins=[...]`),
not in Caddy, so the API's tests see it. Φ9 may need it: if the MCP Inspector, or any
other page, has to reach `/mcp` straight from the browser instead of through a process,
that is this case.

## Consequences
- The CSP is the other half: `connect-src 'self'` (report-only in dev, enforced in the
  demo build) stops our own page from calling another origin.
- Dev behaves like the demo only through Caddy. Opened on Vite's own port, the web app
  finds no API at `/api`.
- CORS is not a CSRF defence. A page of another origin can still send a simple POST (a
  form, or `text/plain`) with no preflight. That matters once there are cookies, with the
  accounts of Φ6. For enquiries it is already covered: the POST needs a form token, and
  the foreign page cannot read the token's response.
- A preflight gets 405 `method_not_allowed` without an `Allow` header. That gap is in
  `_http` of `errors.py`, which drops the headers of an HTTPException, and is out of
  scope here.
- Nothing in the code holds the absence of the header. The live check of the Φ3 close
  shows it once (`docs/evidence/f3-close/live.txt`, §8): a GET with
  `Origin: https://example.org`, the preflight from that origin and a GET from our own
  origin, none with an `Access-Control-*` header. The allow-list, if it comes, comes
  with its test.
