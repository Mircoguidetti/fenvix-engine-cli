#!/bin/bash
# formbricks/serial.sh OUTDIR: the integration step serially on the host as the job user, after app_prep.
set -u
H=$(cd $(dirname $0)/.. && pwd); . $H/formbricks/testenv.sh; . $H/formbricks/app.sh; O=$1; mkdir -p $O; chmod 777 $O
app_prep || { echo "prep failed"; exit 3; }
t=$(date +%s%N)
setpriv --reuid=1001 --regid=1001 --init-groups env -i $TESTENV sh -c "cd $APIDIR && $(testcmd $O/results.json)" > $O/console.txt 2>&1
echo $? > $O/exit; echo $(( ($(date +%s%N)-t)/1000000 )) > $O/wall_ms
