#!/bin/bash
# The same 2,000 requests at 50, 100 and 400 per second, 3 times each. About 4 minutes. Run from the project folder.
# One at a time on purpose: runs side by side would slow each other down.
set -e
docker compose up -d --wait
docker compose stop traffic
for rep in 1 2 3; do
  for rate in 50 100 400; do
    out=experiments/cp1-normal/rate$rate-rep$rep
    mkdir -p $out
    # what else is using the processor? Anything big here makes the run worthless
    docker stats --no-stream --format '{{.Name}} {{.CPUPerc}}' > $out/before.txt
    docker compose run --rm -T traffic python -m bench.traffic replay $rate > $out/results.json
  done
done
