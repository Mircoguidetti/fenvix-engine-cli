#!/bin/bash
# The serial reference: the step's own command, on the host network with the job's real services. OUT=dir for results.
H=$(cd $(dirname $0) && pwd); . $H/rekey_env.sh; OUT=${OUT:?}; mkdir -p $OUT; chmod 777 $OUT
s=$(date +%s%N)
setpriv --reuid=1001 --regid=1001 --init-groups env -i $JOBENV OUTJSON=$OUT/results.json sh -c "cd $W/apps/api && $TESTCMD" > $OUT/log.txt 2>&1
echo $? > $OUT/exit; echo "serial wall $(( ($(date +%s%N)-s)/1000000 )) ms exit $(cat $OUT/exit)" | tee $OUT/wall.txt
