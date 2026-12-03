#!/bin/bash
# runall.sh OUTDIR : step 1 item 7's cases (r2/rerun11.sh's database runs) with the real services hook, each in its own
# mount namespace; one log per case (OUTDIR/<case>.txt) and the records (OUTDIR/<case>/).
H=$(cd $(dirname $0) && pwd); O=${1:?}; mkdir -p $O
run() { local name=$1; shift; echo "== $name: $*"; env "$@" timeout 900 unshare -m --propagation private sh $H/j4db.sh $O/$name > $O/$name.txt 2>&1
  grep -E "^JOB ->|^[A-Z][A-Z0-9]* lane [12] .*->" $O/$name.txt | sed 's/^/  /'; grep -E "^JOB -> WJ:" $O/$name.txt >/dev/null || true; }
for c in "$@"; do case $c in
  db) run db NODOOR=1 DBSIM=5433 J4_ORDER="DB1 DB2 DB3 U DB4" J4_L1="DB1 DB3 DB4" J4_L2="DB2 U";;
  dbpre) run dbpre NODOOR=1 DBSIM=5433 DBPRE=1 J4_ORDER="DB1 U" J4_L1=DB1 J4_L2=U;;
  gapdb) run gapdb NODOOR=1 DBSIM=5433 GAPDB=1 J4_ORDER="GJ GW GK" J4_L1=GW J4_L2="GJ GK";;
  gapctl) run gapctl NODOOR=1 DBSIM=5433 GAPDB=1 J4_ORDER="GJ GK" J4_L1=GJ J4_L2=GK;;
  gapw) run gapw NODOOR=1 DBSIM=5433 GAPDBW=GJ J4_ORDER="GJ DB1 GY" J4_L1="GJ GY" J4_L2=DB1;;
  gapwctl) run gapwctl NODOOR=1 DBSIM=5433 J4_ORDER="GJ DB1 GY" J4_L1="GJ GY" J4_L2=DB1;;
  tdndb) run tdndb NODOOR=1 DBSIM=5433 TDNDB=1 J4_ORDER="GJ GW" J4_L1=GW J4_L2=GJ;;
  gaponce) run gaponce NODOOR=1 DBSIM=5433 GAPONCE=GK J4_ORDER="GJ GW GK GL" J4_L1=GW J4_L2="GJ GK GL";;
  inonce) run inonce NODOOR=1 DBSIM=5433 INONCE=GK J4_ORDER="GJ GW GK GL" J4_L1=GW J4_L2="GJ GK GL";;
  gaponcectl) run gaponcectl NODOOR=1 DBSIM=5433 GAPONCE=GK J4_ORDER="GJ GK GL" J4_L1=GJ J4_L2="GK GL";;
esac; done
