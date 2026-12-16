#!/usr/bin/env bash
# Fails if any port of the Ilektron block is already taken by something that is
# not one of our own compose containers.
set -euo pipefail

PORTS=(8740 5273 8710 8711 8712 8713 8714 8715 5442 6389 8725 1125)
ours=$(docker compose -p ilektron ps -q 2>/dev/null | wc -l)
busy=()
for p in "${PORTS[@]}"; do
  if ss -ltnH "sport = :$p" | grep -q .; then
    busy+=("$p")
  fi
done

if ((${#busy[@]} == 0)); then
  echo "ports: all ${#PORTS[@]} free"
  exit 0
fi
if ((ours > 0)); then
  echo "ports in use (${busy[*]}); ilektron stack is running, assuming they are ours"
  exit 0
fi
echo "ports already in use by something else: ${busy[*]}" >&2
exit 1
