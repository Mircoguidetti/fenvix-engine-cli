#!/bin/bash
# run_job.sh OUT [L] : block H's lane job on fenvix-app (H-7), from the database step to the last command, in the
# workflow's order. Steps 1 and 5 run as today under the engine (H-4: detjs node-test --det, serial, one driver, on the
# machine); steps 2, 3, 4 and test:rls get lanes (H-1, H-2: run_n.sh). The other commands run as written. Each laned
# step starts from the previous laned step's end copies (the first from the services right after the database step).
# OUT/times.txt: ms per command, as serial.sh writes it; OUT/<step>/: the step's lane run (merged.json, decision...).
O=$1; L=${2:-3}; mkdir -p $O; : > $O/times.txt
# the harness runs from a frozen copy taken now (bash reads a script as it runs: an edit during a run corrupts it)
if [ -z "${FROZEN:-}" ]; then rm -rf $O/harness; cp -a $(cd $(dirname $0) && pwd) $O/harness; rm -rf $O/harness/results; FROZEN=1 exec bash $O/harness/run_job.sh "$@"; fi
H=$(cd $(dirname $0) && pwd); . $H/app.env; H=$(cd $(dirname $0) && pwd); . $H/services.sh
now(){ date +%s%N; }
binpath(){ local d=$1 p=""; while [ "$d" != / ]; do [ -d $d/node_modules/.bin ] && p="$p:$d/node_modules/.bin"; d=$(dirname $d); done; echo ${p#:}; }
other(){ local t=$(now); (cd $SRC/$2 && env -i $JOBENV PATH=$(binpath $SRC/$2):/opt/node22/bin:/usr/bin:/bin bash -c "$3") > $O/$1.log 2>&1; local e=$?
  echo "$1 $(( ($(now)-t)/1000000 )) exit $e" >> $O/times.txt; }
nt(){ IFS='|' read k cwd pre post files <<< "$1"   # H-13: the job declares its 4 services
  other $k $cwd "FENVIX_JOB_SERVICES=4 node $DETJS node-test --det --det-disable=time $pre $post --test-reporter=spec --test-reporter-destination=stdout --test-reporter=$H/node_test_reporter.mjs --test-reporter-destination=$O/$k.jsonl $files"; }
laned(){ # KEY FROM
  local t=$(now); unshare -m --propagation private bash $H/run_n.sh $H/steps/$1.sh $O/$1 $L $2 > $O/$1.log 2>&1; local e=$?
  echo "$1 $(( ($(now)-t)/1000000 )) exit $e lanes $(head -1 $O/$1/next.txt 2>/dev/null)" >> $O/times.txt; }
t=$(now); bash $H/prepare.sh > $O/prepare.log 2>&1; echo "prepare $(( ($(now)-t)/1000000 )) exit $?" >> $O/times.txt
other gh-typecheck github-app "npm run typecheck"
nt "$NT1"
# the step-start copies of the job's services, right after the database step (nothing before s2 writes them)
t=$(now); F=/srv/nt/start-$$; rm -rf $F; mkdir -p $F
for s in $PGSVCS; do bash $H/pgcopy_n.sh $s $F/$s >> $O/pgcopy.txt 2>&1; done
docker inspect $GOTRUE_C --format '{{range .Config.Env}}{{println .}}{{end}}' | grep -v '^$' > $F/gotrue.env
echo "pgcopy $(( ($(now)-t)/1000000 )) exit 0" >> $O/times.txt
laned s2 $F
laned rls $O/s2/endcopy
other infra-typecheck infra/github-app "npm run typecheck"
laned s3 $O/rls/endcopy
laned s4 $O/s3/endcopy
other api-lint . "npm run api:lint"; other build . "npm run build"
nt "$NT5"
rm -rf $F
cat $O/times.txt
