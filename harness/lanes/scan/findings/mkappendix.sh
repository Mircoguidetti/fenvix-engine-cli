#!/bin/bash
# mkappendix.sh : the appendix of REPORT-FINDINGS.md, from the saved outputs (every file named is in this directory)
cd "$(dirname "$0")"
sec(){ echo; echo "### $1"; echo; echo '```'; shift; "$@" 2>&1 | cut -c1-240; echo '```'; }
sec "e1-fixtures.txt (\$ bash harness/lanes/proto/toy/ef/run_ef.sh <OUT>)" cat e1-fixtures.txt
sec "e1-toy-fx12 (\$ APP=toy TOYV=4.1.12 TOYFIX=fx12 NOWJ=1 C1=1 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 3; head 801c851)" sh -c 'grep -E "^JOB|^F[0-9] lane" e1-toy-fx12/analyze_m.txt; cat e1-toy-fx12/rec/sensor-stop.txt; cat e1-toy-fx12/phases.txt'
sec "e1-toy-fx13 (\$ … TOYFIX=fx13 … proto_m.sh <OUT> 2; head 51437df)" sh -c 'grep -E "^JOB|^F[0-9] lane" e1-toy-fx13/analyze_m.txt; cat e1-toy-fx13/rec/sensor-stop.txt'
sec "e1-rekey1 (\$ bash harness/lanes/proto/proto_m.sh <OUT> 2; head 25e0a65)" sh -c 'grep -E "^JOB" e1-rekey1/analyze_m.txt e1-rekey1/decision.txt; cat e1-rekey1/rec/sensor-stop.txt; for t in e1-rekey1/rec/trace*.out.gz; do echo "$t Lost $(zcat $t | grep -ac "^Lost")"; done; echo "truncated lines in analyze_m.txt: $(grep -c truncated e1-rekey1/analyze_m.txt)"'
sec "e1-plur (\$ APP=plur bash harness/lanes/proto/scan_app.sh 1/1 <OUT>; head 25e0a65)" sh -c 'grep -E "^JOB" e1-plur/scan/analyze_m.txt e1-plur/scan/decision.txt; echo "truncated lines in analyze_m.txt: $(grep -c truncated e1-plur/scan/analyze_m.txt)"; for t in e1-plur/scan/rec/trace*.out.gz; do echo "$t Lost $(zcat $t | grep -ac "^Lost")"; done'
sec "e1-capir (\$ APP=capir bash harness/lanes/proto/scan_app.sh 1/1 <OUT>; worktree of c5c03fc)" sh -c 'grep -E "^JOB" e1-capir/scan/analyze_m.txt e1-capir/scan/decision.txt; echo "truncated lines in analyze_m.txt: $(grep -c truncated e1-capir/scan/analyze_m.txt)"; for t in e1-capir/scan/rec/trace*.out.gz; do echo "$t Lost $(zcat $t | grep -ac "^Lost")"; done'
sec "e1-pathstats.txt (\$ python3 harness/lanes/proto/toy/ef/pathstats.py <run>/rec)" cat e1-pathstats.txt
sec "e3/tm-pin-plurj-analyze_m.txt (\$ python3 tm.py <top> <pin>/analyze_m.py <plur j>)" cat e3/tm-pin-plurj-analyze_m.txt
sec "e3/tm-pin-toy-analyze_m.txt" cat e3/tm-pin-toy-analyze_m.txt
sec "e3/rss.txt (c5c03fc, streamed reader)" cat e3/rss.txt
sec "e3/rss-spill.txt (\$ e3/run.sh W pin <pin>; e3/run.sh W-z new <head>; cmp)" cat e3/rss-spill.txt
sec "e3/sortrun.txt (\$ TRACE_SORTRUN=<n> e3/run.sh …)" cat e3/sortrun.txt
sec "e3/rss-synthetic-4.47GB.txt (\$ python3 e3/mksyn.py <rekey1+Z end> <syn> 20; e3/run.sh <syn> new <head>)" cat e3/rss-synthetic-4.47GB.txt
sec "e3-chunk.txt (\$ bash harness/lanes/proto/toy/ef/run_e3_chunk.sh <OUT> <A5 fixtures>)" cat e3-chunk.txt
sec "check-gl.txt (\$ bash harness/lanes/proto/toy/ef/check_gl.sh <OUT> <A4 fixtures> <A5 fixtures>)" cat check-gl.txt
sec "e2-zend.txt (\$ bash harness/lanes/proto/toy/ef/run_zend.sh <OUT> <new-brain>/fixtures/m0-e2-zend)" cat e2-zend.txt
sec "e2 buffering (\$ SENSOR_BUF=<b> bash harness/lanes/proto/proto_m.sh <OUT> 2; worktree of 7a721b9)" sh -c 'for b in line full none; do echo "== $b"; cat e2-buf-$b/rec/sensor-stop.txt; grep -E "^JOB" e2-buf-$b/decision.txt | cut -c1-160; done'
sec "e2-kill (\$ bash /srv/e2kill.sh: the watcher kills the lanes sensor with -9, 45 s after it starts)" sh -c 'cat e2-kill.txt; cat e2-kill/rec/sensor-stop.txt; grep -E "^JOB" e2-kill/analyze_m.txt e2-kill/decision.txt; echo "next.txt: $(cat e2-kill/next.txt)"'
for f in an/check-*.txt; do [ -e "$f" ] && sec "$f" cat $f; done
