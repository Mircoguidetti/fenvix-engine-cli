#!/bin/bash
# run3.sh: RL4 unitae analysis (rl4.py, scan-c copy) and the R2-13/R2-14 sensitivity (rl4r2.py), one after another
# (they share the scratch server's ds/df schemas).
cd /tmp/claude-0/s/554967275221/scratchpad/rl4x
export RL_DB=unitae_test RL_USER=unitae PGPASSWORD=unitae RL_APP=unitae
RL_OUT=/srv/rl4/unitae-1.rl4 python3 rl4.py /srv/rl4/unitae-1 ../eng-b3439cb/harness/lanes/proto 55441 > /srv/rl4/unitae-1.rl4.txt 2> /srv/rl4/unitae-1.rl4.err
RL_R2=1 RL_OUT=/srv/rl4/unitae-1.rl4r2 python3 rl4r2.py /srv/rl4/unitae-1 ../eng-b3439cb/harness/lanes/proto 55441 > /srv/rl4/unitae-1.rl4r2.txt 2>&1
RL_R2=1 RL_R2_W11=1 RL_OUT=/srv/rl4/unitae-1.rl4r2w python3 rl4r2.py /srv/rl4/unitae-1 ../eng-b3439cb/harness/lanes/proto 55441 > /srv/rl4/unitae-1.rl4r2w.txt 2>&1
echo RUN3 END
