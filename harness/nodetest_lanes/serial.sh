#!/bin/bash
# serial.sh OUT [det] : the reference. prepare.sh, then the job's commands after the database step in the workflow's
# order, each `node --test` call as light-measure pinned it (A2 point 2: --test-concurrency=1, the workflow's isolation,
# the light-measure reporter to OUT/<step>.jsonl), the other commands as written. With "det" the five node:test steps
# run under `detjs node-test --det` instead (the engine, serial, one driver). Times: OUT/times.txt (ms per command).
H=$(cd $(dirname $0) && pwd); . $H/app.env
O=$1; MODE=${2:-plain}; mkdir -p $O; : > $O/times.txt
now(){ date +%s%N; }
t=$(now); bash $H/prepare.sh > $O/prepare.log 2>&1; echo "prepare $(( ($(now)-t)/1000000 )) exit $?" >> $O/times.txt
other(){ # NAME CWD CMD
  local t=$(now); (cd $SRC/$2 && env -i $JOBENV PATH=$(binpath $SRC/$2):/opt/node22/bin:/usr/bin:/bin bash -c "$3") > $O/$1.log 2>&1; local e=$?
  echo "$1 $(( ($(now)-t)/1000000 )) exit $e" >> $O/times.txt; }
binpath(){ local d=$1 p=""; while [ "$d" != / ]; do [ -d $d/node_modules/.bin ] && p="$p:$d/node_modules/.bin"; d=$(dirname $d); done; echo ${p#:}; }
nt(){ # STEPDEF
  IFS='|' read k cwd pre post files <<< "$1"
  local rep="--test-reporter=spec --test-reporter-destination=stdout --test-reporter=$H/node_test_reporter.mjs --test-reporter-destination=$O/$k.jsonl"
  local cmd="node $pre --test $post $rep $files"
  [ "$MODE" = det ] && cmd="node $DETJS node-test --det $pre $post $rep $files"
  other $k $cwd "$cmd"; }
other gh-typecheck github-app "npm run typecheck"
nt "$NT1"; nt "$NT2"
other rls . "$RLSCMD"
other infra-typecheck infra/github-app "npm run typecheck"
nt "$NT3"; nt "$NT4"
other api-lint . "npm run api:lint"; other build . "npm run build"
nt "$NT5"
cat $O/times.txt
