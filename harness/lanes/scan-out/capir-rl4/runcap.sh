#!/bin/bash
# runcap.sh: rl4c.py on capir's RL4 run, one pass per database, with R2-13 (RL_R213=1) and without; two passes at a time
# (different databases: their ds/df copies do not meet). Then rl4comb.py for each.
cd /tmp/claude-0/s/554967275221/scratchpad/rl4x
export RL_USER=postgres PGPASSWORD=lab-ci-only RL_APP=capir
RUN=/srv/rl4/capir-nested-1; O=/srv/rl4/capir
one(){ RL_DB=$1 RL_R213=$2 RL_OUT=$O.rl4c$3-$1 python3 rl4c.py $RUN ../eng-b3439cb/harness/lanes/proto 55442 > $O.rl4c$3-$1.txt 2>&1; }
DBS="lab_regression_ci talent_signal_get451_literal_ci account_proof capir_test_ci capri_persistent_test_ci talent_signal_get298_ci"
set -- $DBS
while [ $# -gt 0 ]; do one $1 1 "" & [ $# -gt 1 ] && one $2 1 "" & wait; shift; [ $# -gt 0 ] && shift; done
set -- $DBS
while [ $# -gt 0 ]; do one $1 "" "-nonest" & [ $# -gt 1 ] && one $2 "" "-nonest" & wait; shift; [ $# -gt 0 ] && shift; done
python3 rl4comb.py $RUN ../eng-b3439cb/harness/lanes/proto $O.rl4comb.json $(for d in $DBS; do echo $O.rl4c-$d.json; done) > $O.rl4comb.txt 2>&1
python3 rl4comb.py $RUN ../eng-b3439cb/harness/lanes/proto $O.rl4comb-nonest.json $(for d in $DBS; do echo $O.rl4c-nonest-$d.json; done) > $O.rl4comb-nonest.txt 2>&1
echo CAP END
