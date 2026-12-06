#!/bin/bash
# pf04.sh APP OUT : probe84.sh on pin f048d80 (proto from `git archive f048d80 harness/lanes/proto`, app folders
# from claude/scan-c). docker rm -f all; services.sh; machine.json; job.sh OUT; proto_m.sh OUT 2. Peak RSS (VmHWM) of every
# process sampled every 2 s by command name, plus the machine's MemAvailable floor; store real blocks peak.
set -u
P=/tmp/claude-0/s/554967275221/scratchpad/eng-f048d80/harness/lanes/proto; EX=/tmp/claude-0/s/554967275221/scratchpad/exam-wt
APP=$1; RD=$2
[ ! -e $RD ] || { echo "OUT $RD exists: refused"; exit 2; }
ls /srv/lanes-img/store-* >/dev/null 2>&1 && { echo "stale store: $(ls /srv/lanes-img/)"; rm -f /srv/lanes-img/store-*; }
mkdir -p $RD; exec > >(tee -a $RD.log) 2>&1
echo "== $(date -u +%FT%TZ) $APP pe26 $RD"
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null
bash $P/$APP/services.sh || { echo "services.sh failed"; exit 3; }
python3 -c 'import sys,json;sys.path.insert(0,"'$EX'/harness/exam");import job;json.dump(job.machine(),open(sys.argv[1],"w"))' $RD/machine.json
bash $P/$APP/job.sh $RD || { echo "job.sh failed"; exit 4; }
df -k /srv/lanes-img > $RD.df-before.txt
( declare -A pk; minav=999999999; spk=0
  while :; do
    for d in /proc/[0-9]*; do r=$(awk '/VmHWM/{print $2}' $d/status 2>/dev/null); [ -n "$r" ] || continue
      n=$(tr '\0' ' ' < $d/cmdline 2>/dev/null | grep -oE '[A-Za-z0-9_.-]+\.(py|bt)|bpftrace|vitest|postgres|node' | head -1); [ -n "$n" ] || continue
      [ "$r" -gt "${pk[$n]:-0}" ] && pk[$n]=$r; done
    a=$(awk '/MemAvailable/{print $2}' /proc/meminfo); [ $a -lt $minav ] && minav=$a
    for f in /srv/lanes-img/store-*; do [ -e $f ] && { b=$(du -k $f | cut -f1); [ $b -gt $spk ] && spk=$b; }; done
    { for n in "${!pk[@]}"; do echo "$n VmHWM_kB ${pk[$n]}"; done | sort -k3 -n -r; echo "MemAvailable_min_kB $minav"; echo "store_peak_kB $spk"; } > $RD.mem.tmp; mv $RD.mem.tmp $RD.mem-peak.txt
    sleep 2; done ) & SP=$!
APP=$APP bash $P/proto_m.sh $RD 2; kill $SP 2>/dev/null
cat $RD.mem-peak.txt; du -sk /home/runner/$APP | tee $RD.du-checkout.txt
[ -s $RD/merged.json ] && echo "merged.json present" || echo "NO merged.json"
echo "== $(date -u +%FT%TZ) done $RD"
