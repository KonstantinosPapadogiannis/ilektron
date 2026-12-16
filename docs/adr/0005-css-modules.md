# 0005. CSS Modules with global tokens

Status: Accepted (2026-12-16)

## Context
The approved mockup (`design/mockup-approved/`) is hand-written CSS with custom
properties on `:root`. The target is pixel parity at 1440 and 390 px.

## Decision
`src/styles/tokens.css` copies the mockup's `:root` tokens; `global.css` holds the
few shared classes (`.wrap`, `.btn`); every component has a `*.module.css`.
No Tailwind, no CSS-in-JS.

## Consequences
- Mockup rules port almost 1:1, which keeps the visual comparison honest.
- Class names are scoped; shared primitives stay deliberately few.
