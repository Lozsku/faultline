#!/bin/bash
# The same shop with watching on and off, at 100 and 400 requests per second, 3 times each. About 4 minutes.
# The watch container runs either way, so the only difference is the code inside our two services.
set -e
source bench/quiet.sh

cpu() {  # processor time used so far by the service itself, in hundredths of a second
  docker compose exec -T $1 cat /proc/1/stat | awk '{print $14 + $15}'
}

docker compose up -d --wait watch db
for rep in 1 2 3; do
  if [ $rep = 2 ]; then order="off on"; else order="on off"; fi  # take turns going first
  for watching in $order; do
    if [ $watching = on ]; then export WATCH_URL=http://watch:4318; else export WATCH_URL=; fi
    docker compose up -d --wait orders payments
    for rate in 100 400; do
      out=experiments/cp2-cost/$watching-rate$rate-rep$rep
      mkdir -p $out
      others $out/others-before.txt
      before="$(cpu orders) $(cpu payments)"
      docker compose run --rm --no-deps -T traffic python -m bench.traffic replay $rate > $out/results.json
      sleep 6  # the last batches are still being sent, and count too
      echo "$before $(cpu orders) $(cpu payments)" | awk '{printf "{\"orders_cpu_seconds\": %.2f, \"payments_cpu_seconds\": %.2f}\n", ($3 - $1) / 100, ($4 - $2) / 100}' > $out/cpu.json
      others $out/others-after.txt
    done
  done
done
