#!/bin/bash
# rsspeak.sh OUTFILE : every second, the max RSS (kB) seen per script (analyze_m.py, decide_m.py), until OUTFILE.stop
f=$1; declare -A mx
while [ ! -e $f.stop ]; do
  for n in analyze_m.py decide_m.py; do for p in $(pgrep -f "python3 .*$n"); do r=$(awk '/^VmHWM/{print $2}' /proc/$p/status 2>/dev/null); [ -n "$r" ] && [ "$r" -gt "${mx[$n]:-0}" ] && mx[$n]=$r; done; done
  { for n in analyze_m.py decide_m.py; do echo "$n ${mx[$n]:-0}"; done; } > $f.tmp && mv $f.tmp $f; sleep 1
done
