# rerun11.sh BATCH: every isolated run of revision 11 (analyze8), each in a private mount and network namespace with a
# private tmpfs over /home/runner/r2e2e (round 8 MINOR 3)
cd /home/user/new-brain/gstack/projects/Mircoguidetti-new-brain/rule11-iso-probes
O=${O:-/tmp/claude-0/r11}; mkdir -p $O; export PYTHONDONTWRITEBYTECODE=1
run(){ n=$1; shift; env "$@" timeout 900 unshare -m -n --propagation private sh -c "ip link set lo up; mkdir -p /home/runner/r2e2e && mount -t tmpfs -o mode=755 tmpfs /home/runner/r2e2e && sh r2/j4.sh $O/rec-$n" > $O/$n.txt 2>&1; echo "== $n $(date -u +%T)"; grep -E "^merge:|^JOB|PROVEN files whose|FALSE GREEN|changed by" $O/$n.txt | cut -c1-260; }
if [ "$1" = A ]; then
run gaponce NODOOR=1 DBSIM=5433 GAPONCE=GK J4_ORDER="GJ GW GK GL" J4_L1=GW J4_L2="GJ GK GL"
run inonce NODOOR=1 DBSIM=5433 INONCE=GK J4_ORDER="GJ GW GK GL" J4_L1=GW J4_L2="GJ GK GL"
run tdm NODOOR=1 TDM=1 J4_ORDER="MJ MW" J4_L1=MW J4_L2=MJ
run tdmctl NODOOR=1 TDM=1 J4_ORDER="MJ GJ" J4_L1=GJ J4_L2=MJ
run gaponcectl NODOOR=1 DBSIM=5433 GAPONCE=GK J4_ORDER="GJ GK GL" J4_L1=GJ J4_L2="GK GL"
run tdmtd NODOOR=1 TDM=1 TDL=1 J4_ORDER="MJ GJ" J4_L1=GJ J4_L2=MJ
run gapdb NODOOR=1 DBSIM=5433 GAPDB=1 J4_ORDER="GJ GW GK" J4_L1=GW J4_L2="GJ GK"
run gapctl NODOOR=1 DBSIM=5433 GAPDB=1 J4_ORDER="GJ GK" J4_L1=GJ J4_L2=GK
run gapw NODOOR=1 DBSIM=5433 GAPDBW=GJ J4_ORDER="GJ DB1 GY" J4_L1="GJ GY" J4_L2=DB1
run gapwctl NODOOR=1 DBSIM=5433 J4_ORDER="GJ DB1 GY" J4_L1="GJ GY" J4_L2=DB1
run filesdone NODOOR=1 FILESDONE=1 J4_ORDER="GJ GW GN" J4_L1=GW J4_L2="GJ GN"
else
run j4
run tdl NODOOR=1 TDL=1 J4_ORDER="LJ LW" J4_L1=LW J4_L2=LJ
run tdndb NODOOR=1 DBSIM=5433 TDNDB=1 J4_ORDER="GJ GW" J4_L1=GW J4_L2=GJ
run db NODOOR=1 DBSIM=5433 J4_ORDER="DB1 DB2 DB3 U DB4" J4_L1="DB1 DB3 DB4" J4_L2="DB2 U"
run dbpre NODOOR=1 DBSIM=5433 DBPRE=1 J4_ORDER="DB1 U" J4_L1=DB1 J4_L2=U
run mainbind NODOOR=1 MAINBIND=1 J4_ORDER="S9 S10" J4_L1=S9 J4_L2=S10
run env NODOOR=1 J4_ORDER="S1 Q1 V4 V5" J4_L1="S1 Q1" J4_L2="V4 V5"
run ctl NODOOR=1 J4_ORDER="S1 U" J4_L1=S1 J4_L2=U
run udp NODOOR=1 J4_ORDER="S5 S6" J4_L1=S5 J4_L2=S6
run reuse NODOOR=1 REUSE=1 J4_ORDER="S7 S8" J4_L1=S7 J4_L2=S8
run bind NODOOR=1 J4_ORDER="S3 S4" J4_L1=S3 J4_L2=S4
run prelude NODOOR=1 J4_ORDER="S1 Q1 E2E V2 V3" J4_L1="S1 Q1 E2E" J4_L2="V2 V3"
fi
