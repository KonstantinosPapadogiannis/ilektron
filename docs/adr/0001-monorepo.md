# 0001. One monorepo

Status: Accepted (2026-12-16)

## Context
The API, worker, MCP server and knowledge service share settings, logging, the
problem+json shape and OCPI models. The old `ev-charging-station-monitor` repo had
none of that shared and no tests; only a few audited functions move over (plan §1.3).

## Decision
A single repo. Python 3.12 services are members of one uv workspace
(`packages/py-common`, `services/api`, `services/worker`; `services/mcp` and
`services/knowledge` join in Φ9 and Φ8) with one lockfile. The web app lives in
`apps/web` with its own pnpm lockfile. Docker Compose in `infra/` runs everything;
`make` is the entry point.

## Consequences
- One `uv.lock` pins every Python dependency; a shared change is one commit.
- Services still build as separate images from `infra/python/Dockerfile`.
- CI runs Python and web jobs separately.
