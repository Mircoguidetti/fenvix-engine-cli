cd /srv/head-pin/harness/lanes/proto
for V in 4.1.12 5.0.5 5.1.2; do mkdir -p /srv/an/v$V; bash toy/run_all.sh /srv/an/v$V $V > /srv/an/run-$V.log 2>&1; cp /srv/an/v$V/check-$V.txt /srv/an/check-$V.txt; done
mkdir -p /srv/an/guard; TOYPORT=26432 bash toy/run_all.sh /srv/an/guard 4.1.12 > /srv/an/run-guard.log 2>&1; cp /srv/an/guard/check-4.1.12.txt /srv/an/check-guard-26432-4.1.12.txt
echo done > /srv/an/done
