#!/bin/bash
# live_d1_d5.sh PROTO OUT : D1 (an unlogged relation whose name holds a space) and D5 (a relation name holding U+2028)
# against a scratch PostgreSQL 16 on 127.0.0.1:25999 (trust, superuser app), as COMMANDS.txt; svcfp.py from PROTO.
P=$1; O=$2; mkdir -p $O; export FP_USER=app FP_DB=postgres FP_HOST=127.0.0.1 FP_PASSWORD=x
Q(){ psql -h 127.0.0.1 -p 25999 -U app -qAtX "$@"; }
Q -d postgres -c 'drop database if exists app5' -c 'drop database if exists aa' >/dev/null 2>&1
Q -d app -c 'drop table if exists t, "my tbl"' >/dev/null 2>&1
# D1
Q -d app -c 'create table t(x int); insert into t values (1)'
python3 $P/svcfp.py 25999 $O/js1.txt --jobstart; echo "jobstart exit $?" > $O/d1.log
Q -d app -c 'create unlogged table "my tbl"(x int); insert into "my tbl" values (42)'
python3 $P/svcfp.py 25999 $O/js1.txt > $O/d1-fp.txt 2>&1; echo "svcfp exit $?" >> $O/d1.log
python3 - $P $O/d1-fp.txt >> $O/d1.log <<'PY'
import sys; sys.path.insert(0, sys.argv[1]); import boundary
fp = open(sys.argv[2]).read(); B = [[0, 'h', 0, 'd']]
held, why = boundary.judge(fp, fp, B, B, [])
print('unlogged lines:', [l for l in fp.split('\n') if l.startswith('unlogged')]); print('held =', held, '| why =', repr(why))
print('D1', 'pass' if not held else 'FAIL')
PY
# D5 (D1's tables dropped first, so only the U+2028 name is in play)
Q -d app -c 'drop table if exists t, "my tbl"' >/dev/null 2>&1
Q -d postgres -c 'create database app5' -c 'create database aa'
Q -d app5 -c "create table pt(x int) partition by range (x)" -c "create table \"v$(printf ' ')item app5 pt q\"(a int)" -c "insert into \"v$(printf ' ')item app5 pt q\" values (1)"
python3 $P/svcfp.py 25999 $O/js5.txt --jobstart; echo "jobstart exit $?" > $O/d5.log
Q -d app5 -c "update \"v$(printf ' ')item app5 pt q\" set a = 1"; python3 $P/svcfp.py 25999 $O/js5.txt > $O/d5-lane.txt 2>&1; echo "svcfp lane exit $?" >> $O/d5.log
Q -d app5 -c "update \"v$(printf ' ')item app5 pt q\" set a = 999"; python3 $P/svcfp.py 25999 $O/js5.txt > $O/d5-verif.txt 2>&1; echo "svcfp verif exit $?" >> $O/d5.log
python3 - $P $O/d5-lane.txt $O/d5-verif.txt >> $O/d5.log <<'PY'
import sys; sys.path.insert(0, sys.argv[1]); import boundary
a, b = open(sys.argv[2]).read(), open(sys.argv[3]).read(); B = [[0, 'h', 0, 'd']]
held, why = boundary.judge(a, b, B, B, [])
print('fail-closed line:', [x for x in a.split('\n') if x.startswith('svcfp fail-closed')][:1]); print('held =', held, '| why =', repr(why[:200]))
print('D5', 'pass' if not held else 'FAIL')
PY
Q -d postgres -c 'drop database if exists app5' -c 'drop database if exists aa' >/dev/null 2>&1; Q -d app -c 'drop table if exists t, "my tbl"' >/dev/null 2>&1
