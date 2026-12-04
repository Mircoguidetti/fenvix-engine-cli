# M0: lanes auth + JOBPGPORT

The order: new-brain `gstack/projects/Mircoguidetti-fenvix-engine-cli/specs/20261204-lanes-auth-port.md`. It covers:
- E3 and E2;
- Amendment 1 (`merge.py`, given by message);
- spec Amendments 2, 3 and 4 (the triangle review's Amendments 3, 4 and 5).

Branch `claude/m0-lanes`. Every check below ran on **b513001**, which carries all of the code. The commit that adds
this report and its outputs changes no code. Machine: this container, 4 CPUs. Every result is MEASURED unless it
says otherwise.

Each check's raw output is in `harness/lanes/scan/auth/` and is also pasted in the appendix.

## Summary

| Item | Result |
|---|---|
| E3.1, the measured gateway | Implemented in `pgcopy.sh` and `lane_hba.py`. Fixture 10 (Postgres on the host network: no docker gateway, client seen at 127.0.0.1) ends with no lane database and WJ, on 4.1.12, 5.0.5, 5.1.2 and the 26432 guard. Before the fix it also caught a real case: a stale `toy-pg` container held port 25432, the new container came up with no network, and no lane database started. |
| E3.2, a job that names `pg_hba` runs WJ | Rule in `decide_m.py`. Fixture 11 ends WJ on every version. Probe: 0 test files name `pg_hba` in rekey, plur, capir, formbricks, unitae or yourtal; 1 in the toy (fixture 11). |
| E3.3, the re-checks | Fixture 8 (wrong password refused) and the 7 port fixtures pass on 4.1.12, 5.0.5 and 5.1.2. Fixture 9 (all-trust, no password accepted) passes on all three. plur `postgres-primary-store.test.ts` passes in a lane, 5 of 5 tests. |
| E3.4, truncated path on rekey | 0 files on each of shards 1–4 (the scan runs before Amendments 3–4). |
| E2, JOBPGPORT | Read by the proxy listener, `assign_m.py` `db_ports`, the `boundary.py` door exemption, `toy/testenv.sh` and `toy/serial.sh`. `TOYPORT=${TOYPORT:-25432}`. The guard on 4.1.12 passes at the default and at 26432: 7/7, and 11/11 with fixtures 8–11. |
| Amendment 1, `merge.py` | Both WJ paths of the reviewer's fixture end with a `merged.json`. Before the fix: `FileNotFoundError` on both. |
| Amendment 2, checks a–e | a, b, c, d and e pass. |
| Amendment 3, checks f–j | f: L = 200 loads; 512, 1024 and 4096 are refused. g: as specified. h: `Lost` lines in every rekey lane trace. i: both 300-byte paths UNPROVEN, printed as 201 bytes (199 plus bpftrace's `..`). j: 12 truncated-path lines, per-file cost 1.217. |
| Amendment 4, checks k–n | k, l, m and n pass. 0 `Lost` lines in the toy and rekey traces with the 4096-page buffer. |

## Notes, and where I went beyond the order

1. **Fixture 9's port.** Fixture 9's all-trust service needs its own port (TOYPORT + 1). It could not bind 25432 while
   the default toy container held it. `toy/serial.sh` also went on when the services were not up; it now stops.
   `toy/services.sh` refuses a container that does not own its port. I touched it because the order's 26432 guard
   needs the toy's Postgres to move.
2. **Blank lines (Amendment 3).** In my Amendment 3 version, blank lines carried no event. Amendment 4 replaced that:
   a blank line joins the record before it, and only blank lines at the end of the file are dropped.
3. **Where the `._pth` lines came from.** They came from the engine's own `python3` helpers in the lane's mount
   namespace, outside the job's tree. CPython opens `<python>\n._pth`. With Amendment 4 the line is joined back to
   its record, so it no longer sends every job to WJ. A path holding a newline inside the job's tree still fails
   closed.
4. **The sensor buffer.** `ulimit -l unlimited` does not take effect here: the limit stays 8192 (`rec/ulimit-l.txt`).
   bpftrace prints `couldn't set RLIMIT_MEMLOCK` but loads anyway. `SENSOR_RB` = 4096 loaded. With it, the toy
   calibration and rekey shard 1/4 (check m) record 0 `Lost` lines, where rekey's earlier lane traces had 6 to 30.
5. **rekey in check m.** The job still ends WJ: its prelude DNS (Prisma) is a door, and so are its teardown
   connects to Redis. Its slice-2 boundary failed because "lane 2 did not reach the reset hold of F55": in the
   configured singleFork arm, one worker process runs every file of the lane and fires its reset hold once, on the
   first file it runs.
6. **plur in check j.** The job is WJ:
   - a prelude truncated path (`statx`);
   - FP-1a (`/tmp/plur-parity-*`);
   - M6, with 11 unproven files, all on truncated paths.

   With L = 200 (bpftrace 0.20.2) that stays. The scan's S = 4 is reported as "fits pending doors", and it is not
   counted.
7. **Superseded runs.** Two earlier check chains (heads 9d35e26 and 8978b3f) were stopped when amendments arrived.
   Only the results on b513001 count. One result from 9d35e26 is kept as a file
   (`check-4.1.12-at-9d35e26.txt`).

## Appendix: every output

### pg_hba-probe.txt

```
E3 item 2, first probe (MEASURED, 2026-12-04, this container): git grep -l pg_hba <commit> -- '*.test.ts' '*.test.mts'
'*.test.mjs' '*.test.js' '*.spec.ts', on each app's pinned commit; the toy by grep on its fixture directories.
rekey 7e6f856: 0 test files name pg_hba (git grep exit 1: no match)
plur 8a64cfd: 0
capir 41150c3: 0
formbricks 56e4b4a: 0
unitae e2df57d: 0
yourtal 667432c: 0
toy (harness/lanes/proto/toy/mk.py, Vitest 4.1.12 tree): 1, fx11/f1.test.mjs (the fixture that must end WJ)
```

### E2-git-grep-5432.txt

```
$ git grep -n 5432 -- harness/lanes/proto ':!harness/lanes/proto/*/'   (as the order writes it; at b513001)
harness/lanes/proto/assign.py:50:        'serial': None, 'db_ports': [5432], 'config': {'custom_reporter': False, 'teardown': True}}
harness/lanes/proto/assign_m.py:69:        'db_ports': [int(os.environ.get('JOBPGPORT', '5432'))], 'config': {'custom_reporter': False, 'teardown': True}}
harness/lanes/proto/boundary.py:8:#     than to 127.0.0.1:5432, an AF_UNIX connect that returned -ENOENT, or a bind; any D line) and F reached the hold.
harness/lanes/proto/boundary.py:63:            if fam == 'inet' and addr == '127.0.0.1' and port == os.environ.get('JOBPGPORT', '5432'): continue
harness/lanes/proto/capir/app.sh:16:    $R "cd $B && DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/$d pnpm --filter @talent-signal/backend migrate" >&2 || return 3; done; }
harness/lanes/proto/capir/services.sh:4:for c in $(docker ps --format '{{.Names}}'); do case $c in cp-*) ;; *) docker port $c 2>/dev/null | grep -qE ':5432$' && { echo "port held by $c: refused"; exit 3; };; esac; done
harness/lanes/proto/capir/services.sh:5:docker inspect cp-pg >/dev/null 2>&1 || docker run -d --name cp-pg -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=lab-ci-only -e POSTGRES_DB=lab_regression_ci -p 127.0.0.1:5432:5432 postgres:18-alpine >/dev/null
harness/lanes/proto/capir/testenv.sh:8:DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/lab_regression_ci CONTACT_AGENT_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/lab_regression_ci AGENT_SESSION_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/lab_regression_ci \
harness/lanes/proto/capir/testenv.sh:9:MEETING_DRAFT_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/lab_regression_ci TIME_WORKSPACE_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/lab_regression_ci CHAT_MEDIA_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/lab_regression_ci \
harness/lanes/proto/capir/testenv.sh:10:GET_457_STAGE_HTTP_ACK_TEST_REQUIRED=1 ACCOUNT_EVALUATION_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/account_proof ACCOUNT_SETTINGS_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/account_proof \
harness/lanes/proto/capir/testenv.sh:11:ACCOUNT_IDENTITY_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/account_proof PERSISTENT_SESSION_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/capri_persistent_test_ci \
harness/lanes/proto/capir/testenv.sh:12:DESKTOP_PERSISTENT_SESSION_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/capri_persistent_test_ci PERSISTENT_SESSION_TEST_ARTIFACT_DIR=/tmp/persistent-session-proof \
harness/lanes/proto/capir/testenv.sh:13:CAPIR_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/capir_test_ci CAPIR_AUTH_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/capir_test_ci CAPIR_TEST_MEDIA_DIRECTORY=/home/runner/capir/build/capir-test-media \
harness/lanes/proto/capir/testenv.sh:14:GET_298_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/talent_signal_get298_ci GET_451_MEMORY_LITERAL_TEST_DATABASE_URL=postgresql://postgres:lab-ci-only@127.0.0.1:5432/talent_signal_get451_literal_ci GET_451_MEMORY_LITERAL_SQL_REQUIRED=1"
harness/lanes/proto/formbricks/app.sh:13:  PGPASSWORD=postgres psql "postgresql://postgres:postgres@localhost:5432/formbricks_ba_test" -v ON_ERROR_STOP=1 -qf $B/apps/web/integration/ba-test-schema-shape.sql >&2 || return 3; }
harness/lanes/proto/formbricks/services.sh:3:# the CI ports (5432, 6379). Apps run one at a time on this machine: if another app's containers hold those ports, the
harness/lanes/proto/formbricks/services.sh:7:for c in $(docker ps --format '{{.Names}}'); do case $c in fb-*|formbricks-authzed-ci) ;; *) docker port $c 2>/dev/null | grep -qE ':(5432|6379)$' && { echo "port held by $c: refused"; exit 3; };; esac; done
harness/lanes/proto/formbricks/services.sh:8:docker inspect fb-pg >/dev/null 2>&1 || docker run -d --name fb-pg -e POSTGRES_DB=postgres -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:5432:5432 $PG >/dev/null
harness/lanes/proto/formbricks/services.sh:11:for i in $(seq 1 300); do PGPASSWORD=postgres psql -h localhost -p 5432 -U postgres -d postgres -qAtc 'select 1' >/dev/null 2>&1 && { echo "formbricks services up"; exit 0; }; sleep 0.2; done
harness/lanes/proto/formbricks/setup.sh:18:  sed -i 's|DATABASE_URL=.*|DATABASE_URL=postgresql://postgres:postgres@localhost:5432/formbricks_ba_test?schema=public|' .env && \
harness/lanes/proto/pgcopy.sh:29:SEEN=$(PGPASSWORD=$DBPASS psql -h localhost -p ${HOSTPGPORT:-5432} -U $DBUSER -d $DBMAINT -qAtX -c "select host(inet_client_addr())" 2>&1)
harness/lanes/proto/plur/services.sh:4:# the copy through the proxy on 5432 whatever the host port is).
harness/lanes/proto/plur/services.sh:5:PLPORT=${PLPORT:-5432}
harness/lanes/proto/plur/services.sh:7:docker inspect pl-pg >/dev/null 2>&1 || docker run -d --name pl-pg -e POSTGRES_USER=plur_test -e POSTGRES_PASSWORD=plur_test_only -e POSTGRES_DB=plur_test -p 127.0.0.1:$PLPORT:5432 pgvector/pgvector:pg16 >/dev/null
harness/lanes/proto/plur/testenv.sh:7:PLUR_TEST_POSTGRES_URL=postgresql://plur_test:plur_test_only@localhost:5432/plur_test \
harness/lanes/proto/rekey/setup.sh:3:# run on this machine as the job user (runner, uid 1001). Services as GitHub starts them: postgres:16-alpine on 5432,
harness/lanes/proto/rekey/setup.sh:19:  docker run -d --name rk-pg -e POSTGRES_USER=rekey -e POSTGRES_PASSWORD=rekey -e POSTGRES_DB=rekey -p 5432:5432 postgres:16-alpine >/dev/null
harness/lanes/proto/rekey/testenv.sh:8:TEST_DATABASE_URL=postgresql://rekey:rekey@localhost:5432/rekey_test?schema=public REDIS_URL=redis://localhost:6379 \
harness/lanes/proto/run_lane.sh:25:fp(){ [ "$MODE" = wj ] && return 0; PGPASSWORD=rekey psql -h 127.0.0.1 -p 5432 -U rekey -d rekey_test -qAtX -c "select pg_current_wal_lsn()" > $S/fp-$1.txt 2>&1; }
harness/lanes/proto/run_lane.sh:28:  # the image's postgres as the image's postgres user, on 127.0.0.1:5432 in the lane's network namespace only
harness/lanes/proto/run_lane.sh:37:    su-exec postgres postgres -D /var/lib/postgresql/data -c listen_addresses=127.0.0.1 -p 5432 > $S/pg.log 2>&1 &
harness/lanes/proto/run_lane.sh:39:  until pg_isready -q -h 127.0.0.1 -p 5432; do sleep 0.05; done
harness/lanes/proto/run_lane_m.sh:3:# MODE lane:   as run_lane.sh's lane, with M2's services: the lane's Postgres listens on 127.0.0.1:15432 and the engine
harness/lanes/proto/run_lane_m.sh:4:#              proxy (proxy.py, byte hashes per connection and hold interval) serves the job's port 5432; both are
harness/lanes/proto/run_lane_m.sh:41:      k=$(PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15432 -U $DBUSER -d $DBMAINT -qAtX -c "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()" 2>/dev/null)
harness/lanes/proto/run_lane_m.sh:45:  PGPASSWORD=$DBPASS python3 $H/readset.py ${2:-stats} 127.0.0.1 15432 $DBUSER $DBNAME > $1 2>&1; return 0; }
harness/lanes/proto/run_lane_m.sh:49:  chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D $c -X stream -c fast > $S/rsnap-$1.log 2>&1
harness/lanes/proto/run_lane_m.sh:74:    $SUEX postgres postgres -D $PGD -c listen_addresses=127.0.0.1 -p 15432 $PGLOG > $S/pg.log 2>&1 &
harness/lanes/proto/run_lane_m.sh:76:  for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p 15432 && break; sleep 0.05; done
harness/lanes/proto/run_lane_m.sh:77:  if ! pg_isready -q -h 127.0.0.1 -p 15432; then   # no database within 60 s: the lane ends, its boundary or file fails
harness/lanes/proto/run_lane_m.sh:79:  python3 $H/proxy.py ${JOBPGPORT:-5432} 15432 $S/proxy.sock > $S/proxy.log 2>&1 & PXPID=$!
harness/lanes/proto/run_lane_m.sh:83:  if [ "$MODE" = verify ] || [ "$MODE" = fresh ]; then cp /lanes/1/jobstart-fn.txt $S/jobstart-fn.txt; else python3 $H/svcfp.py 15432 $S/jobstart-fn.txt --jobstart; fi
harness/lanes/proto/run_lane_m.sh:95:      elif [ -z "${NODB:-}" ]; then FP_ITEMS=$S/rfp-$rest.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/rfp-$rest.txt 2>&1; fi
harness/lanes/proto/run_lane_m.sh:109:    FP_ITEMS=$S/prefp.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/prefp.txt 2>&1
harness/lanes/proto/run_lane_m.sh:110:    t=$(date +%s%N); chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D /var/lib/postgresql/snap -X stream -c fast > $S/snap-db.log 2>&1
harness/lanes/proto/run_lane_m.sh:115:  if [ "$id" = pre ] && [ "$MODE" = lane ] && [ -z "${NODB:-}" ]; then FP_ITEMS=$S/prefp.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/prefp.txt 2>&1; fi
harness/lanes/proto/run_lane_m.sh:129:    chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D /var/lib/postgresql/snap -X stream -c fast > $S/snap-db.log 2>&1
harness/lanes/proto/run_lane_m.sh:137:    n=$(PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15432 -U $DBUSER -d $DBMAINT -qAtX -c "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()" 2>/dev/null)
harness/lanes/proto/run_m.sh:26:DBUSER=$DBUSER DBPASS=$DBPASS DBMAINT=$DBMAINT HOSTPGPORT=${HOSTPGPORT:-${JOBPGPORT:-5432}} bash $H/pgcopy.sh $PGC $PGIMG $PGSRC > $O/pgcopy.txt 2>&1; phase pgcopy
harness/lanes/proto/toy/mk.py:3:# rekey_test, the job's port 5432), one fixture per directory, picked by TOYFIX. globalSetup creates the tables (idempotent,
harness/lanes/proto/toy/run_all.sh:6:  APP=toy TOYV=$V TOYFIX=fx9 TOYAUTH=trust TOYPORT=$((${TOYPORT:-25432}+1)) bash $H/scan_app.sh 1/1 $O/v$V-fx9 > $O/v$V-fx9.out 2>&1
harness/lanes/proto/toy/serial.sh:7:setpriv --reuid=1001 --regid=1001 --init-groups env -i ${TESTENV/localhost:${JOBPGPORT:-5432}/localhost:$TOYPORT} sh -c "cd $APIDIR && $(testcmd $O/results.json)" > $O/console.txt 2>&1
harness/lanes/proto/toy/services.sh:7:if [ "${TOYNET:-}" = host ]; then N=(--network host -e PGPORT=$TOYPORT); C=(); else N=(-p 127.0.0.1:$TOYPORT:5432); C=(); fi
harness/lanes/proto/toy/services.sh:11:if [ "${TOYNET:-}" != host ] && [ "$(docker port $TOYPG 5432/tcp 2>/dev/null | head -1)" != "127.0.0.1:$TOYPORT" ]; then echo "$TOYPG does not publish 127.0.0.1:$TOYPORT"; exit 1; fi
harness/lanes/proto/toy/testenv.sh:2:# per-file arm (forks, isolate, no file parallelism); the lanes reach the database on the job's port 5432 (the proxy),
harness/lanes/proto/toy/testenv.sh:4:TOYV=${TOYV:-4.1.12}; TOYFIX=${TOYFIX:-fx1}; TOYPORT=${TOYPORT:-25432}; SHARD=${SHARD:-1/1}
harness/lanes/proto/toy/testenv.sh:6:TEST_DATABASE_URL=postgresql://toy:toy@localhost:${JOBPGPORT:-5432}/toy_test"
harness/lanes/proto/unitae/app.sh:11:  psql "postgresql://unitae:unitae@localhost:5432/unitae_test" -qc "CREATE ROLE unitae_app LOGIN PASSWORD 'unitae_app' NOSUPERUSER;" -c "GRANT unitae_app TO unitae;" >&2 || return 3
harness/lanes/proto/unitae/services.sh:4:for c in $(docker ps --format '{{.Names}}'); do case $c in un-*) ;; *) docker port $c 2>/dev/null | grep -qE ':(5432|6379)$' && { echo "port held by $c: refused"; exit 3; };; esac; done
harness/lanes/proto/unitae/services.sh:5:docker inspect un-pg >/dev/null 2>&1 || docker run -d --name un-pg -e POSTGRES_USER=unitae -e POSTGRES_PASSWORD=unitae -e POSTGRES_DB=unitae_test -p 127.0.0.1:5432:5432 postgres:17-alpine >/dev/null
harness/lanes/proto/unitae/testenv.sh:8:DB_URL=postgresql://unitae:unitae@localhost:5432/unitae_test DB_RUNTIME_URL=postgresql://unitae_app:unitae_app@localhost:5432/unitae_test \

$ the same, the app and toy folders excluded (:(exclude,glob)harness/lanes/proto/*/**)
harness/lanes/proto/assign.py:50:        'serial': None, 'db_ports': [5432], 'config': {'custom_reporter': False, 'teardown': True}}
harness/lanes/proto/assign_m.py:69:        'db_ports': [int(os.environ.get('JOBPGPORT', '5432'))], 'config': {'custom_reporter': False, 'teardown': True}}
harness/lanes/proto/boundary.py:8:#     than to 127.0.0.1:5432, an AF_UNIX connect that returned -ENOENT, or a bind; any D line) and F reached the hold.
harness/lanes/proto/boundary.py:63:            if fam == 'inet' and addr == '127.0.0.1' and port == os.environ.get('JOBPGPORT', '5432'): continue
harness/lanes/proto/pgcopy.sh:29:SEEN=$(PGPASSWORD=$DBPASS psql -h localhost -p ${HOSTPGPORT:-5432} -U $DBUSER -d $DBMAINT -qAtX -c "select host(inet_client_addr())" 2>&1)
harness/lanes/proto/run_lane.sh:25:fp(){ [ "$MODE" = wj ] && return 0; PGPASSWORD=rekey psql -h 127.0.0.1 -p 5432 -U rekey -d rekey_test -qAtX -c "select pg_current_wal_lsn()" > $S/fp-$1.txt 2>&1; }
harness/lanes/proto/run_lane.sh:28:  # the image's postgres as the image's postgres user, on 127.0.0.1:5432 in the lane's network namespace only
harness/lanes/proto/run_lane.sh:37:    su-exec postgres postgres -D /var/lib/postgresql/data -c listen_addresses=127.0.0.1 -p 5432 > $S/pg.log 2>&1 &
harness/lanes/proto/run_lane.sh:39:  until pg_isready -q -h 127.0.0.1 -p 5432; do sleep 0.05; done
harness/lanes/proto/run_lane_m.sh:3:# MODE lane:   as run_lane.sh's lane, with M2's services: the lane's Postgres listens on 127.0.0.1:15432 and the engine
harness/lanes/proto/run_lane_m.sh:4:#              proxy (proxy.py, byte hashes per connection and hold interval) serves the job's port 5432; both are
harness/lanes/proto/run_lane_m.sh:41:      k=$(PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15432 -U $DBUSER -d $DBMAINT -qAtX -c "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()" 2>/dev/null)
harness/lanes/proto/run_lane_m.sh:45:  PGPASSWORD=$DBPASS python3 $H/readset.py ${2:-stats} 127.0.0.1 15432 $DBUSER $DBNAME > $1 2>&1; return 0; }
harness/lanes/proto/run_lane_m.sh:49:  chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D $c -X stream -c fast > $S/rsnap-$1.log 2>&1
harness/lanes/proto/run_lane_m.sh:74:    $SUEX postgres postgres -D $PGD -c listen_addresses=127.0.0.1 -p 15432 $PGLOG > $S/pg.log 2>&1 &
harness/lanes/proto/run_lane_m.sh:76:  for i in $(seq 1 1200); do pg_isready -q -h 127.0.0.1 -p 15432 && break; sleep 0.05; done
harness/lanes/proto/run_lane_m.sh:77:  if ! pg_isready -q -h 127.0.0.1 -p 15432; then   # no database within 60 s: the lane ends, its boundary or file fails
harness/lanes/proto/run_lane_m.sh:79:  python3 $H/proxy.py ${JOBPGPORT:-5432} 15432 $S/proxy.sock > $S/proxy.log 2>&1 & PXPID=$!
harness/lanes/proto/run_lane_m.sh:83:  if [ "$MODE" = verify ] || [ "$MODE" = fresh ]; then cp /lanes/1/jobstart-fn.txt $S/jobstart-fn.txt; else python3 $H/svcfp.py 15432 $S/jobstart-fn.txt --jobstart; fi
harness/lanes/proto/run_lane_m.sh:95:      elif [ -z "${NODB:-}" ]; then FP_ITEMS=$S/rfp-$rest.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/rfp-$rest.txt 2>&1; fi
harness/lanes/proto/run_lane_m.sh:109:    FP_ITEMS=$S/prefp.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/prefp.txt 2>&1
harness/lanes/proto/run_lane_m.sh:110:    t=$(date +%s%N); chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D /var/lib/postgresql/snap -X stream -c fast > $S/snap-db.log 2>&1
harness/lanes/proto/run_lane_m.sh:115:  if [ "$id" = pre ] && [ "$MODE" = lane ] && [ -z "${NODB:-}" ]; then FP_ITEMS=$S/prefp.items python3 $H/svcfp.py 15432 $S/jobstart-fn.txt > $S/prefp.txt 2>&1; fi
harness/lanes/proto/run_lane_m.sh:129:    chroot $D/img $SUEX postgres pg_basebackup -h /var/run/postgresql -p 15432 -U $DBUSER -D /var/lib/postgresql/snap -X stream -c fast > $S/snap-db.log 2>&1
harness/lanes/proto/run_lane_m.sh:137:    n=$(PGPASSWORD=$DBPASS psql -h 127.0.0.1 -p 15432 -U $DBUSER -d $DBMAINT -qAtX -c "select count(*) from pg_stat_activity where backend_type='client backend' and pid<>pg_backend_pid()" 2>/dev/null)
harness/lanes/proto/run_m.sh:26:DBUSER=$DBUSER DBPASS=$DBPASS DBMAINT=$DBMAINT HOSTPGPORT=${HOSTPGPORT:-${JOBPGPORT:-5432}} bash $H/pgcopy.sh $PGC $PGIMG $PGSRC > $O/pgcopy.txt 2>&1; phase pgcopy

$ the same with -w (whole word: 15432, the lane server's own port, left out)
harness/lanes/proto/assign.py:50:        'serial': None, 'db_ports': [5432], 'config': {'custom_reporter': False, 'teardown': True}}
harness/lanes/proto/assign_m.py:69:        'db_ports': [int(os.environ.get('JOBPGPORT', '5432'))], 'config': {'custom_reporter': False, 'teardown': True}}
harness/lanes/proto/boundary.py:8:#     than to 127.0.0.1:5432, an AF_UNIX connect that returned -ENOENT, or a bind; any D line) and F reached the hold.
harness/lanes/proto/boundary.py:63:            if fam == 'inet' and addr == '127.0.0.1' and port == os.environ.get('JOBPGPORT', '5432'): continue
harness/lanes/proto/pgcopy.sh:29:SEEN=$(PGPASSWORD=$DBPASS psql -h localhost -p ${HOSTPGPORT:-5432} -U $DBUSER -d $DBMAINT -qAtX -c "select host(inet_client_addr())" 2>&1)
harness/lanes/proto/run_lane.sh:25:fp(){ [ "$MODE" = wj ] && return 0; PGPASSWORD=rekey psql -h 127.0.0.1 -p 5432 -U rekey -d rekey_test -qAtX -c "select pg_current_wal_lsn()" > $S/fp-$1.txt 2>&1; }
harness/lanes/proto/run_lane.sh:28:  # the image's postgres as the image's postgres user, on 127.0.0.1:5432 in the lane's network namespace only
harness/lanes/proto/run_lane.sh:37:    su-exec postgres postgres -D /var/lib/postgresql/data -c listen_addresses=127.0.0.1 -p 5432 > $S/pg.log 2>&1 &
harness/lanes/proto/run_lane.sh:39:  until pg_isready -q -h 127.0.0.1 -p 5432; do sleep 0.05; done
harness/lanes/proto/run_lane_m.sh:4:#              proxy (proxy.py, byte hashes per connection and hold interval) serves the job's port 5432; both are
harness/lanes/proto/run_lane_m.sh:79:  python3 $H/proxy.py ${JOBPGPORT:-5432} 15432 $S/proxy.sock > $S/proxy.log 2>&1 & PXPID=$!
harness/lanes/proto/run_m.sh:26:DBUSER=$DBUSER DBPASS=$DBPASS DBMAINT=$DBMAINT HOSTPGPORT=${HOSTPGPORT:-${JOBPGPORT:-5432}} bash $H/pgcopy.sh $PGC $PGIMG $PGSRC > $O/pgcopy.txt 2>&1; phase pgcopy
```

### merge-wj-paths.txt

```
Triangle review round 2, patch 2: merge.py on the reviewer's fixture (new-brain 1c7e22e fixtures/triangle-r2/wjout), MEASURED.
Path 1: no next.txt (decide_m crash). Path 2: next.txt=wj, no decision.json, rec/plan.json, rec/keys.json (orders differ / lane dead before pre).
== before (merge.py at 04a65bb), path 1:
FileNotFoundError: [Errno 2] No such file or directory: '/tmp/claude-0/wjout/wjout/next.txt'
== before, path 2:
FileNotFoundError: [Errno 2] No such file or directory: '/tmp/claude-0/wjout2/decision.json'
== after, path 1: python3 harness/lanes/proto/merge.py <wjout>
merged: 1 files, 2 tests, from {'wj': 1}
merged.json: {"/tmp/claude-0/-home-user/8ae3d65a-ea89-594a-b548-7e3144fdfefd/scratchpad/r2/vt/apps/web/test/dup.test.js": {"store other": "failed","store saves": "passed"}}
== after, path 2:
merged: 1 files, 2 tests, from {'wj': 1}
merged.json: {"/tmp/claude-0/-home-user/8ae3d65a-ea89-594a-b548-7e3144fdfefd/scratchpad/r2/vt/apps/web/test/dup.test.js": {"store other": "failed","store saves": "passed"}}
```

### check-a.txt

```
$ python3 -I <fixtures>/triangle-a3/resolve_probe.py harness/lanes/proto/analyze_m.py
/a/b/.. [('any', ''), ('p', '/a')]
/a/../b [('p', '/b'), ('s', 'b')]
/a/b/../ [('any', ''), ('p', '/a')]
/.. [('any', ''), ('p', '/')]
/x/y/../../z [('p', '/z'), ('s', 'z')]
```

### check-b.txt

```
$ (check b, from the repo root)
scan_app 1/1: the configured serial did not run (see /tmp/tmp.I5dvD7bpnw/g/serial.log): scan refused
exit=3
scan_app 1/1: the configured serial did not run (see /tmp/tmp.I5dvD7bpnw/g/serial.log): scan refused
exit=3
$ git status --short
(end of git status)
```

### check-c.txt

```
$ (check c) cat next.txt before: none; files: ./decision.json ./next.txt ./rec/1/results.json ./rec/keys.json ./rec/plan.json 
phase analysis
phase wj
gzip: /lanes/trace*.out: No such file or directory
NEXT=wj
$ cat merged-sources.json
{
"a.test.ts": "wj"
}
$ cat merge.txt
merged: 1 files, 1 tests, from {'wj': 1}
lane files named in merged-sources.json: 0
```

### check-d.txt

```
$ (check d) one-off probe of decide_m.py res_path, the function only (exec of its def with a cwd table)
/a/b/..  absolute               now ('any', '')            before ('p', '/a')
/a/../b  absolute               now ('any', '')            before ('p', '/b')
../x     relative, cwd /w/app   now ('any', '')            before ('p', '/w/x')
../x     relative, no cwd       now ('s', 'x')             before ('s', 'x')
/a/b     absolute, no ..        now ('p', '/a/b')          before ('p', '/a/b')
x/y      relative, cwd, no ..   now ('p', '/w/app/x/y')    before ('p', '/w/app/x/y')
```

### check-f.txt

```
$ BPFTRACE_MAX_STRLEN=200 timeout 60 bpftrace -q sensor2.bt 0 0 0 -c /bin/true
exit=0
ERROR: Unknown error -1: couldn't set RLIMIT_MEMLOCK for bpftrace. If your program is not loading, you can try "ulimit -l 8192" to fix the problem
sensor2.bt:188:167-169: WARNING: Addrspace mismatch
tracepoint:syscalls:sys_enter_socket /(curtask->nsproxy->mnt_ns->ns.inum == $1 || curtask->nsproxy->mnt_ns->ns.inum == $2 || curtask->nsproxy->mnt_ns->ns.inum == $3) && args.family == 16/ { @sp[tid] =
$ BPFTRACE_MAX_STRLEN=512 timeout 60 bpftrace -q sensor2.bt 0 0 0 -c /bin/true
exit=1
ERROR: 'BPFTRACE_MAX_STRLEN' 512 exceeds the current maximum of 200 bytes.
This limitation is because strings are currently stored on the 512 byte BPF stack.
Long strings will be pursued in: https://github.com/iovisor/bpftrace/issues/305
$ BPFTRACE_MAX_STRLEN=1024 timeout 60 bpftrace -q sensor2.bt 0 0 0 -c /bin/true
exit=1
ERROR: 'BPFTRACE_MAX_STRLEN' 1024 exceeds the current maximum of 200 bytes.
This limitation is because strings are currently stored on the 512 byte BPF stack.
Long strings will be pursued in: https://github.com/iovisor/bpftrace/issues/305
$ BPFTRACE_MAX_STRLEN=4096 timeout 60 bpftrace -q sensor2.bt 0 0 0 -c /bin/true
exit=1
ERROR: 'BPFTRACE_MAX_STRLEN' 4096 exceeds the current maximum of 200 bytes.
This limitation is because strings are currently stored on the 512 byte BPF stack.
Long strings will be pursued in: https://github.com/iovisor/bpftrace/issues/305
```

### check-g.txt

```
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a4/fx/ascii0
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a4/fx/short0
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/eeeeeeeeeeeeeeeeeeee/eeeeeeeeeeeeeeeeeeee/node_modules_pkg_x_y_z_qqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqqq.js (looked up as /w/eeeeeeeeeee
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a4/fx/utf80
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a4/fx/utf81
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a4/fx/lost
JOB -> WJ: sensor lost events: Lost 1 events
a lane 1 lookups 1 writes 0 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> PROVEN
```

### check-h.txt

```
$ grep -c '^Lost' on every trace*.out(.gz) and trace*.err in this container's records (rekey: /srv/scan/rekey-*/scan/rec, /srv/s1/*/rec, /srv/sq/q1/rec; plur: /srv/pghba/plur-f9/rec; capir: none run here)
0  /srv/scan/rekey-1/scan/rec/trace-p.out.gz
19  /srv/scan/rekey-1/scan/rec/trace.out.gz
0  /srv/scan/rekey-1/scan/rec/trace.err
0  /srv/scan/rekey-2/scan/rec/trace-p.out.gz
30  /srv/scan/rekey-2/scan/rec/trace.out.gz
0  /srv/scan/rekey-2/scan/rec/trace.err
0  /srv/scan/rekey-3/scan/rec/trace-p.out.gz
6  /srv/scan/rekey-3/scan/rec/trace.out.gz
0  /srv/scan/rekey-3/scan/rec/trace.err
0  /srv/scan/rekey-4/scan/rec/trace-p.out.gz
10  /srv/scan/rekey-4/scan/rec/trace.out.gz
0  /srv/scan/rekey-4/scan/rec/trace.err
0  /srv/s1/r1/rec/trace-v2.out.gz
1  /srv/s1/r1/rec/trace-wj.out.gz
15  /srv/s1/r1/rec/trace.out.gz
0  /srv/s1/r1/rec/trace-v2.err
0  /srv/s1/r1/rec/trace-wj.err
0  /srv/s1/r1/rec/trace.err
0  /srv/s1/r2/rec/trace-v2.out.gz
0  /srv/s1/r2/rec/trace-wj.out.gz
5  /srv/s1/r2/rec/trace.out.gz
0  /srv/s1/r2/rec/trace-v2.err
0  /srv/s1/r2/rec/trace-wj.err
0  /srv/s1/r2/rec/trace.err
0  /srv/s1/r3/rec/trace-v2.out.gz
0  /srv/s1/r3/rec/trace-wj.out.gz
10  /srv/s1/r3/rec/trace.out.gz
0  /srv/s1/r3/rec/trace-v2.err
0  /srv/s1/r3/rec/trace-wj.err
0  /srv/s1/r3/rec/trace.err
0  /srv/s1/r-noov/rec/trace-v2.out.gz
1  /srv/s1/r-noov/rec/trace-wj.out.gz
7  /srv/s1/r-noov/rec/trace.out.gz
0  /srv/s1/r-noov/rec/trace-v2.err
0  /srv/s1/r-noov/rec/trace-wj.err
0  /srv/s1/r-noov/rec/trace.err
0  /srv/s1/clean/proto/rec/trace-v2.out.gz
0  /srv/s1/clean/proto/rec/trace-wj.out.gz
4  /srv/s1/clean/proto/rec/trace.out.gz
0  /srv/s1/clean/proto/rec/trace-v2.err
0  /srv/s1/clean/proto/rec/trace-wj.err
0  /srv/s1/clean/proto/rec/trace.err
0  /srv/sq/q1/rec/trace-p.out.gz
0  /srv/sq/q1/rec/trace-v2.out.gz
0  /srv/sq/q1/rec/trace-wj.out.gz
2  /srv/sq/q1/rec/trace.out.gz
0  /srv/sq/q1/rec/trace-v2.err
0  /srv/sq/q1/rec/trace-wj.err
0  /srv/sq/q1/rec/trace.err
0  /srv/pghba/plur-f9/rec/trace-p.out.gz
1  /srv/pghba/plur-f9/rec/trace.out.gz
0  /srv/pghba/plur-f9/rec/trace.err
$ distinct lines of every trace*.err above (count, line)
     35 tracepoint:syscalls:sys_enter_socket /(curtask->nsproxy->mnt_ns->ns.inum == $1 || curtask->nsproxy->mnt_ns->ns.inum == $2 || curtask->nsproxy->mnt_ns->ns.inum == $3) && args.family == 16/ { @s
     35 ERROR: Unknown error -1: couldn't set RLIMIT_MEMLOCK for bpftrace. If your program is not loading, you can try "ulimit -l 8192" to fix the problem
     35                                                                                                                                                                       ~~
     32 /home/user/fenvix-engine-cli/harness/lanes/proto/sensor2.bt:188:167-169: WARNING: Addrspace mismatch
      3 /srv/proto-rekey/sensor2.bt:188:167-169: WARNING: Addrspace mismatch
```

### check-i.txt

```
JOB -> WJ: sensor lost events: ._pth (and 43 more lines)
F0 lane 1 lookups 433 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
F1 lane 2 lookups 401 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
ASCII path (written 300 bytes): recorded 201 bytes, 201 characters after decoding, ends in a replacement character: False (x2 records)
UTF-8 (2-byte) path (written 300 bytes): recorded 201 bytes, 105 characters after decoding, ends in a replacement character: False (x1 records)
```

### check-j.txt

```
$ (check j) APP=plur bash harness/lanes/proto/scan_app.sh 1/1 <OUT>   (head b513001)
scan_app 1/1 done
truncated-path lines in analyze_m.txt: 12  (12 before)
JOB -> WJ: prelude fail-closed: statx truncated path | FP-1 a: F0 (lane 1) wrote /tmp/plur-parity-5yfDoL; a lane-persistent process looked it up as any | M6: 11 files unproven (F0: fail-closed: openat truncated path | fail-closed: statx truncated path)
trigger counts: {"overlap_unproven": 0, "boundaries_failed": 0, "analyze_m": 1, "prelude_teardown_red": 0, "FP-1a": 1, "FP-1b": 0, "FP-1c": 0, "FP-2": 0, "B4": 1}
per-file cost 1.2169565604371344 (1.218 before)
result {'S': 4, 'cuts': [2, 4, 8], 'longest': 8.254372035, 'total': 22.048818962000002, 'status': 'fits pending doors', 'counted': False, 'door_kinds': ['other'], 'ceiling': 2.1949580080927378}
configured serial: 122 passed, 0 failed, 0 skipped
^Lost in trace-p.out: 0
^Lost in trace.out: 0
```

### check-rb.txt

```
$ ulimit -l (before): 8192
$ ulimit -l unlimited 2>/dev/null || true; ulimit -l: 8192
$ BPFTRACE_MAX_STRLEN=200 BPFTRACE_PERF_RB_PAGES=4096 timeout 90 bpftrace -q sensor2.bt 0 0 0 -c /bin/true
exit=0
ERROR: Unknown error -1: couldn't set RLIMIT_MEMLOCK for bpftrace. If your program is not loading, you can try "ulimit -l 8192" to fix the problem
$ BPFTRACE_MAX_STRLEN=200 BPFTRACE_PERF_RB_PAGES=2048 timeout 90 bpftrace -q sensor2.bt 0 0 0 -c /bin/true
exit=0
ERROR: Unknown error -1: couldn't set RLIMIT_MEMLOCK for bpftrace. If your program is not loading, you can try "ulimit -l 8192" to fix the problem
$ BPFTRACE_MAX_STRLEN=200 BPFTRACE_PERF_RB_PAGES=1024 timeout 90 bpftrace -q sensor2.bt 0 0 0 -c /bin/true
exit=0
ERROR: Unknown error -1: couldn't set RLIMIT_MEMLOCK for bpftrace. If your program is not loading, you can try "ulimit -l 8192" to fix the problem
```

### check-k.txt

```
$ (check k) APP=toy TOYV=4.1.12 TOYFIX=fx12 NOWJ=1 C1=1 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 2  (head b513001)
JOB -> lanes (no WJ trigger)
F0 lane 1 lookups 433 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
F1 lane 2 lookups 401 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat truncated path
sensor lost events lines in analyze_m.txt/decision.txt: /srv/fin/k-cal/analyze_m.txt:0 /srv/fin/k-cal/decision.txt:0 
^Lost in trace-p.out: 0
^Lost in trace-v2.out: 0
^Lost in trace.out: 0
rec/rbpages.txt: 4096; rec/ulimit-l.txt: 8192; rec/sensor-killed: absent
$ tail -c 64 trace.out | od -c
0000000   2   3   4   9       2   7   1   3   0       2   7   1   3   0
0000020       n   e   w   f   s   t   a   t   a   t       3       2   5
0000040   6       0       5   5   b   c   7   2   4   5   e   c   c   9
0000060 037   m   a   i   n  \n  \n  \n  \n  \n  \n  \n  \n  \n  \n  \n
0000100
```

### check-l.txt

```
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/cr
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d/f (looked up as /w/d)
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/crlftr
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> UNPROVEN: fail-closed: chdir path holds a newline or unit separator
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat path holds a newline or unit separator | fail-closed: openat truncated path
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/eus
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> UNPROVEN: fail-closed: exec name holds a newline or unit separator
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/f (looked up as /w/f)
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/exus
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat path holds a newline or unit separator
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/ab (looked up as /w/ab) | fail-closed: exec name holds a newline or unit separator
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/forge
JOB -> WJ: a record of no known namespace: E 1 2 (and 1 more)
a lane 1 lookups 2 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d/f (looked up as /w/d)
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/forge2
JOB -> WJ: a record of no known namespace: E 1 2/f (and 1 more)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d (looked up as /w/d)
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/forge3
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d (looked up as /w/d)
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/lost
JOB -> WJ: sensor lost events: Lost 3 events
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> PROVEN
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/mapdump
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: fail-closed: no complete window in the record
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/nl
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat path holds a newline or unit separator
b lane 2 lookups 1 writes 0 leftover 0 -> PROVEN
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/nlend
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> UNPROVEN: fail-closed: openat path holds a newline or unit separator
b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/nnl
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> UNPROVEN: fail-closed: connect unix path holds a newline or unit separator
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/f (looked up as /w/f)
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/nus
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> UNPROVEN: fail-closed: connect unix path holds a newline or unit separator
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/f (looked up as /w/f)
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/plain
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/f (looked up as /w/f)
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/pth
JOB -> lanes (no WJ trigger)
a lane 1 lookups 1 writes 1 leftover 0 -> PROVEN
b lane 2 lookups 1 writes 0 leftover 0 -> PROVEN
$ LANG=C.UTF-8 python3 -I harness/lanes/proto/analyze_m.py <fixtures>/triangle-a5/fx/us
JOB -> lanes (no WJ trigger)
a lane 1 lookups 2 writes 1 leftover 0 -> UNPROVEN: fail-closed: chdir path holds a newline or unit separator
b lane 2 lookups 1 writes 0 leftover 0 -> UNPROVEN: a wrote /w/dx/f (looked up as /w/dx/f) | fail-closed: openat path holds a newline or unit separator
$ (check l, boundary) fx/pth as trace-v2.out: D = a copy of fx/pth with trace.out renamed trace-v2.out and v2/ns = 2/ns; boundary.doors("v2")
doors(v2): []
OK: no "boundary not held"
```

### check-m.txt

```
$ (check m) bash harness/lanes/proto/proto_m.sh <OUT> 2   (rekey, SHARD 1/4, as configured; head b513001)
^Lost in trace-v2.out: 0
^Lost in trace-wj.out: 0
^Lost in trace.out: 0
$ grep ^JOB decision.txt
JOB -> WJ: prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53 | teardown door: connect job-start port 6379 | teardown of lane 1 (R10-2): connect inet 127.0.0.1:6379 | teardown of lane 2 (R10-2): connect inet 127.0.0.1:41433 | boundary of slice 2 failed: lane 2 did not reach the reset hold of F55 | FP-1 b: a lane-persistent network call after the pre hold (connect inet 127.0.0.1:5432 (pid 11336, F0 window, lane 1); 1467 in all) | M6: 72 files unproven (F3: door: connect 8.8.4.4:53 | door: connect 8.8.8.8:53)
$ cat boundary.txt
{"slice": 2, "first": "F55", "verification": "v2", "held": false, "why": "lane 2 did not reach the reset hold of F55"}
$ cat rec/rbpages.txt: 4096
rec/ulimit-l.txt: 8192; rec/sensor-killed: absent
'sensor lost events' in decision.txt: 0; 'boundary not held' in boundary.txt: 0
prep 11108
pgcopy 2485
store 32
index 4227
lanes 384789
verify 36928
analysis 70702
wj 427003
total 943420
```

### check-e-n-4.1.12.txt

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.830938186, "total": 6.286752144, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling": 8.226845408209464}
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-set rule
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'passed', 'f1': 'passed'}
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v4.1.12/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 4.1.12
```

### check-E3-5.0.5.txt

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.7928511919999996, "total": 6.095204015, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling": 7.987627519389544}
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-set rule
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'passed', 'f1': 'passed'}
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v5.0.5/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 5.0.5
```

### check-E3-5.1.2.txt

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.8202090929999999, "total": 6.292307155, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling": 7.9711381595229405}
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-set rule
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'passed', 'f1': 'passed'}
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v5.1.2/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 5.1.2
```

### check-E2-guard-26432-4.1.12.txt

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.9300893650000002, "total": 6.490068598, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling": 7.460573425651414}
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-set rule
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'passed', 'f1': 'passed'}
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v4.1.12/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 4.1.12
```

### plur-F9-lane-results.json (statuses)

```
passed Phase 2b acceptance — Plur on a Postgres primary store reports Postgres as its primary store, not a fallback tier
passed Phase 2b acceptance — Plur on a Postgres primary store round-trips learn -> recall through Postgres
passed Phase 2b acceptance — Plur on a Postgres primary store persists across a NEW Plur instance sharing the same Postgres store
passed Phase 2b acceptance — Plur on a Postgres primary store a write is visible to a reader that never saw the writer
passed Phase 2b acceptance — Plur on a Postgres primary store fails loudly rather than skipping when the database is misconfigured
```
