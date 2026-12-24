#!/usr/bin/env bash
# How the slip's hours tag reads for every visible location of the dev database: the API's
# weekly_hours, then the web's weekGroups on its periods. Writes hours.txt next to this file.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../../.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT

# 1. The registry's opening_times of every location the API shows.
docker exec ilektron-db-1 psql -U ilektron -d ilektron -At -c "
  SELECT json_agg(json_build_object('id', id, 'opening_times', opening_times) ORDER BY id)
  FROM locations WHERE publish AND NOT is_test AND removed_at IS NULL" > "$WORK/locations.json"

# 2. The API's reading of each week.
(cd "$ROOT" && uv run --quiet python - "$WORK/locations.json" "$WORK/weeks.json") <<'PY'
import json, sys
from ilektron_api.domain.ranking.hours import weekly_hours
rows = json.load(open(sys.argv[1]))
out = []
for row in rows:
    week = weekly_hours(row["opening_times"])
    if week is None:
        out.append({"id": row["id"], "kind": "none", "regular": []})
    elif week.always:
        out.append({"id": row["id"], "kind": "always", "regular": []})
    else:
        out.append({"id": row["id"], "kind": "regular",
                    "regular": [{"weekday": p.weekday, "begin": p.begin, "end": p.end} for p in week.regular]})
json.dump(out, open(sys.argv[2], "w"))
PY

# 3. The web's weekGroups, run by Node on byte copies of hours.ts and format.ts (only the
#    import path of format.ts is made relative).
sed 's#"@/lib/format"#"./format.ts"#' "$ROOT/apps/web/src/lib/hours.ts" > "$WORK/hours.ts"
cp "$ROOT/apps/web/src/lib/format.ts" "$WORK/format.ts"
cat > "$WORK/run.ts" <<'TS'
import { readFileSync } from "node:fs";
import { weekGroups, type DayGroup } from "./hours.ts";

type Week = { id: string; kind: "none" | "always" | "regular"; regular: { weekday: number; begin: string; end: string }[] };
const weeks: Week[] = JSON.parse(readFileSync(process.argv[2]!, "utf8"));
const count = (kind: Week["kind"]) => weeks.filter((w) => w.kind === kind).length;
console.log(`Visible locations: ${weeks.length}`);
console.log(`  hours null (no week, or a period that cannot be read): ${count("none")}`);
console.log(`  always (twentyfourseven, or a whole week of periods): ${count("always")}  -> «Ανοιχτό 24/7»`);
console.log(`  regular periods: ${count("regular")}  -> «Ωράριο …»`);

const regular = weeks.filter((w) => w.kind === "regular");
// A group as the tag reads it, «Δευ–Παρ 08:00–14:00, 17:00–21:00», or «07:00–23:00» when all seven days
// keep the same hours; the slip joins the groups with «·».
const text = ({ days, periods }: DayGroup) => `${days ? `${days} ` : ""}${periods.join(", ")}`;
// The pieces the slip never breaks (Slip.tsx, HoursTag): the days with their first period, then each
// further period; a comma after each but a group's last, a no-break space and «·» after a group but the last.
const pieces = (groups: DayGroup[]) => groups.flatMap(({ days, periods }, i) => periods.map((period, j) =>
  `${j === 0 && days ? `${days} ${period}` : period}${j < periods.length - 1 ? "," : i < groups.length - 1 ? "\u00a0·" : ""}`));
const split = regular.map((w) => ({ id: w.id, el: weekGroups(w.regular, "el"), en: weekGroups(w.regular, "en") }));
const tags = split.map((w) => ({ id: w.id, el: `Ωράριο ${w.el.map(text).join(" · ")}`, en: `Hours ${w.en.map(text).join(" · ")}` }));
console.log(`  of which the same hours every day, written without the days: ${split.filter((w) => w.el.length === 1 && w.el[0]!.days === null).length}`);
const byGroups = new Map<number, number>();
for (const w of split) byGroups.set(w.el.length, (byGroups.get(w.el.length) ?? 0) + 1);
console.log("\nGroups of days in the tag (el):");
for (const [n, c] of [...byGroups].sort((a, b) => a[0] - b[0])) console.log(`  ${n}: ${c}`);

const lengths = tags.map((t) => [...t.el].length).sort((a, b) => a - b);
const pct = (p: number) => lengths[Math.min(lengths.length - 1, Math.floor((p / 100) * lengths.length))];
console.log(`\nTag length in characters (el): median ${pct(50)}, p90 ${pct(90)}, p99 ${pct(99)}, max ${lengths.at(-1)}`);

const common = new Map<string, number>();
for (const t of tags) common.set(t.el, (common.get(t.el) ?? 0) + 1);
console.log("\nCommonest tags (el):");
for (const [tag, c] of [...common].sort((a, b) => b[1] - a[1]).slice(0, 8)) console.log(`  ${c} × ${tag}`);

console.log("\nLongest tags (el, then en):");
for (const t of [...tags].sort((a, b) => [...b.el].length - [...a.el].length).slice(0, 5))
  console.log(`  ${t.id}\n    ${t.el}\n    ${t.en}`);

const several = split.filter((w) => w.el.some((group) => group.periods.length > 1)).length;
console.log(`\nWeeks with a day of two periods or more: ${several}`);
for (const lang of ["el", "en"] as const) {
  const [longest] = split.flatMap((w) => w[lang].map((group) => ({ id: w.id, group: text(group) }))).sort((a, b) => [...b.group].length - [...a.group].length);
  console.log(`Longest group of days (${lang}): ${[...longest!.group].length} characters, «${longest!.group}», ${longest!.id}`);
  console.log(`  its week: ${split.find((w) => w.id === longest!.id)![lang].map(text).join(" · ")}`);
}
for (const lang of ["el", "en"] as const) {
  const [longest] = split.flatMap((w) => pieces(w[lang]).map((piece) => ({ id: w.id, piece }))).sort((a, b) => [...b.piece].length - [...a.piece].length);
  console.log(`Longest piece the slip keeps on one line (${lang}): ${[...longest!.piece].length} characters, «${longest!.piece.replace("\u00a0", " ")}», ${longest!.id}`);
}

const overnight = regular.filter((w) => w.regular.some((p) => p.end < p.begin && p.end !== "00:00")).length;
console.log(`\nWeeks with a period past midnight: ${overnight}`);
TS
node --experimental-strip-types --no-warnings "$WORK/run.ts" "$WORK/weeks.json" > "$HERE/hours.txt"
cat "$HERE/hours.txt"
