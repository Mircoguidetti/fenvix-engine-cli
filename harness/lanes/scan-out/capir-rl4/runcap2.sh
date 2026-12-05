#!/bin/bash
# runcap2.sh: rl4c.py (R2-13 accounted by the statement's own plan entry) on capir's RL4 run, every database in turn
# (one at a time: never two passes on one database's ds/df), then rl4comb.py.
cd /tmp/claude-0/s/554967275221/scratchpad/rl4x
export RL_USER=postgres PGPASSWORD=lab-ci-only RL_APP=capir
RUN=/srv/rl4/capir-nested-1; O=/srv/rl4/capir
DBS="lab_regression_ci talent_signal_get451_literal_ci account_proof capir_test_ci capri_persistent_test_ci talent_signal_get298_ci"
for d in $DBS; do RL_DB=$d RL_R213=1 RL_OUT=$O.rl4c-$d python3 rl4c.py $RUN ../eng-b3439cb/harness/lanes/proto 55442 > $O.rl4c-$d.txt 2>&1; done
python3 rl4comb.py $RUN ../eng-b3439cb/harness/lanes/proto $O.rl4comb.json $(for d in $DBS; do echo $O.rl4c-$d.json; done) > $O.rl4comb.txt 2>&1
echo CAP2 END
