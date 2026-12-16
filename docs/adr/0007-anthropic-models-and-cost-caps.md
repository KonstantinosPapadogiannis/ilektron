# 0007. Anthropic models and cost caps

Status: Proposed. Implemented in Φ10; spending needs Κωνσταντίνος's explicit approval.

## Context
The assistant must stay inside a known budget, including for anonymous visitors.

## Decision
- `claude-sonnet-5` for the assistant, `claude-haiku-4-5-20251001` for the
  scope router and the eval judge. Newer models are adopted only after they pass
  the same eval.
- Caps: $10/day total, $1/day per user, $0.20/day per anonymous visitor,
  at most 6 tool rounds per question; eval runs take their own `--max-usd`.
- Prompt caching on the system prompt and tool definitions.
- Tokens and cost recorded per message; counters in Redis and `ai_usage_daily`.

## Consequences
- A reached cap returns problem+json `cost_cap_reached`; the UI says so plainly.
- Real cost per question is measured in Φ10 and reported, not assumed.
