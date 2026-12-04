#!/bin/bash
# step 1.3 (combined switches), 1.5 (race test alone), engine repeatability of the 3 evolution files, 1.4 (order)
set -u
H=/home/user/fenvix-engine-cli/harness/exam; E=/root/exam/q2/backenly-engine; OUT=/root/exam/reds/p2; mkdir -p $OUT
probe(){ local d=$OUT/$1; shift; [ -f $d/probe.json ] && return; python3 $H/reds_probe.py --suite backenly --exam $E --out $d "$@" < /dev/null >> $OUT/batch.log 2>&1; tail -1 $OUT/batch.log; }
# 1.3: every switch that turned a test of the file green, all off together
while read -r f sw; do probe "combo/$(echo $f | tr / _)/$sw" --engine --det=--det-disable=$sw "$f" ; done <<'L'
__tests__/auth/deployment-claim.test.ts time,timers
__tests__/auth/email-code-routes.test.ts time,timers
__tests__/database/realtime-row-visibility.test.ts time,timers
tests/integration/account-emails-answer-at-once.spec.ts time,timers
tests/integration/admin-keys-server-only.spec.ts time,timers
tests/integration/agent-doors-agree.spec.ts time,timers
tests/integration/brain-runs.spec.ts time,timers
tests/integration/delete-trigger-scope.spec.ts time,timers
tests/integration/realtime-ticket-broadcast.spec.ts time,timers
tests/integration/shared-key-rate-limits.spec.ts seeds,time
tests/integration/evolution-engine-recovery.spec.ts seeds,time,fs,net
tests/integration/evolution-engine.spec.ts seeds,time,timers,fs,net
tests/integration/structural-evolution-regional.spec.ts seeds,time,timers,fs,net
L
# 1.5: the race test alone (ai-credit-holds.spec.ts:100), all on / seeds off / timers off
R="tests/integration/ai-credit-holds.spec.ts"; T="-t 'lets exactly one of two racing calls take the last credits'"
probe race/on --engine --det= --runner-extra="$T" $R
probe race/seeds --engine --det=--det-disable=seeds --runner-extra="$T" $R
probe race/timers --engine --det=--det-disable=timers --runner-extra="$T" $R
probe race/time --engine --det=--det-disable=time --runner-extra="$T" $R
# repeatability of the all-on probe for the files where several switches each turned tests green
for f in tests/integration/evolution-engine-recovery.spec.ts tests/integration/evolution-engine.spec.ts tests/integration/structural-evolution-regional.spec.ts; do
  for k in 2 3; do probe "again/$(echo $f | tr / _)/on-$k" --engine --det= "$f"; done
done
# 1.4: the whole suite under the engine in the serial run's order (--det-order), every control on
probe order/whole --engine --det=--det-order=/root/exam/reds/serial-order.txt $(cat /root/exam/reds/serial-files.txt)
echo "batch2 done $(date -u +%FT%TZ)" >> $OUT/batch.log
