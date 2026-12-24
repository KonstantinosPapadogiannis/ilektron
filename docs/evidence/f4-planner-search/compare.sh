#!/usr/bin/env bash
# Task C: the built vehicle search against its approved shots, pixel by pixel.
# usage: AXE=…/axe.min.js bash docs/evidence/f4-planner-search/compare.sh [headless-dir] > docs/evidence/f4-planner-search/compare.txt
# Shoots the live search headless (HEADLESS=1, the launch the approved shots were taken with) into
# headless-dir, unless it already holds them, and compares each state with its approved twin:
#   el, 1440 and 390: docs/evidence/f4-car-logos-all/search/ (the mockup with Task B's logos)
#   en, 1440:         design/mockup-planner-search/1440-en-* (the mockup as approved, before Tasks A and B)
# AE is the count of pixels that differ by more than the fuzz; "where" is the box that holds them all.
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="${1:-$(mktemp -d)}"
for w in 1440 390; do
  [ -f "$OUT/$w-closed.png" ] || HEADLESS=1 node "$ROOT/design/tools/shot-planner-search-live.cjs" $w "$OUT" > /dev/null
done
[ -f "$OUT/1440-en-closed.png" ] || HEADLESS=1 node "$ROOT/design/tools/shot-planner-search-live.cjs" 1440 "$OUT" --path=/en > /dev/null

STATES="closed browse kona audi audi-end nologo opel vinfast multiply none loading error chosen"
row() { # <approved> <built>
  local a=$1 b=$2 sa sb
  if [ ! -f "$a" ]; then printf '%-10s no approved shot (%s)\n' "$3" "${a#"$ROOT"/}"; return; fi
  sa=$(identify -format '%wx%h' "$a"); sb=$(identify -format '%wx%h' "$b")
  if [ "$sa" != "$sb" ]; then printf '%-10s size %s against %s\n' "$3" "$sa" "$sb"; return; fi
  local ae2 ae10 where
  ae2=$(compare -metric AE -fuzz 2% "$a" "$b" null: 2>&1)
  ae10=$(compare -metric AE -fuzz 10% "$a" "$b" null: 2>&1)
  where=-
  if [ "$ae2" != 0 ]; then
    compare -fuzz 2% "$a" "$b" -compose src -highlight-color red -lowlight-color none "$OUT/mask.png" 2> /dev/null
    where=$(convert "$OUT/mask.png" -alpha extract -threshold 50% -trim -format '%wx%h+%X+%Y' info: | tr -s '+')
  fi
  printf '%-10s AE %6s at 2%%, %6s at 10%%   where %s\n' "$3" "$ae2" "$ae10" "$where"
}
for w in 1440 390; do
  echo "## $w el: built (headless) against docs/evidence/f4-car-logos-all/search/$w-*"
  for s in $STATES; do row "$ROOT/docs/evidence/f4-car-logos-all/search/$w-$s.png" "$OUT/$w-$s.png" "$s"; done
  echo
done
echo "## 1440 en: built (headless) against design/mockup-planner-search/1440-en-*"
for s in $STATES; do row "$ROOT/design/mockup-planner-search/1440-en-$s.png" "$OUT/1440-en-$s.png" "$s"; done
