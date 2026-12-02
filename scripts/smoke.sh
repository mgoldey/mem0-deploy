#!/usr/bin/env bash
# End-to-end check: write a memory, then retrieve it semantically.
set -euo pipefail

BASE="${MEM0_URL:-http://127.0.0.1:8888}"
USER_ID="smoke-$(date +%s)"

echo "== add =="
curl -sf -X POST "$BASE/memories" -H 'Content-Type: application/json' \
  -d "{\"messages\":[{\"role\":\"user\",\"content\":\"My favorite board game is Settlers of Catan.\"}],\"user_id\":\"$USER_ID\"}" \
  -o /tmp/mem0_smoke_add.json
python3 -c "import json;d=json.load(open('/tmp/mem0_smoke_add.json'));print(' extracted:',[r['memory'] for r in d.get('results',[])]);print(' relations:',len(d.get('relations',{}).get('added_entities',[])))"

echo "== search =="
curl -sf -X POST "$BASE/search" -H 'Content-Type: application/json' \
  -d "{\"query\":\"which board game do I enjoy?\",\"user_id\":\"$USER_ID\"}" \
  -o /tmp/mem0_smoke_search.json
python3 - <<'PY'
import json, sys
d = json.load(open('/tmp/mem0_smoke_search.json'))
hits = d.get('results', [])
for r in hits:
    print(f"  {r.get('score', 0):.3f}  {r.get('memory')}")
if not any('catan' in (r.get('memory') or '').lower() for r in hits[:3]):
    print("FAIL: expected memory not in top results", file=sys.stderr)
    sys.exit(1)
print("PASS")
PY

echo "== cleanup =="
for id in $(python3 -c "import json;[print(r['id']) for r in json.load(open('/tmp/mem0_smoke_add.json')).get('results',[])]"); do
  curl -sf -X DELETE "$BASE/memories/$id" >/dev/null || true
done
rm -f /tmp/mem0_smoke_add.json /tmp/mem0_smoke_search.json
