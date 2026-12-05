#!/bin/bash
# rl4n.sh: capir only, on eng-rl4n = eng-rl4 + auto_explain nested logging (R2-13, coordinator 12:46); starts after rl4.sh ends.
# rl4.sh (scan-c, coordinator 08:02): RL4 runs for unitae then capir, SERIAL2=1 FULLDUMP=1, on eng-rl4 = b3439cb + scan-b's
# RL4 changes (run_lane_m.sh: jsonlog with parameters, PGAPPNAME=fenvix-harness, FULLDUMP at every reset-hold copy; fulldump.sh).
# Outside the engine, every 60 s a watcher:
#  - runs fstrim on the run's lane store (/lanes, a loop-mounted sparse 40G ext4 file): blocks ext4 freed inside it go back to
#    the host disk (the first RL4 unitae attempt filled the host disk at hold F227 with 5.1G live in a 19G image);
#  - stops the run when any hold's dump took over 30 s (fdump-over30s, in the live lane folders), as ordered.
P=/tmp/claude-0/s/554967275221/scratchpad/eng-rl4n/harness/lanes/proto
lanes_pid(){ for p in /proc/[0-9]*; do grep -q " /lanes " $p/mountinfo 2>/dev/null && { basename $p; return; }; done; }
run(){ local A=$1 O=/srv/rl4/$1-nested-1
  [ ! -e $O ] || { echo "$O exists: refused"; return; }
  ls /srv/lanes-img/store-* >/dev/null 2>&1 && rm -f /srv/lanes-img/store-*
  c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
  echo "== $(date -u +%FT%TZ) $A SERIAL2=1 FULLDUMP=1 scan_app.sh 1/1 $O"
  ( cd $P && SERIAL2=1 FULLDUMP=1 APP=$A bash scan_app.sh 1/1 $O ) & local pid=$!
  while kill -0 $pid 2>/dev/null; do
    lp=$(lanes_pid)
    if [ -n "$lp" ]; then
      nsenter -t $lp -m fstrim /lanes >/dev/null 2>&1
      o=$(find /proc/$lp/root/lanes -maxdepth 2 -name fdump-over30s 2>/dev/null | head -1)
      if [ -n "$o" ]; then echo "== $(date -u +%FT%TZ) $A: a hold's dump took over 30 s ($o): stopped"
        pkill -f "scan_app.sh 1/1 $O"; pkill -f "eng-rl4n/harness/lanes/proto/run_m.sh"; pkill -f "eng-rl4n/harness/lanes/proto/run_lane_m.sh"; pkill bpftrace
        c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null; break; fi
    fi
    echo "$(date -u +%T) $(df --output=avail -BM / | tail -1) $(ls -ls /srv/lanes-img/ 2>/dev/null | awk 'NR==2{print $1}')" >> /srv/rl4n.disk
    sleep 60; done; wait $pid 2>/dev/null
  echo "== $(date -u +%FT%TZ) $A done"; }
mkdir -p /srv/rl4; until grep -q "RL4 END" /srv/rl4.log; do sleep 30; done
run capir
echo "RL4N END"
