#!/usr/bin/env bash
# Calls a scheduler route. Retries while the free server wakes up (~1 minute).
set -euo pipefail
path="$1"
for attempt in 1 2 3 4 5; do
  code=$(curl -sS -o response.json -w "%{http_code}" --max-time 90 \
    -X POST -H "X-Cron-Secret: ${CRON_SECRET}" "${API_URL}${path}" || echo "000")
  echo "Attempt ${attempt}: HTTP ${code}"
  if [[ "$code" =~ ^2 ]]; then cat response.json; exit 0; fi
  sleep 30
done
cat response.json 2>/dev/null || true
exit 1
