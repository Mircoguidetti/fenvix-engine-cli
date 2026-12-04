#!/bin/bash
# toy/serial.sh OUTDIR: the toy suite serially on the host (toy-pg's published port), results.json, wall_ms, exit.
set -u
H=$(cd $(dirname $0)/.. && pwd); . $H/toy/testenv.sh; . $H/toy/app.sh; O=$1; mkdir -p $O; chmod 777 $O
app_prep || { echo "prep failed"; exit 3; }
t=$(date +%s%N)
setpriv --reuid=1001 --regid=1001 --init-groups env -i ${TESTENV/localhost:${JOBPGPORT:-5432}/localhost:$TOYPORT} sh -c "cd $APIDIR && $(testcmd $O/results.json)" > $O/console.txt 2>&1
echo $? > $O/exit; echo $(( ($(date +%s%N)-t)/1000000 )) > $O/wall_ms
