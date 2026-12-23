#!/usr/bin/env bash
# Φ3-T8 live check through Caddy (:8740) on the dev API (uvicorn --reload, new router).
B=http://127.0.0.1:8740/api/v1
probe() {
  curl -s --compressed -o /tmp/ilektron-f3t8.json -w '%{http_code} %{time_total}s' "$B$1"
  printf '  %-58s %s\n' "$1" "$(python3 -c "$2" < /tmp/ilektron-f3t8.json)"
}
echo "## the four merged endpoints"
# Drop the cached summary so the first request computes it (dev Redis db 0).
docker compose -f infra/compose.yaml exec -T redis redis-cli DEL cache:stations:summary >/dev/null
for i in 1 2; do
  probe /stations/summary 'import json,sys; s=json.load(sys.stdin); print(s["total_stations"], "stations", s["total_evses"], "EVSEs", [x["socket"]+":"+str(x["count"]) for x in s["sockets"]])'
done
probe '/stations?limit=3' 'import json,sys; s=json.load(sys.stdin); print([i["id"] for i in s["items"]], "next" if s["next_cursor"] else "last")'
probe /stations/GR-HEC-SE001/tariffs 'import json,sys; s=json.load(sys.stdin); print(len(s["tariffs"]), "tariffs")'
probe '/stations/GR-HEC-SE001/history?limit=5' 'import json,sys; s=json.load(sys.stdin); print(len(s["events"]), "events", "next" if s["next_cursor"] else "last")'
probe /stations/GR-NO-SUCH/tariffs 'import json,sys; s=json.load(sys.stdin); print(s["status"], s["code"], s["instance"])'
probe /stations/GR-NO-SUCH/history 'import json,sys; s=json.load(sys.stdin); print(s["status"], s["code"], s["instance"])'
