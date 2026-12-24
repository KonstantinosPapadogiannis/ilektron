// Writes the el/en copy table of design/mockup-map-station into its README, between the copy markers.
//   node design/tools/copy-table.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { COPY } from '../mockup-map-station/copy.js';

const file = new URL('../mockup-map-station/README.md', import.meta.url);
const cell = (s) => s.replaceAll('|', '\\|');
const rows = (approved) => Object.entries(COPY).filter(([, v]) => (v[2] === 'approved') === approved)
  .map(([k, [el, en]]) => `| \`${k}\` | ${cell(el)} | ${cell(en)} |`).join('\n');
const table = (list) => `| Key | el | en |\n|---|---|---|\n${list}`;
const text = `<!-- copy -->\n### New, for approval\n\n${table(rows(false))}\n\n### Already approved, reused as is\n\n${table(rows(true))}\n<!-- /copy -->`;
const readme = readFileSync(file, 'utf8');
writeFileSync(file, readme.replace(/<!-- copy -->[\s\S]*<!-- \/copy -->/, () => text));
console.log(`${Object.keys(COPY).length} strings`);
