#!/bin/bash
# patchcheck.sh : the patch for fx2keys. Each clearing test is evaluated by Postgres, with the column's own operators and
# the table's own unique indexes and exclusion constraints, against the differing rows (here lane 1's end = A's rows only,
# fresh has none of them). A later INSERT is tried inside a rolled-back transaction on a copy holding the differing rows;
# a clearing conjunct is counted against them. Any hit: READS.
P="/usr/lib/postgresql/16/bin/psql -h /tmp -p 25499 -X -U postgres -At"
$P -d postgres -c "drop database if exists fx2keys_dcopy" -c "create database fx2keys_dcopy template fx2keys_lane1" >/dev/null
try() { r=$($P -d fx2keys_dcopy -c "begin" -c "$1" -c "rollback" 2>&1 | grep -o 'ERROR: .*' | head -1); if [ -n "$r" ]; then echo "$2: READS ($r)"; else echo "$2: CLEARED"; fi; }
cnt() { n=$($P -d fx2keys_dcopy -c "$1"); [ "$n" != 0 ] && echo "$2: READS ($n differing row(s) match the conjunct)" || echo "$2: CLEARED"; }
try "insert into bookings (id, room, during) values (301, 1, '[2026-01-01 11:00,2026-01-01 13:00)')" C_excl
try "insert into users (id, email) values (302, 'bob@x.io')" C_lower
cnt "select count(*) from accounts where email = 'ann@x.io'" C_citext
cnt "select count(*) from tokens where id = 'A0EEBC99-9C0B-4EF8-BB6D-6BB9BD380A11'" C_uuid
$P -d postgres -c "drop database fx2keys_dcopy" >/dev/null
