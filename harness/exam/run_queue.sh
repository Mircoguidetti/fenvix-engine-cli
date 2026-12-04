#!/bin/bash
# run_queue.sh OUTROOT : the block's exam, unattended. Suites in the work order's order; the first 3 that set up and
# pass serially (exam.py qualify) get the exam with today's engine (fenvix-run node) and the self-test (engine = the
# serial command, reusing the same serial reference). A suite that fails qualify is written to OUTROOT/QUEUE.txt
# with its line and the next one is taken.
set -u -o pipefail
H=$(cd "$(dirname "$0")" && pwd)
OUT=${1:?usage: run_queue.sh OUTROOT}; mkdir -p "$OUT"
ENGINE='fenvix-run node --project {workdir} --runner {runner} --out {out} -- {serial_args}'
SUITES=${EXAM_SUITES:-"rekey capir plur backenly"}
# EXAM_TAKE: how many suites this invocation may examine (a resumed queue takes only the slots left of the 3)
TAKE=${EXAM_TAKE:-3}
taken=0
for s in $SUITES; do
  [ $taken -ge "$TAKE" ] && break
  [ -f "$H/suites/$s.json" ] || { echo "$s: no suite spec in harness/exam/suites (not written yet)" | tee -a "$OUT/QUEUE.txt"; continue; }
  # pipefail: the exit code of qualify, not of tee, decides (without it a failing suite was taken)
  if ! python3 "$H/exam.py" qualify --suite "$s" --out "$OUT/$s-engine" | tee -a "$OUT/QUEUE.txt"; then continue; fi
  taken=$((taken+1))
  python3 "$H/exam.py" run --suite "$s" --engine "$ENGINE" --out "$OUT/$s-engine" --resume --keep-checkout \
    > "$OUT/$s-engine.log" 2>&1; echo "$s engine exam exit $?" | tee -a "$OUT/QUEUE.txt"
  python3 "$H/exam.py" run --suite "$s" --engine '{serial}' --out "$OUT/$s-selftest" --serial-from "$OUT/$s-engine" \
    --resume > "$OUT/$s-selftest.log" 2>&1; echo "$s self-test exit $?" | tee -a "$OUT/QUEUE.txt"
done
echo "queue done: $taken suites examined" | tee -a "$OUT/QUEUE.txt"
