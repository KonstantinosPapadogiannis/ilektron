# Map glyphs and sprites

Self-hosted copies of the assets the Protomaps basemap style asks for, so the slip map
loads nothing from third-party hosts. Fetched 2026-12-17 from
<https://protomaps.github.io/basemaps-assets/> (repository `protomaps/basemaps-assets`).

| Path | What | Licence |
|---|---|---|
| `fonts/Noto Sans {Regular,Medium,Italic}/*.pbf` | Glyph ranges for Latin, Latin Extended, Greek, Greek Extended, Cyrillic and punctuation | SIL Open Font License 1.1, `fonts/OFL.txt` |
| `sprites/white*.{json,png}` | Spritesheet v4, `white` flavour, 1x and 2x | MIT (derived from tangrams/icons, © 2017 Mapzen), `sprites/LICENSE.md` |

Ranges not listed here (CJK, Arabic, Devanagari and so on) are not shipped; MapLibre skips
labels it has no glyphs for.
