#!/bin/bash
# offcap.sh: capir's RL4 with one patch switched off at a time (R2-13 on), every database; lab_regression_ci beside the other
# five (different databases: their ds/df copies do not meet), then rl4comb.py per patch.
cd /tmp/claude-0/s/554967275221/scratchpad/rl4x
export RL_USER=postgres PGPASSWORD=lab-ci-only RL_APP=capir RL_R213=1
RUN=/srv/rl4/capir-nested-1; O=/srv/rl4/capir
DBS="lab_regression_ci talent_signal_get451_literal_ci account_proof capir_test_ci capri_persistent_test_ci talent_signal_get298_ci"
for x in B4 B2 B3 I2 I3 I56 I7; do
  RL_DB=lab_regression_ci RL_OUT=$O.rl4c-lab_regression_ci python3 rl4c.py $RUN ../eng-b3439cb/harness/lanes/proto 55442 $x > $O.rl4c-lab_regression_ci-off-$x.txt 2>&1 &
  for d in talent_signal_get451_literal_ci account_proof capir_test_ci capri_persistent_test_ci talent_signal_get298_ci; do
    RL_DB=$d RL_OUT=$O.rl4c-$d python3 rl4c.py $RUN ../eng-b3439cb/harness/lanes/proto 55442 $x > $O.rl4c-$d-off-$x.txt 2>&1; done
  wait
  python3 rl4comb.py $RUN ../eng-b3439cb/harness/lanes/proto $O.rl4comb-off-$x.json $(for d in $DBS; do echo $O.rl4c-$d-off-$x.json; done) > $O.rl4comb-off-$x.txt 2>&1
done
echo OFFCAP END
