#!/bin/bash
# classes.py quoting fixture (main-eng-review-determinism-outcome-20261205.md finding 6): unitae's saved determinism
# items (claude/scan-c a6450f31c, harness/lanes/scan/unitae/det-1: scan.json and 812 rec/*/rfp-*.items), run through
# classes.py at the pin (3bf0318) and at the fix. The saved set has no rec/keys.json; probe_mode reads only its length,
# so the fixture writes it from scan.json's own file_names (272 files). Usage: quoting-fixture.sh WORKDIR
set -e; W=$1; G=$(git rev-parse --show-toplevel); rm -rf $W; mkdir -p $W
git -C $G archive a6450f31c harness/lanes/scan/unitae/det-1 | tar -x -C $W; U=$W/harness/lanes/scan/unitae/det-1
python3 -c "import json,sys; d=json.load(open(sys.argv[1])); json.dump({str(i): k for i, k in enumerate(sorted(d['file_names'], key=lambda x: int(x[1:])))}, open(sys.argv[2], 'w'))" $U/scan.json $U/scan/rec/keys.json
mkdir -p $W/pin; git -C $G archive 3bf0318 harness/lanes/proto | tar -x -C $W/pin; P=$W/pin/harness/lanes/proto
echo "== classes.py at 3bf0318 (the pin)"; python3 $P/classes.py probe $U/scan $U/scan.json > $W/pin.txt; grep '^ub_fp_only' $W/pin.txt
echo "== classes.py at the fix"; python3 $G/harness/lanes/proto/classes.py probe $U/scan $U/scan.json > $W/fix.txt; grep '^ub_fp_only' $W/fix.txt
echo "== item classes (the same at both: the fix changes only the matching)"; cmp <(grep -v '^ub_fp_only' $W/pin.txt) <(grep -v '^ub_fp_only' $W/fix.txt) && echo "identical item lines: $(grep -vc '^ub_fp_only' $W/fix.txt)"
grep -v '^ub_fp_only' $W/fix.txt | awk '{print $3}' | sort | uniq -c
