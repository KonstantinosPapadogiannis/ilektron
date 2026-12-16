# 0010. MCP auth with personal access tokens

Status: Proposed. Implemented in Φ9.

## Context
The same MCP server serves our assistant and external clients (Claude Code,
Claude Desktop). OAuth 2.1 with dynamic client registration, as the MCP spec
describes, is about a day of work.

## Decision
Personal access tokens per user (`access_tokens`: prefix, hash, scopes, org,
revocation) sent as a Bearer header. Anonymous callers get the public read tools
only, rate limited. Every call is written to `audit_log`. Write tools return a
confirmation card that expires after 15 minutes and is confirmed with
`confirm_action`.

## Consequences
- Works today with `claude mcp add --transport http ... --header "Authorization: Bearer ..."`.
- OAuth 2.1 is P1 and will supersede this ADR.
