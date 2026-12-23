# Stop if another project's container is busy: its work would end up in our timings. Usage: others file-to-save-the-reading
others() {
  docker stats --no-stream --format '{{.Name}} {{.CPUPerc}}' | grep -v '^faultline-' > "$1" || true
  awk '{sub("%", "", $2); if ($2 + 0 > 25) {print "BUSY:", $1, $2 "% CPU. Results so far are not a clean baseline."; bad = 1}} END {exit bad}' "$1"
}
