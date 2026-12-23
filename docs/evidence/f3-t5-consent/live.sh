#!/usr/bin/env bash
# The approved consent version through Caddy (:8740): the new one is stored, the draft refused.
B=http://127.0.0.1:8740/api/v1
body() {  # $1 token, $2 consent_version
  printf '{"name":"Δοκιμή συγκατάθεσης","company":null,"email":"consent-check@example.gr","phone":null,"fleet_size":"1-10","message":"Έλεγχος της έκδοσης 2026-12-23.","locale":"el","consent":true,"consent_version":"%s","form_token":"%s","website":""}' "$2" "$1"
}
token() { curl -s "$B/enquiries/token" | python3 -c "import json,sys; print(json.load(sys.stdin)['token'])"; }
echo "## 1. the draft version -> 422 unknown_consent_version"
T=$(token); sleep 4
curl -s -w '\nHTTP %{http_code}\n' -H 'Content-Type: application/json' -d "$(body "$T" draft-2026-12-17)" "$B/enquiries"
echo
echo "## 2. the approved version 2026-12-23 -> 204"
T=$(token); sleep 4
curl -s -o /dev/null -w 'HTTP %{http_code}\n' -H 'Content-Type: application/json' -d "$(body "$T" 2026-12-23)" "$B/enquiries"
