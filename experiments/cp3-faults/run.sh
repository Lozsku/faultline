#!/bin/bash
# Normal and each of the three faults, under the same 2,000 requests at 200 per second, 3 times each. About 5 minutes.
set -e
source bench/quiet.sh
docker compose up -d --wait
docker compose stop traffic
uv run faults.py off
for rep in 1 2 3; do
  for fault in normal slow-database bad-deploy payment-outage; do
    out=experiments/cp3-faults/$fault-rep$rep
    mkdir -p $out
    others $out/others-before.txt
    [ $fault = normal ] || uv run faults.py on $fault
    curl -s -o /dev/null http://127.0.0.1:8100/products
    start=$(python3 -c 'import time; print(time.time_ns())')
    docker compose run --rm --no-deps -T traffic python -m bench.traffic replay 200 > $out/results.json
    sleep 4  # let the last logs arrive
    uv run -m bench.evidence $start > $out/evidence.json
    others $out/others-after.txt
    uv run faults.py off
  done
done
