#!/bin/bash
# re26.sh : capir's re-probe on M0's pin e261299 (coordinator 18:45, R2-21): the 2-lane probe (pe26.sh = probe84.sh with
# the engine path), F6 = capirTestClient alone with LANES=1 three times (e5b.sh = e5.sh with the engine path, kind lane1),
# then the serial reference three times (capir/serial.sh). Engine: `git archive e261299 harness/lanes/proto`, unchanged,
# with claude/scan-c's capir app folder (as for the 84942cf probe).
S=/tmp/claude-0/s/554967275221/scratchpad; P=$S/eng-e261299/harness/lanes/proto; T=/srv/tri/pe26
mkdir -p $T
bash $S/pe26.sh capir $T/probe
for i in 1 2 3; do bash $S/e5b.sh capir src/modules/capirTestClient.test.ts lane1 $T/cc-lane1-$i; done
for i in 1 2 3; do c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null; bash $P/capir/services.sh >/dev/null; echo "== $(date -u +%FT%TZ) serial-$i"; bash $P/capir/serial.sh $T/serial-$i; echo "serial-$i exit $(cat $T/serial-$i/exit) wall $(cat $T/serial-$i/wall_ms)"; done
echo RE26 END
