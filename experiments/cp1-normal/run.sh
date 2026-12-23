#!/bin/bash
# The same 2,000 requests at 50, 100 and 400 per second, 3 times each. About 4 minutes. Run from the project folder.
# One at a time on purpose: runs side by side would slow each other down.
set -e

# Stop if another project's container is busy: its work would end up in our timings
others() {
  docker stats --no-stream --format '{{.Name}} {{.CPUPerc}}' | grep -v '^faultline-' > "$1" || true
  awk '{sub("%", "", $2); if ($2 + 0 > 25) {print "BUSY:", $1, $2 "% CPU. Results so far are not a clean baseline."; bad = 1}} END {exit bad}' "$1"
}

others "$(mktemp)"
docker compose up -d --wait
docker compose stop traffic
for rep in 1 2 3; do
  for rate in 50 100 400; do
    out=experiments/cp1-normal/rate$rate-rep$rep
    mkdir -p $out
    others $out/others-before.txt
    docker compose run --rm -T traffic python -m bench.traffic replay $rate > $out/results.json
    others $out/others-after.txt
  done
done
