#!/bin/bash
# off.sh APP RUN PORT DB USER PW : rl4.py once per patch switched off (B4 B2 B3 I2 I3 I56 I7), one after another
cd /tmp/claude-0/s/554967275221/scratchpad/rl4x
A=$1; RUN=$2; PORT=$3; export RL_DB=$4 RL_USER=$5 PGPASSWORD=$6 RL_APP=$1
for x in B4 B2 B3 I2 I3 I56 I7; do
  RL_OUT=$RUN.rl4 python3 rl4.py $RUN ../eng-b3439cb/harness/lanes/proto $PORT $x > $RUN.rl4-off-$x.txt 2>&1
done
echo OFF END
