#!/bin/bash
# the yourtal triangle probe on f048d80 (scratch /srv/pf04), coordinator 2026-12-06 12:32 (re-probe on M0 pin), coordinator's order; OUT new
set -u; D=/srv/tri/yourtal-probe-f04-2; P=/srv/pf04/harness/lanes/proto
[ ! -e $D ] || { echo "$D exists: refused"; exit 3; }; mkdir -p $D; chmod 777 $D
python3 -c 'import sys,json;sys.path.insert(0,"/srv/exam-wt/harness/exam");import job;json.dump(job.machine(),open(sys.argv[1],"w"))' $D/machine.json
B=/home/runner/yourtal; if [ ! -f $B/infra/cerbos/config.yaml ]; then CA=/usr/local/share/proxy-ca.crt; rm -rf $B; mkdir -p $B; chown runner:runner $B; runuser -u runner -- env GIT_SSL_CAINFO=$CA SSL_CERT_FILE=$CA $(env | grep -iE '^(https?|no)_proxy=' | tr '\n' ' ') sh -c "cd $B && git init -q && git remote add origin https://github.com/gaiadabali/yourtal && git fetch -q --depth=1 origin 667432ceedea11e2495819f00423c9cbed4cf0dc && git checkout -q FETCH_HEAD" || exit 3; fi   # first checkout, untimed (Cerbos mounts it; as yourtal/tri.sh firstco)
c=$(docker ps -aq); [ -n "$c" ] && docker rm -f $c >/dev/null; bash $P/yourtal/services.sh > $D/services.txt 2>&1 || exit 3
bash $P/yourtal/job.sh $D || exit 3
df -k /srv > $D/df-before.txt
bash /srv/pf04/rsspeak.sh $D/rss-peak.txt & RS=$!
[ ! -e $D/out ] || exit 3
APP=yourtal bash $P/proto_m.sh $D/out 2 > $D/proto.txt 2>&1
touch $D/rss-peak.txt.stop; wait $RS
df -k /srv > $D/df-after.txt; echo done > $D/probe.done
