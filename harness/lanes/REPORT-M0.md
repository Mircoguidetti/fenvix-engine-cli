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
b lane 2 lookups 2 writes 0 leftover 0 -> UNPROVEN: a wrote /w/d
/f (looked up as /w/d
)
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

## Cap probe harness

The order: new-brain `gstack/projects/Mircoguidetti-new-brain/specs/20261204-cap-probe-harness.md`, and its plan
`main-eng-review-cap-work-list-20261204.md`, sections "Patch P" and "Amendment A1".

- **Head: b3439cb**, which carries all of the code. The fixtures below ran on b3439cb, or on afb5765 where marked.
  afb5765 differs from b3439cb only in run_m.sh's early-WJ keys line, which none of those runs reaches.
- Every result is MEASURED. Machine: this container, 4 CPUs, 16 GB.
- The ENGINE_PIN is 84942cf (rule 10, coordinator, 2026-12-04), so "the pin" below means 84942cf.

### What changed, and the new variables

| Variable | Where | Unset |
|---|---|---|
| `SERIAL2=1` | `assign_m.py`: every lane gets the full serial order, under the job's keys, with no overlap; one slice, so no verification lane; `plan.json` has `"serial2": true`. `run_lane_m.sh`: lane 2 waits for lane 1's `jobstart-fn.txt` and copies it, so both judge with the same file. Both lanes already start from the one C1 copy (LFROM). `scan_app.sh`: two lanes, with the fresh-at-k phase as today. `run_m.sh` writes `serial2.txt` to the run's rec. | nothing changes |
| `FP_COUNTS` (set by `svcfp.py` whenever `FP_ITEMS` names an items file) | `fp2.sh` appends ` n=<count(*)>` to every relation item (user and catalog) and ` lv=<last_value>` to every sequence item. fp2's per-database hash and svcfp's plain and canon hashes are taken with those fields stripped, so the fingerprints stay as at the pin. readset.py is unchanged. It compares an item's whole text, and a count that differs implies a hash that differs. | fp2.sh's output is byte-identical to the pin's |
| `CAPDUMP="KEY[:rel,rel…] …"` | `copyfp` in `run_lane_m.sh`: at a named hold, before the copy goes, it dumps the listed relations, or every user relation of the job's databases, to `rdump-KEY/<db>.<relation>.txt`, one sorted text row per line. This applies in the serial lanes and in fresh-at-k. | copyfp as today |
| (A1a, always on in `run_m.sh` with C1, not under SCAN) | `prelude_wj.py` reads the prelude lane's trace with tracefile. A not-whole record, a killed sensor, or a truncated path or exec name in the prelude job's tree sends the job to WJ before the lanes start. The WJ lane then takes its keys from its own serial order, since there is no assignment. | the job runs as before when the prelude is clean |

`classes.py` (new):
- **`classes.py probe RUN [SCAN_JSON]`**, for a SERIAL2 run:
  - classes each item at each cut, using serial A = rec/1, serial B = rec/2 and fresh = rec/f<k>;
  - combines the classes over the cuts;
  - with the scan.json, gives S under ub_fp_only with each class removed, through `scan.largest`.
- **`classes.py runs DIR`**: the p5 layout.
- **No count fields:** it falls back to classify3's empty/non-empty proxy, and to "needs-count".

### Differences from the order

- **Where the counts are made.** The order puts them in `fp2.sh` behind FP_ITEMS. fp2.sh itself sees no FP_ITEMS:
  svcfp.py reads it and runs fp2.sh. So svcfp.py passes `FP_COUNTS=1` to fp2.sh exactly when FP_ITEMS is set.
- **A1a and the scan.** A1a skips the scan (SCAN). The scan has no WJ, and the probe runs need their lanes.
- **The toy needs its own port for a real WJ.** A toy WJ lane reaches the job's port on the host. That is why the
  first A1a runs (`*-attempt1`, `TOYPORT` 25432 against job port 5432) ran a WJ lane that could not connect. The
  A1a fixtures therefore run with `TOYPORT=JOBPGPORT=26444`, like fixtures 10 and 11.
- **How fixture 1 is shown.** No two runs, even of the same commit, give byte-identical outputs: pids, ephemeral
  ports and timings differ. So fixture 1 is shown in three ways:
  - every stage that is deterministic given its input is byte-identical to the pin, on the same input (the analysis,
    boundary and decision on the same records; fp2.sh and svcfp.py on the same database; assign_m.py on the same
    orders);
  - the proof files are unchanged since 84942cf;
  - whole runs give the same verdicts: toy 11/11 and port 7/7; rekey 1/4 the same WJ causes as 84942cf's run.
- **The A1a keys fix.** That first real-WJ run also showed the WJ lane needs `/lanes/keys.json`, which only the
  assignment writes. Fixed in b3439cb.

### Fixtures

#### Fixture 1 (SERIAL2 and CAPDUMP unset: outputs as at the pin). Offline: the proof files, assign_m.py

```
$ git diff --stat 84942cf HEAD -- harness/lanes/proto/{boundary,readset,analyze_m,analyze7,decide_m,tracefile,scan,merge}.py  (proof and analysis code since the E1-E3 pin candidate)
(empty: no change)
$ git diff --stat b5130012f HEAD -- harness/lanes/proto/{boundary,readset}.py harness/lanes/proto/svcfp.py
 harness/lanes/proto/boundary.py | 2 +-
 1 file changed, 1 insertion(+), 1 deletion(-)
$ assign_m.py (SERIAL2 unset) on 5 files, 1 lanes: this head against b5130012f
  stdout identical
  written files identical (tar md5)
$ assign_m.py (SERIAL2 unset) on 5 files, 2 lanes: this head against b5130012f
  stdout identical
  written files identical (tar md5)
$ assign_m.py (SERIAL2 unset) on 5 files, 3 lanes: this head against b5130012f
  stdout identical
  written files identical (tar md5)
```

#### Fixture 1: 84942cf against this head on the same records ($ e3prep.sh <run> W; for each tree: analyze_m.py; READSET=1 READSET_DB=<db> boundary.py; decide_m.py on the run's own boundary.json; cmp)

```
== rekey1 (harness/lanes/scan/cap/unset-rekey1/rec): 84942cf against this head, the same records (boundary.py with READSET_DB=rekey_test; decide_m.py on the run's own boundary.json)
  analyze_m.txt: cmp-identical
  boundary.txt: cmp-identical
  boundary.json: cmp-identical
  decision.txt: cmp-identical
  offline boundary.json = the live run's
== toy-fx6 (harness/lanes/scan/cap/unset-toy/v4.1.12-fx6/rec): 84942cf against this head, the same records (boundary.py with READSET_DB=toy_test; decide_m.py on the run's own boundary.json)
  analyze_m.txt: cmp-identical
  boundary.txt: cmp-identical
  boundary.json: cmp-identical
  decision.txt: cmp-identical
  offline boundary.json = the live run's
```

#### Fixture 1: whole runs on afb5765, SERIAL2 and CAPDUMP unset ($ bash toy/run_all.sh <OUT> 4.1.12; $ bash proto_m.sh <OUT> 2 for rekey 1/4)

```
PASS 1 first-file-only reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 2 last file, last statement reader unprovable: service fingerprint (canon) differs; read-set: relation public.x differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 1, 0, 0, 0, 0, 1, 2, 0, 0, 0
PASS 3 fixed row by file k-1 provable: None
PASS 4 conditional insert on earlier state unprovable: service fingerprint (canon) differs; read-set: relation public.w differs and slice 2 read or wrote it (counters moved: [1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0
PASS 5 four balanced cuts and a DNS door not counted: {"S": 8, "cuts": [1, 2, 3, 4, 5, 6, 7], "longest": 0.7536940890000001, "total": 5.890221886, "status": "fits pending doors", "counted": false, "door_kinds": ["DNS"], "ceiling":
PASS 6 engine: boundary 2 held by the read-set rule, boundary 3 fails by I1: b2: held by the read-set rule: x differ, none read by slice 2 | b3: I1: slice 3 touched public.x, which differed at an earlier boundary held by the read-
PASS 7 a table the reset empties is not differing: None
PASS 8 a wrong password is refused in the lane as in serial: serial passed, lane passed
PASS 9 all-trust service: no password accepted in the lane as in serial: serial passed, lane passed
PASS 10 the job address not decided (host network): no lane database, the job runs WJ: next wj; JOB -> WJ: no lane database: gateway (docker inspect) 'invalid', job address as the service sees it '127.0.0.1'; WJ tests {'f0': 'pass
PASS 11 a test file names pg_hba: the job runs WJ: next wj; JOB -> WJ: a test file names pg_hba: /home/runner/toy/v4.1.12/fx11/f1.test.mjs; WJ tests {'f0': 'passed', 'f1': 'passed'}
PORT FIXTURES 1-7: 7/7 pass
PORT PASSES Vitest 4.1.12
--- rekey 1/4 (unset-rekey1), against 84942cf's own run (findings/e2-buf-line)
JOB -> WJ: prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53 | teardown door: connect job-start port 6379 | teardown of lane 1 (R10-2): connect inet 127.0.0.1:6379 | teardown of lane 2 (R10-2): connect inet 127.0.0.1:36457 | bo
JOB -> WJ: prelude door: connect 8.8.4.4:53; connect 8.8.8.8:53 | teardown door: connect job-start port 6379 | teardown of lane 1 (R10-2): connect inet 127.0.0.1:6379 | teardown of lane 2 (R10-2): connect inet 127.0.0.1:42703 | bo
trace.out wait-status 0 int-to-exit-ms 35785 buffer line records 2171001 write-syscalls 2380684 (last seen) sensor-s 338 lost-lines 0
trace-v2.out wait-status 0 int-to-exit-ms 36596 buffer line records 89662 write-syscalls 299811 (last seen) sensor-s 55 lost-lines 0
```

#### Fixture 2 (SERIAL2=1): assign output, unit level

```
$ SERIAL2=1 python3 assign_m.py <lanes: 1/order = 2/order = a b c> /nonexistent 2
orders equal across lanes: True (3 files)
lane 1: the full serial order, F0..F2 (3 files) (SERIAL2=1)
lane 2: the full serial order, F0..F2 (3 files) (SERIAL2=1)
$ cat <lanes>/1/assign
/w/a.test.ts
/w/b.test.ts
/w/c.test.ts
$ cat <lanes>/2/assign
/w/a.test.ts
/w/b.test.ts
/w/c.test.ts
$ cat <lanes>/plan.json
{"order": "F0 F1 F2", "lanes": {"1": "F0 F1 F2", "2": "F0 F1 F2"}, "serial": null, "serial2": true, "db_ports": [5432], "config": {"custom_reporter": false, "teardown": true}}
$ cat <lanes>/slices.json
[
 {
  "slice": 1,
  "keys": [
   "F0",
   "F1",
   "F2"
  ],
  "first": "F0",
  "first_path": "/w/a.test.ts",
  "overlap": null,
  "prev_last": null
 }
]
$ (SERIAL2 unset) python3 assign_m.py <same> /nonexistent 2
orders equal across lanes: True (3 files)
assignment: contiguous slices, linear partition on equal weights (no results cache at job start)
lane 1: slice 1, files F0..F0 (1 files, 1.0 s by the cache)
lane 2: slice 2, files F1..F2 (2 files, 2.0 s by the cache), overlap OF0 first
$ cat <lanes>/1/assign
/w/a.test.ts
$ cat <lanes>/2/assign
/w/a.test.ts
/w/b.test.ts
/w/c.test.ts
```

#### Fixture 2 (SERIAL2=1), a real run on afb5765 ($ APP=toy TOYV=4.1.12 TOYFIX=fx1 SERIAL2=1 CAPDUMP="F2 F3:x,t" bash scan_app.sh 1/1 <OUT>)

```
orders equal across lanes: True (4 files)
lane 1: the full serial order, F0..F3 (4 files) (SERIAL2=1)
lane 2: the full serial order, F0..F3 (4 files) (SERIAL2=1)
jobstart-fn.txt: lane 1 = lane 2 (cmp)
serial2.txt: 1; C1 prelude once: cap/serial2-fx1/scan/rec/p
$ grep -E "^item toy_test (x|t|t_id_seq) " rec/{1,2,f2}/rfp-F2.items
cap/serial2-fx1/scan/rec/1/rfp-F2.items:item toy_test t d41d8cd98f00b204e9800998ecf8427e n=0
cap/serial2-fx1/scan/rec/1/rfp-F2.items:item toy_test t_id_seq 1false lv=1
cap/serial2-fx1/scan/rec/1/rfp-F2.items:item toy_test x 35ad819f8cff4934fe3b3080a645dc58 n=1
cap/serial2-fx1/scan/rec/2/rfp-F2.items:item toy_test t d41d8cd98f00b204e9800998ecf8427e n=0
cap/serial2-fx1/scan/rec/2/rfp-F2.items:item toy_test t_id_seq 1false lv=1
cap/serial2-fx1/scan/rec/2/rfp-F2.items:item toy_test x 35ad819f8cff4934fe3b3080a645dc58 n=1
cap/serial2-fx1/scan/rec/f2/rfp-F2.items:item toy_test t d41d8cd98f00b204e9800998ecf8427e n=0
cap/serial2-fx1/scan/rec/f2/rfp-F2.items:item toy_test t_id_seq 1false lv=1
cap/serial2-fx1/scan/rec/f2/rfp-F2.items:item toy_test x d41d8cd98f00b204e9800998ecf8427e n=0
$ ls rec/1/rdump-F2 rec/1/rdump-F3 rec/f2/rdump-F2 (CAPDUMP)
cap/serial2-fx1/scan/rec/1/rdump-F2:
toy_test.t.txt
toy_test.u.txt
toy_test.w.txt
toy_test.x.txt

cap/serial2-fx1/scan/rec/1/rdump-F3:
toy_test.t.txt
toy_test.x.txt

cap/serial2-fx1/scan/rec/f2/rdump-F2:
toy_test.t.txt
toy_test.u.txt
toy_test.w.txt
toy_test.x.txt
$ cat rec/1/rdump-F2/toy_test.x.txt; wc -l < rec/f2/rdump-F2/toy_test.x.txt
(1,"from f0")
0
prep 161 pgcopy 2182 store 30 index 3342 prelude 50819 lanes 68357 verify 37 fresh 12161 analysis 8394 total 146144 
```

#### classes.py on that run

```
$ python3 harness/lanes/proto/classes.py probe <serial2-fx1>/scan <serial2-fx1>/scan.json
toy_test x leftover cuts: F2:leftover F3:leftover
ub_fp_only with noise removed: provable cuts 2, S 1, longest 0.8 s
ub_fp_only with leftover or mixed removed: provable cuts 3, S 4, longest 0.3 s
```

#### Fixture 3 (FP_ITEMS: a table with 3 rows, a sequence after 2 nextval)

```
$ (fixture 3) a fresh postgres:16-alpine on 127.0.0.1:27432: create table t3 (3 rows); create sequence s2; nextval x2
$ FP_ITEMS=<items> python3 svcfp.py 27432 <jobstart-fn>   (the fingerprint, with the items file)
plain postgres e66eab7ee7b6
canon postgres 1669b64f1fec
plain template1 94ee712307f9
canon template1 140b075262b3
$ grep -E "^item postgres (t3|s2|t3_id_seq) " <items>
item postgres s2 2true lv=2
item postgres t3 3c5cf9e045dfc578652b0c7c6e34689f n=3
item postgres t3_id_seq 3true lv=3
$ grep -E "^item postgres pg_(class|attribute) " <items>   (catalog items carry count too)
item postgres pg_attribute aab0a7e132e84bb1a95a38e69005dc2c n=3146
item postgres pg_class 3249977536e3e434b390962d8f8369ac n=419
$ python3 svcfp.py 27432 <jobstart-fn>   (no items file: FP_COUNTS unset)
plain postgres e66eab7ee7b6
canon postgres 1669b64f1fec
plain template1 94ee712307f9
canon template1 140b075262b3
$ cmp <fingerprint with items file> <fingerprint without>
identical: the hashes do not take the count fields
$ fp2.sh (FP_DETAIL=1, FP_COUNTS unset) against the pin fp2.sh, seqio access counters left out (each read moves them)
cmp-identical to b5130012f's fp2.sh
$ fp2.sh with FP_COUNTS=1: the lines other than item and seqio against the pin
per-database and server hash lines identical with FP_COUNTS=1
```

#### Fixture 4, A1a must-fail on b3439cb ($ APP=toy TOYV=4.1.12 TOYFIX=fx14 TOYPORT=26444 JOBPGPORT=26444 C1=1 ARM=perfile bash proto_m.sh <OUT> 2)

```
prep 571
pgcopy 2018
store 26
index 3485
prelude 50159
wj 46381
total 102765
JOB -> WJ (A1a, decided at the prelude): A1a, at the prelude: prelude fail-closed: openat truncated path (pid 4253)
A1a, at the prelude: prelude fail-closed: openat truncated path (pid 4253)
next: wj
merged: 2 files, 2 tests, from {'wj': 2}
```

#### Fixture 4, A1a must-pass on b3439cb (the same with TOYFIX=fx15)

```
prep 188
pgcopy 1952
store 28
index 3766
prelude 50382
lanes 59501
verify 49594
analysis 5517
total 171359
JOB -> lanes, every file PROVEN
early-wj.txt: 0 bytes; next: none
merged: 2 files, 2 tests, from {'lane': 2}
```

#### A1a offline, on kept prelude traces ($ python3 prelude_wj.py <dir>)

```
# prelude_wj.py on kept prelude traces ("Z end" appended: they predate E2). pinplur: plur check j at b513001 (pieces.txt 1: the pin had no pieces), its lanes gave "prelude fail-closed: statx truncated path"
$ python3 harness/lanes/proto/prelude_wj.py <pinplur>
A1a, at the prelude: prelude fail-closed: statx truncated path (pid 32273) (x241)
A1a, at the prelude: prelude fail-closed: openat truncated path (pid 32273) (x24)
exit 1
$ python3 harness/lanes/proto/prelude_wj.py <e1plur>
exit 0
$ python3 harness/lanes/proto/prelude_wj.py <e1capir>
exit 0
```

#### Fixture 5 (classes.py on the p5 data; classify3.out is the reference)

```
$ python3 -I harness/lanes/proto/classes.py runs <new-brain>/fixtures/cap-work-list-probe/p5
rekey pg_database noise SS LS:-
rekey_test _prisma_migrations needs-count SS LS:r1,r2,r3,r-noov
rekey_test pg_attrdef noise SS LS:-
rekey_test pg_attribute needs-count SS LS:r1,r2,r3,r-noov
rekey_test pg_class needs-count SS LS:r1,r2,r3,r-noov
rekey_test pg_constraint noise SS LS:-
rekey_test pg_depend noise SS LS:-
rekey_test pg_enum noise SS LS:-
rekey_test pg_index noise SS LS:-
rekey_test pg_proc noise SS LS:-
rekey_test pg_sequence noise SS LS:-
rekey_test pg_trigger noise SS LS:-
rekey_test pg_type noise SS LS:-
rekey_test security_events mixed SS LS:r1,r2,r3,r-noov
rekey_test signing_keys mixed SS LS:r1,r2,r3,r-noov
rekey_test tenant_mcp_refresh_tokens mixed SS LS:r1,r2,r3,r-noov
rekey_test tenant_oauth_auth_codes mixed SS LS:r1,r2,r3,r-noov
rekey_test tenant_oauth_clients mixed SS LS:r1,r2,r3,r-noov
$ diff <new-brain>/fixtures/cap-work-list-probe/classify3.out (output above)
byte-identical to classify3.out
```

## Postgres attribution probe

The order came by message from the coordinator. scan-c's capir probe on 84942cf (REPORT-SCAN-capir.md, "Probe on
84942cf", claude/scan-c 9740122) puts all 22 lane-2 files UNPROVEN, partly on lookups of Postgres data files. Those
files were "written" by F14, F17 and F19 through a Postgres process, pid 15152, whose relative paths resolve under the
test's directory. No code was changed for this probe.

Two read-only tools are new: `proto/pgattr.py` and `proto/pgwhy.py`. Both follow analyze_m.py's own job rule
(analyze_m.py:234-245).
- **pgattr.py RUN_REC:**
  - pid numbers forked by a process outside the job set while they were still in it (reuse: the sensor records no
    exit, so a reused number would stay "the job");
  - job pids that exec postgres;
  - pid wraps.
- **pgwhy.py RUN_REC PID…:**
  - how each pid entered the job set (the setpriv exec, or the fork chain);
  - its execs, chdir/chroot/fchdir and fork records;
  - the file window at each.

**Result: not reproduced here, so questions 1-3 are open on scan-c's trace, which only scan-c can read.**

1. **Which process.** In my capir 2-lane run on 84942cf (`APP=capir proto_m.sh <OUT> 2`, from a worktree of
   84942cf), both lane servers reach Postgres by the same chain scan-c describes:
   - the lane script forks a child;
   - the child execs `/usr/sbin/chroot`, `chroot /lanes/<n>/pg/img`, `/usr/bin/env`, `/usr/local/bin/gosu`,
     `/usr/local/bin/postgres`;
   - the server then does `chdir /var/lib/postgresql/18/docker`.

   copyfp's copy server takes the same chain (run_lane_m.sh:51). So "exec'd through chroot and env by the lane
   script" fits both. The port tells them apart: the lane server binds 15432, the copy server 15433.
2. **Why in a file's window.** In my run, no Postgres process is in the job set (pgwhy: "in the job set: False" for
   every postgres pid). Two causes are excluded here by measurement:
   - **pid reuse:** 0 forks of a number already in the job set. 5176 forks in the lanes' trace, child pids 15169 to
     22607, no wrap; pid_max 32768;
   - **the setpriv rule:** the image's `gosu` is a Go binary, not a setpriv wrapper, and no postgres exec follows
     a setpriv exec.

   On scan-c's trace, `pgwhy.py <OUT>/rec 15152 15125 13773` names the record that put 15152 in the job set.
3. **Why the test's cwd.** analyze_m.py's cwd follows the process:
   - a fork copies the parent's cwd (analyze_m.py:323);
   - chdir sets it (analyze_m.py:395); chroot sets "/" (analyze_m.py:396).

   A Postgres process resolved under the test's directory therefore has its cwd from a job ancestor, and its own
   chroot and chdir records were not applied. Both fit a pid that the analysis took for a job process: the chdir
   to the data directory happens in the postmaster, which then is, or is not, the job pid in question. pgwhy's
   output lists exactly those records for 15152 and its parent.
4. **rekey 1/4 and unitae.**
   - rekey 1/4 (2 lanes, afb5765, SERIAL2 unset): 0 reuse, no postgres pid in the job set, 0 lines naming Postgres
     data files. The same holds for 84942cf's rekey run (e2-buf-line) and the toy calibration.
   - unitae was not run here.
   - scan-b's unitae measurement on 5fc18d821 (coordinator, 23:07) gives 242/273 PROVEN, and lists no Postgres-file
     reads among its causes.

**To settle 1-3 on the trace that shows it**, scan-c runs, from claude/m0-lanes:

    python3 harness/lanes/proto/pgattr.py /srv/tri/capir-p84/rec
    python3 harness/lanes/proto/pgwhy.py /srv/tri/capir-p84/rec 15152 15125 13773

The first says whether a pid reuse or a postgres exec put Postgres in the job set. The second gives the chain and
the window.

My own run differs from scan-c's in the app folder:
- Node 22.23.5 against 22.22.0;
- `pnpm backend:ci` in job.sh;
- the same engine and the same command.

Until the chain is known, no exemption is proposed. The lane server's writes are the database state that the canon
fingerprint covers, so the fix goes to /plan-eng-review on these facts.

Outputs: `scan/pgattr/probe.txt` (below) and `scan/pgattr/capir-2lanes/`.

```
$ (capir, 2 lanes, 84942cf) postgres pids (E records): 15237 15240 17944 18396 
$ python3 harness/lanes/proto/pgattr.py scan/pgattr/capir-2lanes/rec
pid_max 32768; job-set pids 826; trace not whole: []
pid number wraps per lane (a fork child number far below the one before): {}
forks by a process outside the job set whose child number was already in the job set (pid reuse): 0
job-set pids that exec postgres: {}
$ python3 harness/lanes/proto/pgwhy.py scan/pgattr/capir-2lanes/rec <those pids>
== pid 15237: in the job set: False
   t=23727510616663 lane 1 window between files: forked by 14581 (not job)
   t=23727512600369 lane 1 window between files: exec /usr/sbin/chroot
   t=23727513293475 lane 1 window between files: chroot /lanes/1/pg/img ret 0
   t=23727513299718 lane 1 window between files: chdir / ret 0
   t=23727516614668 lane 1 window between files: exec /usr/bin/env
   t=23727524725075 lane 1 window between files: exec /usr/local/bin/gosu
   t=23727533976679 lane 1 window between files: exec /usr/local/bin/postgres
   t=23727574587654 lane 1 window between files: chdir /var/lib/postgresql/18/docker ret 0
== pid 15240: in the job set: False
   t=23727510865842 lane 2 window between files: forked by 14582 (not job)
   t=23727513549398 lane 2 window between files: exec /usr/sbin/chroot
   t=23727514245000 lane 2 window between files: chroot /lanes/2/pg/img ret 0
   t=23727514250642 lane 2 window between files: chdir / ret 0
   t=23727516287473 lane 2 window between files: exec /usr/bin/env
   t=23727524718428 lane 2 window between files: exec /usr/local/bin/gosu
   t=23727532883902 lane 2 window between files: exec /usr/local/bin/postgres
   t=23727574601893 lane 2 window between files: chdir /var/lib/postgresql/18/docker ret 0
== pid 17944: in the job set: False
   t=23762956240869 lane 1 window F0: forked by 14581 (not job)
   t=23762958620073 lane 1 window F0: exec /usr/sbin/chroot
   t=23762959450015 lane 1 window F0: chroot /lanes/1/pg/img ret 0
   t=23762959457147 lane 1 window F0: chdir / ret 0
   t=23762959591722 lane 1 window F0: exec /usr/bin/env
   t=23762959800950 lane 1 window F0: exec /usr/local/bin/gosu
   t=23762961504533 lane 1 window F0: exec /usr/local/bin/postgres
   t=23762970442190 lane 1 window F0: chdir /var/lib/postgresql/rsnap-F0 ret 0
== pid 18396: in the job set: False
   t=23771159697197 lane 2 window F20: forked by 14582 (not job)
   t=23771162399564 lane 2 window F20: exec /usr/sbin/chroot
   t=23771163101881 lane 2 window F20: chroot /lanes/2/pg/img ret 0
   t=23771163126742 lane 2 window F20: chdir / ret 0
   t=23771163243879 lane 2 window F20: exec /usr/bin/env
   t=23771163458025 lane 2 window F20: exec /usr/local/bin/gosu
   t=23771164952552 lane 2 window F20: exec /usr/local/bin/postgres
   t=23771173286586 lane 2 window F20: chdir /var/lib/postgresql/rsnap-F20 ret 0
$ grep -cE 'base/[0-9]+|pg_wal|pg_internal|PostgreSQL\.' analyze_m.txt
0
$ forks, child pid range, wraps per trace (awk over F records)
trace.out.gz forks 5176 child pid min 15169 max 22607 wraps 0
trace-v2.out.gz forks 776 child pid min 23622 max 24448 wraps 0
$ phases
prep 13017 pgcopy 8919 store 29 index 3794 lanes 749136 verify 62643 analysis 49121 wj 764224 total 1654594 
JOB -> WJ: teardown of lane 1 (R10-2): F21 (lane 2) wrote /tmp/capir-legacy-short-lab-3NTb4J, looked up as any | teardown of lane 2 (R10-2): F0 (lane 1) wrote /tmp/capir-memory-content-lab-0I2iW6, looked up as any | boundary of sl
$ python3 harness/lanes/proto/pgattr.py scan/cap/unset-rekey1/rec  (rekey 1/4, 2 lanes, afb5765)
pid_max 32768; job-set pids 314; trace not whole: []
pid number wraps per lane (a fork child number far below the one before): {}
forks by a process outside the job set whose child number was already in the job set (pid reuse): 0
job-set pids that exec postgres: {}
scan/cap/unset-rekey1: lines naming Postgres data files in analyze_m.txt: 0
scan/findings/e2-buf-line: lines naming Postgres data files in analyze_m.txt: 0
scan/findings/e1-toy-fx12: lines naming Postgres data files in analyze_m.txt: 0
```

## Cross-lane rule (analyze_m.py:575)

The order came by message from the coordinator. scan-b's yourtal probe on 5fc18d821 (REPORT-SCAN-yourtal.md) puts all
135 lane-2 files UNPROVEN by the rule "an earlier file in another lane wrote a path this file looked up". Lane 2
"looked them up as any". This section is a code read, plus one toy fixture (fx16). No engine code is changed.
Line numbers are those of this head, which equal 84942cf's in these parts. analyze_m.py:575 at 5fc18d821 is this
head's analyze_m.py:569-576.

### 1. What "looked up as any" matches

**The path does not need to be the same string. A lookup of kind `any` matches every write.**
- **The rule.** analyze_m.py:569-576: for each earlier file x in another lane, and for each write w of x:
  `conflict(w, k)`.
- **The match.** In `conflict` (analyze_m.py:477-489), `if lk == 'any': hits.append(('any', P))`. Every lookup of
  kind `any` in file k matches every write P of every earlier file in the other lane.
- **What gets printed.** The UNPROVEN line names the writer's first write in sorted order: `x wrote P (looked up as
  any)`. That is not a path the reader looked up. So the yourtal paths are lane 1's writes, and say nothing about
  what lane 2 read.

**Where `any` comes from.** It is `resolve()` (analyze_m.py:301-311):
- an absolute path ending in `..`;
- or a relative path whose cwd the analysis does not know (dfd not AT_FDCWD, or the cwd unknown after fchdir), when
  what is left is '', `.` or `..`.

**The common case (MEASURED on fx16 below): `statx(fd, "", AT_EMPTY_PATH)`.** That is fstat on an open descriptor,
which Node does for nearly every file. The path is empty:
- analyze_m.py:404 does not fail it closed (it is in EMPTY_OK, with flag 0x1000);
- but `resolve('')` still returns `any`, which goes into `look[f]` (analyze_m.py:420-422).

So every file that fstats anything conflicts with every write of every earlier file in the other lane. The rarer
case is a lookup of `.` after fchdir (fx16's F2: `newstat '.'`, cwd unknown).

### 2. Who writes `/lanes/<n>/{ps,stats,bytes,snap,ss}-F<n>.*` in a file's window

**The writers.** Those are exactly the lane's hold outputs, written by `run_lane_m.sh` and the tools it runs at
each hold, on the store and outside the lane's chroot:
- `ps-<id>.txt`, the process list;
- `stats-<id>.json` (readset.py);
- `bytes-<id>.json` (proxy mark);
- `snap-<id>.json` (snap.py);
- `ss-<id>.txt`.

**How a path enters `wr[f]`.** There are three ways:
- **(a)** a write syscall by a pid in the job set, in f's window, or in the gap after f (analyze_m.py:432-437);
- **(b)** the store diff between f's end hold and the one before (analyze_m.py:438-457). snap.py walks only the
  lane's overlay uppers. `/lanes` is not overlaid (mklane.sh skips it), so a write by the lane script to the real
  `/lanes/1/...` is not in any upper;
- **(c)** hard-link expansion through hl.txt (analyze_m.py:459-466). hl.txt is the job-start index, taken before
  the lanes exist.

**The conclusion.** The hold files can be charged to a file only through (a), which means a process of the lane
script's (the script itself, a subshell, or a tool it runs) was in the job set. That is the same question as scan-c's
capir Postgres process: copyfp's server and the lane's server are both forked by the lane script.

**Not shown here.** In fx16 the lane script's writes are not charged: F0 has 1 write, its own `/tmp` path. In my
capir and rekey runs, no lane-script child is in the job set (pgattr and pgwhy, the previous section).
`pgwhy.py <rec> <pid of the writer of /lanes/1/stats-F0.json>` on scan-b's yourtal trace names the record that put
it in the job set.

### 3. Namespaces, and what is shared

**The rule uses the path string only.** No namespace and no lane enter `conflict`. That is the rule's intent: it
asks what file k would have seen in the serial order, where every file shares one filesystem. So a real path
written in lane 1 and read in lane 2 must keep counting, as the coordinator says.

**What the lanes share on disk** (mklane.sh, run_lane_m.sh:29-31): nothing that holds a test's data.
- **Private:**
  - every data mount of the host is a per-lane overlay with its own upper: `/`, the checkout under it, `/tmp`;
  - so is `/dev/shm`, as its own overlay (mklane.sh:17-19);
  - so is the lane database (pg/iu, pg/du).
- **Not overlaid:**
  - `/proc`, `/sys`, `/dev`;
  - LIVE (`/var/lib/docker`, `/run/docker`);
  - `/lanes`: the engine's store; each lane writes only its own `/lanes/<n>`.

**What follows for the paths in question:**
- `/lanes/<n>/...` paths are engine-only and never exist in the serial run, so they can never be a serial dependency.
- Postgres data files under the test's cwd (`<checkout>/base/...`) are the lane server's own files, resolved
  against the wrong cwd (previous section).
- `/dev/shm/PostgreSQL.*` is the lane server's shared memory, in the lane's private `/dev/shm`. The serial job's
  Postgres is the service container's, outside the job.
- `/tmp/yt-oidc-*` are real test writes and must count.

### 4. Toy fixture (fx16), MEASURED

`toy/mk.py` fx16 has 4 files on 2 lanes:
- f0 writes `/tmp/fx16-written-by-f0`;
- f2 runs `python3 -c "…os.fchdir(fd); os.stat('.')"`;
- f1 and f3 only query the database.

Expected from the rule's intent: only a lane-2 file that reads f0's path, and none does.

MEASURED: every lane-2 file (OF1, F2 and F3) is UNPROVEN "F0 wrote /tmp/fx16-written-by-f0 (looked up as any)".
Printing each `any` lookup with a copy of analyze_m.py (`scan/crosslane/analyze_m-anydbg.diff`) shows the cause:
- 61-68 per file are `statx '' dfd 19/17/18` (fstat, AT_EMPTY_PATH), in every file, both lanes, and the prelude;
- F2 also has its one `newstat '.'` after fchdir.

The fixture reproduces the class without Postgres and without the lane script. Any lane-1 write at all sends every
lane-2 file to UNPROVEN.

**For /plan-eng-review, as facts:**
- An `any` lookup from an fd-relative empty path (fstat) is a lookup of the object the fd already names, which was
  looked up when it was opened. Dropping it is safe only if that open, and the fd's path, is known.
- An fd inherited from before the window (the prelude) names an object whose state could have been written by lane
  1. Mapping fd to path, or failing closed on fds of unknown origin, keeps a real shared path counting.
- No change is made here.

Outputs: `scan/crosslane/fx16/`, `scan/crosslane/fx16-probe.txt` (below).

```
$ (toy fx16, 2 lanes, 84942cf+) APP=toy TOYV=4.1.12 TOYFIX=fx16 NOWJ=1 C1=1 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 2
orders equal across lanes: True (4 files)
assignment: contiguous slices, linear partition on equal weights (no results cache at job start)
lane 1: slice 1, files F0..F1 (2 files, 2.0 s by the cache)
lane 2: slice 2, files F2..F3 (2 files, 2.0 s by the cache), overlap OF1 first
JOB -> lanes (no WJ trigger)
F0 lane 1 lookups 433 writes 1 leftover 0 -> PROVEN
F1 lane 1 lookups 400 writes 0 leftover 0 -> PROVEN
OF1 lane 2 lookups 432 writes 0 leftover 0 -> UNPROVEN: F0 wrote /tmp/fx16-written-by-f0 (looked up as any)
F2 lane 2 lookups 488 writes 0 leftover 0 -> UNPROVEN: F0 wrote /tmp/fx16-written-by-f0 (looked up as any) | fail-closed: openat path holds a newline or unit separator
F3 lane 2 lookups 400 writes 0 leftover 0 -> UNPROVEN: F0 wrote /tmp/fx16-written-by-f0 (looked up as any)

$ a copy of analyze_m.py that prints every lookup of kind any (look[f] |= r with ("any","") in r), on the same records; counted by (window, syscall, path, path2, dfd)
    246 ANYDBG pre statx '' None 17 <pid> cwd 
     68 ANYDBG OF1 statx '' None 19 <pid> cwd 
     68 ANYDBG F0 statx '' None 19 <pid> cwd 
     61 ANYDBG F3 statx '' None 19 <pid> cwd 
     57 ANYDBG F2 statx '' None 19 <pid> cwd 
     57 ANYDBG F1 statx '' None 19 <pid> cwd 
     18 ANYDBG pre statx '' None 18 <pid> cwd 
      4 ANYDBG F2 statx '' None 18 <pid> cwd 
      4 ANYDBG F1 statx '' None 18 <pid> cwd 
      2 ANYDBG pre statx '' None 21 <pid> cwd 
      2 ANYDBG pre statx '' None 20 <pid> cwd 
      2 ANYDBG pre statx '' None 19 <pid> cwd 
      1 ANYDBG F2 newstat '.' None -100 <pid> cwd 

$ the statx records behind them (flags 0x1000 = AT_EMPTY_PATH), lane 2 trace sample
P 211728904525 4026532327 3910 3910 statx 17 4096 0 3f534e8
P 211735928217 4026532369 3913 3913 statx 17 4096 0 3f534e8
P 211774254410 4026532327 3910 3910 statx 17 4096 0 3f534e8
```

### Follow-up: membership at each fork (a), placing `any` lookups (b), what they free (c)

The coordinator's points come after scan-b's measurement on yourtal (claude/scan-b cc05efcca), which found the two
causes:
- **pid reuse into the job set:** 107 forks by non-job parents of numbers already in the job set; lane 1 had 2 pid
  wraps;
- **`any` lookups.**

Nothing below is on the branch's proof code. The variants are scratch copies of analyze_m.py
(`scan/crosslane/scratch-a.diff`, `scratch-b.diff`), run by `scan/crosslane/est.sh`.

#### (a) Membership set at every fork

**The scratch change.** At every fork record:
- the child takes its parent's membership: added if the parent is in the job set, removed if not (also out of
  after_setpriv);
- every record is kept or dropped by the membership its pid has at that record's time (the same loop as today);
- `JOBPIDS` becomes every pid that was ever the job's, for the later uses (lane-persistent, port holders).

**What could be lost** (code read: gen_sensor2.py, analyze_m.py:234-245):
- **clone, vfork, threads.** `sched_process_fork` fires for every fork, vfork, clone and clone3, threads included.
  For a thread, `args.child_pid` is the thread id. Records carry the thread group id (`pid`), so a thread's number
  in the set changes nothing. No job process is lost.
- **A fork with no record while the trace is whole.** The fork probe records a fork whose parent's mount namespace
  is one of the lanes'. Two cases leave no record:
  - a process that enters a lane's namespace from outside (setns/nsenter). In the engine that is only sensor_start's
    `nsenter -t … -m true`, before the job starts, and this report's fx18 watcher. Its number keeps whatever
    membership it had, as today;
  - a job process that unshares its mount namespace. Its records then fall outside the lanes' namespaces, and
    `unshare`/`setns` are door syscalls, so the file fails closed as today.

  A `Lost` line makes the trace not whole: WJ.
- **A process that becomes the job through exec only.** The setpriv rule: the child is forked (and removed from the
  set), execs setpriv, and is added at its next exec. The order is the same as today: the fork record comes before
  its exec. The A1a fixtures and the toy calibration are unchanged.

**MEASURED:** on runs without reuse, (a) gives analyze_m.txt **cmp-identical** to the branch on toy fx6, toy fx12,
rekey 1/4 and A1a fx15 (`scan/crosslane/a-identity.txt`).

**Toy fixture fx18** (`toy/fx18.sh`: a watcher forces pid numbers with `/proc/sys/kernel/ns_last_pid`), MEASURED
(`scan/crosslane/fx18*`):
- X = 25584 is a job pid: f0's shell, forked in F0's window by job pid 25583.
- In F1's window, a helper inside lane 1's mount namespace (not the job's) forks X, which writes
  `/tmp/fx18-nonjob-written` and `/tmp/fx18-hit`.
- Then f1's own shell (job pid 25664) forks X again, which writes `/tmp/fx18-real`.
- pgwhy shows all three forks of 25584. The lane script also forked `date` onto the reused job number 25585: the
  real-world case.

| File (lane 2) | Branch | (a) | (b) | (a)+(b) |
|---|---|---|---|---|
| F2: stats `/tmp/fx18-nonjob-written` (**must pass**: that write is not the job's) | UNPROVEN: the non-job writes, the `any` lookups, a door from a reused pid | UNPROVEN, `any` only | UNPROVEN, the non-job write | **PROVEN** |
| F3: stats `/tmp/fx18-real` (**must fail**: a job grandchild's write after the reuse) | UNPROVEN | UNPROVEN | UNPROVEN | **UNPROVEN** "F1 wrote /tmp/fx18-real" |

F1's writes go from 5 on the branch to 3 under (a). `/tmp/fx18-hit` and `/tmp/fx18-nonjob-written` are gone. Under
(a), F1 is still charged with:
- `/tmp/fx18-real`, the grandchild's real write;
- `/tmp/fx18-f1-waiting`, f1's own write;
- `/tmp/fx18-go`, made by the watcher in lane 1's upper. It is charged through the store diff, not by pid.

#### (b) `any` lookups

**Can fd tracking place them?** Partly, and only with sensor work. The sensor records the fd an open returns (the
P record's `ret`). It records no `close`, `dup`/`dup2`/`dup3`, `fcntl(F_DUPFD)`, `socket`/`pipe`/`accept`/`eventfd`,
or the fds an exec closes (CLOEXEC). So "the last open that returned fd N" can be stale: N may since have been closed
and reused by a socket.

`proto/fdshare.py` classes every empty-path dirfd lookup by where the same pid's last open returning that fd was
(MEASURED, `scan/crosslane/fdshare.txt`):

| Run | Empty-path dirfd lookups | Last open of that fd in the same window | In an earlier window | No recorded open |
|---|---|---|---|---|
| capir, 2 lanes, 84942cf | 37959 (statx 37949, utimensat 10) | 37949 (100.0%) | 0 | 10 (the utimensat) |
| toy fx16/fx18/fx19 | 599 each | 589 (98.3%) | 0 | 10 |

So nearly every fstat follows an open of the same fd, in the same window, by the same pid. Placing it on that open's
path adds no new lookup: the open is already one. This is an upper bound, since close and dup are not recorded.

What would be left as `any`:
- the `utimensat(fd, "")` writes (futimens);
- `.` and `..` with no known cwd (after fchdir);
- absolute paths ending in `..`.

A sound rule needs the sensor to record `close`, `dup*` and `fcntl(F_DUPFD)` (plus the fd-creating calls, or failing
closed on an fd of unknown origin).

**The scratch (b)** drops an empty-path dirfd lookup, as if fd tracking had placed it on its own open. It is an
upper bound, labelled ESTIMATED.

**What the lanes really share:** fx17 prints `/proc/self/mountinfo` from one file in each lane
(`scan/crosslane/fx17/rec/<n>/console.txt`, MEASURED):
- **Per lane:**
  - every data mount is a separate overlay with the lane's own upper (`upperdir=/lanes/<n>/u/<i>`): `/`, so the
    checkout, `/tmp`, `/var/tmp` and node_modules;
  - `/dev/shm` (`upperdir=/lanes/<n>/u/shm`);
  - `/run/fenvix` (the lane's control dir);
  - `/proc`, in the lane's pid namespace.
- **Shared:** `/sys`, the cgroup trees and devtmpfs `/dev`. None of them is writable by the job user: fx17's
  `WRITABLE` lines say `no` for `/dev`, `/dev/mqueue`, `/run`, `/sys/fs/cgroup`, `/var/lib/docker` and `/run/docker`.
- **Writable by the job:** `/tmp`, `/var/tmp`, `/dev/shm` and the checkout, all private per lane.
- **The store `/lanes`** is not visible inside the lane's root.

So no path the job can write is physically shared between lanes. The rule must still count a lane-1 write that a
lane-2 file looks up by its path string, because in the serial run they share it.

**Toy fixture fx19** (MEASURED, `scan/crosslane/fx19*`):
- f0 (lane 1) writes `/tmp/fx19-shared`, and f1 (lane 1) writes `/tmp/fx19-own`.
- f2 (lane 2) looks up `fx19-shared` relative to a dirfd of `/tmp`.
- f3 (lane 2) fstats a dirfd of `/usr` and looks up `bin` relative to it.

| File (lane 2) | Branch | (b) |
|---|---|---|
| F2 (**must fail**: a dirfd lookup of a lane-1 path) | UNPROVEN "F0 wrote /tmp/fx19-shared (looked up as ..fx19-shared)" | **UNPROVEN**, the same |
| F3 (**must pass**: no lookup of a lane-1 path) | UNPROVEN "F0 wrote /tmp/fx19-shared (looked up as any)" | no cross-lane reason left |

F3's one remaining reason is CPython's own `<python>\n._pth` open, a path holding a newline. It fails closed in the
job by the Amendment 4 rule. That is the fixture's helper (python3 for `dir_fd`), not the cross-lane rule.

Writes to the store `/lanes/<n>` cannot be made by the job: it is not visible in the lane root. They reach `wr[f]`
only by pid reuse, which is (a).

#### (c) What they would free (ESTIMATED: scratch code on saved traces)

`scan/crosslane/estimates.txt` gives the lane-2 files UNPROVEN under each variant:

| Run | Lane-2 files | Branch | (a) | (b) | (a)+(b) |
|---|---|---|---|---|---|
| capir, 2 lanes, 84942cf (this container; 0 pid wraps) | 22 | 22 | 22 | 3 | 3 |
| rekey 1/4, 2 lanes | 57 | 20 | 20 | 20 | 20 |
| toy fx16 | 3 | 3 | 3 | 1 (F2, the real fchdir `any`) | 1 |
| toy fx18 | 3 | 3 | 3 | 3 | 2 |

- **capir.** On this container, (b) alone frees 19 of capir's 22; the 3 left have doors. scan-c's capir trace
  (22 lane-2 files) and scan-b's yourtal trace (135) had pid wraps, which my runs do not. Their numbers need the
  same scratch code on their traces:

      git show <this head>:harness/lanes/scan/crosslane/scratch-a.diff | patch -o /tmp/a/analyze_m.py harness/lanes/proto/analyze_m.py
      (likewise scratch-b.diff, or both), then: python3 <variant>/analyze_m.py <run>/lanes-from-rec
      or est.sh <run> (it expects the variants under /srv/scratch/{a,b,ab}/proto and e3prep.sh)

  On those traces: (a) alone frees the files whose only reasons are writes of reused pids. (b) alone frees those
  whose only reason is an `any` from fstat. Files with both need (a)+(b).
- **rekey 1/4:** its 20 lane-2 UNPROVEN files have no cross-lane reason, so neither change moves it.

No change is made to the branch's proof code. The facts above go to /plan-eng-review.

## Cross-lane fix

The order is new-brain `gstack/projects/Mircoguidetti-new-brain/main-eng-review-cross-lane-rule-20261205.md`, with
"Patch after reviewer round 1" and `review-cross-lane-rule-round-1.md` (main c0824bc). Machine: this container,
4 CPUs, 16 GB. Every result is MEASURED.

### Stage 1: membership at every fork (finding 1, P-B1)

**The change** (`analyze_m.py`, the job-set loop):
- At every fork record, the child takes its parent's membership.
  - A child of a job process is added to the job set.
  - Any other child is removed from it, and from `after_setpriv`.
- Each record is kept or dropped by the membership its pid has at that record's time (`jev`, as before).
- `JOBPIDS` stays every number that was ever in the job (`ever`, P-B1).

This is scratch-a, with only its comments changed.

**Not changed by the order:** the same job rule in `analyze7.py` (run.sh's older path), `boundary.py:50` (the
verification lane's doors) and `prelude_wj.py` (A1a). The order names analyze_m.py only. They are listed here for the
code review.

**Fixtures** (`scan/crosslane/stage1.txt`, below):
- **F1 (I4: no reason from a non-job write).** On the fx18 run (`toy/fx18.sh`, forced pid reuse), lane 2's F2 has 0
  reasons from `/tmp/fx18-nonjob-written` or `/tmp/fx18-hit`.
  - F2 is still UNPROVEN, on F1's own writes.
  - Before stage 2 those match through F2's fstat `any` lookups.
  - F1's PROVEN comes at stage 2 (I4).
- **F2 (must fail).** F3 stays UNPROVEN "F1 wrote /tmp/fx18-real": the job grandchild's write after the reuse.
- **F3 (identity).** analyze_m.txt is cmp-identical to the branch before stage 1 (5ca565b), on the same records, for
  toy fx6, toy fx12, rekey 1/4 and A1a fx15. This matches scratch-a's `a-identity.txt`.

```
# cross-lane fix stage 1 (finding 1, P-B1), head: the commit carrying this file; the analysis of saved runs
$ (F1, F2) python3 harness/lanes/proto/analyze_m.py <fx18 run>   (toy/fx18.sh: forced pid reuse, MEASURED run of scan/crosslane/fx18)
F0 lane 1 lookups 452 writes 0 leftover 0 -> PROVEN
F1 lane 1 lookups 414 writes 3 leftover 0 -> PROVEN
OF1 lane 2 lookups 446 writes 2 leftover 0 -> UNPROVEN: F1 wrote /tmp/fx18-f1-waiting  | F1 wrote /tmp/fx18-go  | F1 wrote /tmp/fx18-real 
F2 lane 2 lookups 401 writes 0 leftover 0 -> UNPROVEN: F1 wrote /tmp/fx18-f1-waiting  | F1 wrote /tmp/fx18-go  | F1 wrote /tmp/fx18-real 
F3 lane 2 lookups 401 writes 0 leftover 0 -> UNPROVEN: F1 wrote /tmp/fx18-f1-waiting  | F1 wrote /tmp/fx18-go  | F1 wrote /tmp/fx18-real 
F1 (I4: no reason from a non-job write in F2): 0 non-job-write reasons
F2 (must fail: F3 UNPROVEN on the job grandchild's /tmp/fx18-real): 1
$ (F3) analyze_m.py of this head against 5ca565b (the branch before stage 1), the same records, runs without pid reuse
cap/unset-toy/v4.1.12-fx6: cmp-identical
findings/e1-toy-fx12: cmp-identical
cap/unset-rekey1: cmp-identical
cap/a1a-fx15-wj: cmp-identical
```

## Reset hold length

The order came by message from the coordinator. The plan input is new-brain
`gstack/projects/Mircoguidetti-new-brain/plan-reset-hold-length-20261205.md`. This is a code read plus timings from a
scratch copy of the proto (`/srv/scratch/rh`; the timing lines are in `scan/rhold/scratch-copyfp-timing.diff`). No
change is on the branch. Machine: this container, 4 CPUs, 16 GB.

### Which holds pay copyfp

This is from `run_lane_m.sh:100-113`. A reset hold runs copyfp only for a key in FIRSTS:
- **lane mode:** each slice's first file (`/lanes/slices.json`);
- **the scan:** every reset hold (`SCAN`);
- **fresh-at-k:** k's reset hold. It uses copyfp too, although that lane ends right after.

Every other reset hold is acked at once. The verification lane reads its own server directly (`:108`): it ends
right after, so its reads move nothing that is used later.

So in a lane run, only the first file of each slice pays the copy, not every lane file. In the scan, every file pays
it. The capir false red is its slice's first file (capirTestClient, F0, the file whose reset hold scan-c measured).

### 1. copyfp, phase by phase (MEASURED, `scan/rhold/phases.txt`)

| Run | Hold | pg_basebackup | Copy-server start | svcfp | Teardown | Total |
|---|---|---|---|---|---|---|
| toy fx1 scan, serial lane | F0-F3 | 962-1621 ms | 255-341 ms | 986-1089 ms | 62-73 ms | 3.0-3.6 s |
| toy fx1 scan, fresh-at-k | F1-F3 | 2217-2240 ms | 347-402 ms | 1135-1217 ms | 40-51 ms | 3.8 s |
| rekey 1/4, 2 lanes | lane 1 F0 | 2231 ms | 117 ms | 1179 ms | 63 ms | 3.6 s |

- On the toy and rekey the hold is 3.0-3.9 s. pg_basebackup is the largest part, then svcfp.
- Lane 2's reset hold for its first file did not fire in the rekey run. Rekey runs its files in one worker
  (singleFork, as REPORT-M0 notes), so lane 2 has one sample less.
- capir's 6.5-10.5 s (scan-c) was not measured here. capir fingerprints six databases
  (`capir/app.sh` DBNAME), and pg_basebackup copies all of them. The per-database parts (svcfp's fp2.sh pass per
  database) grow with the count. That part is ESTIMATED.

### 2. What "no read in the lane's server" protects

**The read-set rule's counters, not the fingerprint.**
- **The rule.** Probe Q (`readset.py`) takes the server's per-relation access counters at the holds
  (`stats-<id>.json`). A differing relation is unread by slice i only if its counters did not move
  (`readset.touched`, `per_item`).
- **What a read would do.** A fingerprint read in the lane's server reads every relation (fp2.sh's
  `string_agg` over every table). That moves `seq_scan`, `seq_tup_read` and the heap/index block counters of every
  relation, so every differing item would look read by the slice. Every read-set boundary would fail.
- **Where it is written.** The rule comes from run_lane_m.sh's header: "the lane side's reset-hold fingerprint is
  taken from a copy … so the fingerprint's own reads never move the lane's counters".

**The fingerprint itself is not disturbed by a read:**
- the canon fingerprint excludes `pg_statistic` and the statistics views;
- sequence access counts (seqio) are printed apart from the hash;
- a read leaves sequences' `last_value` alone.

**A read can be made invisible to the counters, MEASURED** (`scan/rhold/trackcounts.txt`, a throwaway
postgres:16-alpine, a table of 100 rows and two sequences):
- svcfp with the default moved `public.t`: seq_scan 1→2, seq_tup_read 0→100, heap_blks_hit 99→100, idx_blks_hit
  101→102.
- The same svcfp with `PGOPTIONS='-c track_counts=off'` moved none of the relation's or the sequences' counters.

So option B (fingerprint the lane's server) keeps the read-set rule's input, provided svcfp's sessions run with
`track_counts=off`. That needs a superuser role, which the lane's DBUSER is for rekey, the toy and capir (each
image's `POSTGRES_USER`).

Other side effects of a read are physical, not logical: hint bits, page pruning, `pg_internal.init`. The fingerprint
is logical.

### 3. The serial reference

- **In the scan,** the "serial at k" side is lane 1 of the per-file arm. It runs copyfp at every reset hold, as
  fresh-at-k does at k's. The fingerprints are compared like with like: both are taken from a copy, at the same
  point in the file.
- **The configured serial** (`<app>/serial.sh`, the wall that the ceiling and the speed bars use) runs the job with
  no hold at all. So:
  - the lanes' holds are engine overhead that the serial reference does not pay;
  - a test sensitive to a 7 s block passes serially and fails in a lane.
- **The M2 boundary** compares lane i's first-file fingerprint (from a copy) with the verification lane's (a direct
  read, at the same reset hold). The state is like with like, but the block on the verification lane's worker is
  shorter.

### 4. The cheapest consistent copy (MEASURED at the same hold, `scan/rhold/phases.txt` "ALT")

| Method | toy (72 MB data dir) | rekey 1/4 (78 MB data dir, 64 MB upper) |
|---|---|---|
| pg_basebackup (today) | 962-2240 ms | 2231 ms |
| copy of the overlay upper (`cp -a pg/du`) | 60-148 ms | 100 ms |
| CHECKPOINT + copy of the whole data dir | 35-51 ms + 81-188 ms | 31 ms + 216 ms |
| `cp --reflink` | refused: the store is ext4 (reported "ext2/ext3") | refused |

**Consistency.** A file copy of a running server is consistent only in one of two ways:
- inside a low-level backup (`pg_backup_start`, copy, `pg_backup_stop`, with its WAL); that is what pg_basebackup
  does, over the wire;
- with every writer stopped.

During the hold the worker is blocked, but the job's other backends can still write: lane-persistent processes and
servers started in `beforeAll`. So can autovacuum and the checkpointer. A bare "CHECKPOINT + cp" is therefore not
consistent. A low-level backup with the upper copied as files would be (ESTIMATED: about the CHECKPOINT plus copy
time).

The copy-server start (0.1-0.4 s) and svcfp (1.0-1.2 s) remain. They need not block the worker once the copy exists
(point 5).

A warm copy server cannot serve a new copy without a restart, so it saves at most the start (0.1-0.4 s).

### 5. Option C: a state off the worker that equals the state after beforeEach

**No.**
- After the worker is released, the test body runs and may write.
- Before the hold, the first beforeEach has not finished.
- No later or earlier instant has the same state in general.
- Other job processes can write even while the worker is held. That exposure is the same for today's copy.

The one sound variant keeps the block, but only for a consistent snapshot: the low-level backup's checkpoint and
upper copy, about 0.1-0.3 s here. It then releases the worker and runs the copy server and svcfp afterwards, off the
worker. That is A and C together. The fingerprint describes exactly the state at the hold. If the snapshot step
cannot finish under a bound, D's rule applies: fail closed to WJ.

Outputs: `scan/rhold/` (phases.txt, trackcounts.txt, toy-scan-fx1/, rekey1/, scratch-copyfp-timing.diff).

## O1 unlogged

The order is new-brain `main-eng-review-reset-hold-20261205.md`, "O1", with the fix decided under rule 10.
Machine: this container, 4 CPUs, 16 GB. Every result is MEASURED.

- **The gap.** `fp2.sh` hashes only `relpersistence='p'` relations, so an unlogged or temp table's content is
  invisible to the reset fingerprint.
  - pg_basebackup, which makes the verification lane's copy, does not copy unlogged data either.
- **The fix** (head f96d4c4):
  - **svcfp.py** prints one line per unlogged or temp relation (`relkind` r, p, m, S) of every database,
    "unlogged <db> <rel>" or "temp <db> <rel>", outside the hashes.
  - **boundary.judge** does not hold a boundary while any such line is present on either side. The reason is
    "unlogged relation <db>.<rel>" (or "temp relation …").
  - The reason does not start with "service fingerprint", so the read-set rule cannot hold it either. scan.py's cuts
    use the same judge.
- **The fixture, O1-F (toy fx21).**
  - f0's own first beforeEach runs `create unlogged table ul(v int)` and inserts a row.
  - f1, the first file of slice 2, reads `ul`.
  - The command, run in the 84942cf worktree and then on this head:
    `APP=toy TOYV=4.1.12 TOYFIX=fx21 NOWJ=1 C1=1 CUTS=1 ARM=perfile bash proto_m.sh <OUT> 2`

| Head | Slice-2 boundary | Reason | JOB |
|---|---|---|---|
| 84942cf (the pin) | **held** | (none) | lanes |
| f96d4c4 (the fix) | **not held** | unlogged relation toy_test.public.ul | WJ: boundary of slice 2 failed: unlogged relation toy_test.public.ul |

- At the pin, f1 in lane 2 printed "FX21 rows in ul: 1": the row came through the overlap run OF0 of slice 1's last
  file.
- The boundary was held because neither fingerprint sees the unlogged table. That is the false green the review
  predicted.
- After the fix, all three reset fingerprints of the run carry "unlogged toy_test public.ul" (the lane's, the
  verification's and the prelude's), and the boundary is not held.

Outputs: `scan/o1/pin-84942cf/`, `scan/o1/fix-f96d4c4/` (boundary.json, decision.txt, rec/*/rfp-*.txt).

### Stage 2: sound fd tracking (finding 2, P-B2, P-B3, P-B4, I1, I3, I7, I9)

The head is **802b277**. Its code commits are c38dff9 (sensor), 05d8b42 (fd map), b4b1276 (boundary.py and
prelude_wj.py membership) and f96d4c4 (O1, the reset-hold review's first probe). Machine: this container, 4 CPUs,
16 GB. Every result is MEASURED.

#### What changed

**Sensor** (`gen_sensor2.py`, `sensor2.bt`, 632 lines):
- **O records:** `O <enter t> <ns> <pid> <tid> <op> <a0> <a1> <a2> <ret> <exit t>`.
  - The calls: `close`, `close_range` (fd, max, flags), `dup`, `dup2`, `dup3` (with flags), every `fcntl` (fd, cmd,
    arg), and `ioctl` only for FIOCLEX and FIONCLEX.
- **P records** carry their exit time (I3).
- **openat2** records `how->flags`, read through the pointer at enter.
- **Clone flags.** Saved per tid at enter:
  - `clone`: clone_flags;
  - `clone3`: `cl_args->flags`;
  - `fork`: SIGCHLD;
  - `vfork`: CLONE_VM|CLONE_VFORK|SIGCHLD.

  The fork record prints them, with bit 63 set when known (I1).
- **END** clears the new maps, so `Z end` stays the last line.
- **`tracefile.HEADS`** has `O`. Before that change an O line was joined into the path before it, as a continuation.
- **I9:** run_m.sh records `/proc/sys/kernel/io_uring_disabled` (`io_uring.txt`). Anything but 2 is WJ.

**Analysis** (`analyze_m.py`, the main loop):
- **The map.** It is per tgid. An fd maps to the open's whole lookup set (I7) and its close-on-exec bit (True,
  False, or not known).
- **What changes it:**
  - **Open:** an open that returns N sets N. O_CLOEXEC comes from the flags, or openat2's `how->flags`. An open of an
    engine path maps to no lookup.
  - **Dup:** `dup`, `dup2`, `dup3` and `fcntl` F_DUPFD(_CLOEXEC) copy the source's entry, with the bit the call
    sets. A dup of an unmapped source erases the target. A failed dup changes nothing.
  - **Close:** `close` erases N whatever it returns. `close_range` erases its range, or with CLOSE_RANGE_CLOEXEC
    sets the bit.
  - **Bit only:** F_SETFD, FIOCLEX and FIONCLEX set or clear the bit.
  - **Exec:** erases every entry whose bit is not known to be clear (P-B3).
  - **Fork:** copies the parent's map. Shared tables follow P-B2:
    - CLONE_FILES without CLONE_THREAD: both tables become unknown;
    - CLONE_THREAD without CLONE_FILES: the tgid's table becomes unknown;
    - unknown flags count as both.
  - **Overlap:** two operations on one number of one table that overlap in time make it unknown (I3).
- **Where it is read:**
  - every AT_EMPTY_PATH lookup of an EMPTY_OK syscall that does not write;
  - every exec name `/dev/fd/N[/…]`, read before the exec erases anything (P-B4).

  Unknown is `any`, always. `utimensat(fd, "")` stays `any-write`.
- **Door (I1):** a clone with any CLONE_NEW* flag.
- **Older traces:** a trace of the older sensor (no exit times) has no map; every fd lookup stays `any`.
  - On the old traces the output is cmp-identical to stage 1: toy fx6, toy fx12, rekey 1/4, A1a fx15, fx18 and fx16.

**boundary.py and prelude_wj.py** (coordinator, rule 10): the job set follows every fork in time order, and each
record is judged by its pid's membership at its time. They are cmp-identical to 5ca565b on fx6, fx12, rekey 1/4 and
fx15 (`scan/crosslane/stage1-boundary-prelude.txt`).

**Left as is:** analyze7.py, the old run.sh path. It is noted for the code review.

#### The sensor's cost (finding 3, the first probe)

capir 2 lanes and rekey 1/4 ran on c38dff9 (the new sensor) and are compared with 84942cf's runs of the same jobs
(`scan/crosslane/cost/`).

| | capir, 84942cf | capir, new sensor | rekey 1/4, 84942cf | rekey 1/4, new sensor |
|---|---|---|---|---|
| Lane trace records | 1951041 | 2567543 (O records: 615307) | 2129639 | 2768674 (O records: 654942) |
| Sensor seconds | 748 | 765 | 332 | 343 |
| Records per second | 2608 | 3356 (+29%) | 6415 | 8072 (+26%) |
| `Lost` lines (lane, verification) | 0, 0 | **0, 0** | 0, 0 | **0, 0** |
| trace.out.gz | 22175612 B | 41119092 B (+85%) | 25863360 B | 45779409 B (+77%) |
| Analysis peak RSS, analyze_m.py (each analyzer on its own run) | 543276 kB, 23.4 s | 544412 kB, 30.2 s | 539768 kB, 20.7 s | 555420 kB, 26.4 s |
| Sensor SIGINT to exit | 36.4 s | 36.8 s | 37.1 s | 37.2 s |

- O records are about 31% as many as P records, so "close about as frequent as open" (M3) holds only in part.
- No events are lost.
- **I2's optional "not a file" marks are not built.** On capir the one `any` left comes from an I3 overlap (below),
  not from an fd that a socket or pipe made, so the marks would free nothing measured.

**What it frees (MEASURED on capir):** the lane-2 UNPROVEN files go from **22 to 3**
(`scan/crosslane/cost/lane2.txt`).
- F22 and F37 are loopback doors.
- F27 keeps one `any`. It is `statx(19, "")` after main thread 28625's `close(19)` overlapped a worker thread's
  `openat` returning 19, 0.7 µs apart. That is the only overlap among 1318 operations on fd 19. Rule I3 makes the
  number unknown, as designed.

On rekey 1/4 there is no cross-lane reason either way: 21 and 23 lane-2 files, from two runs.

#### The user-namespace probe (I1)

- **In a lane: no.** fx20's f01 runs `unshare -U true` and `unshare -Ur true` as the job user. Both print "unshare:
  unshare failed: Operation not permitted". `max_user_namespaces` is 64276.
- **Outside a lane: yes.** The same uid (runner, 1001) on the host gets one (`unshare -Ur id` gives uid 0).
- The `unshare` syscall is a door either way, and so now is a clone with CLONE_NEW*.

#### Fixtures (toy, new sensor, `scan/crosslane/s2/fixtures.txt`)

fx20 runs with `CUTS=2`:
- lane 1 has f00 (it rewrites `/tmp/x` and `/tmp/tool`) and f01;
- lane 2 runs one case of `toy/fdtool/fdtool.c` per file;
- the fds for `/tmp/x` and `/tmp/tool` come by SCM_RIGHTS from `fdsrv.py`, which the prelude starts, never by a
  path lookup in the window (I6);
- every case's lookup is `statx(fd, "", AT_EMPTY_PATH)`, as Node makes it.

| # | Case | Must | Result |
|---|---|---|---|
| F1 (stage 2) | fx18: a non-job write on a reused job number | pass | **F2 PROVEN** |
| F2 | fx18: the job grandchild's write after the reuse | fail | **F3 UNPROVEN** "F1 wrote /tmp/fx18-real" |
| (coordinator) | fx18: a job grandchild's door after the reuse | counts | **F1 UNPROVEN** "door: connect loopback 127.0.0.1:9" |
| F4 | fx19 f2: a dirfd lookup of `fx19-shared` | fail | **UNPROVEN** "F0 wrote /tmp/fx19-shared (as ..fx19-shared)" |
| F5 | fx19 f3: an fstat of a dirfd of /usr, then `bin` | pass (I5) | no cross-lane reason (CPython's `._pth` fail-closed only) |
| F5b | fx20: open `/usr/bin/env`, then fstat | pass | **PROVEN** |
| F6 | dup2 of a received `/tmp/x` fd onto N (N was `/tmp/a6`) | fail | **UNPROVEN**, as any |
| F7 | `/tmp/a7` on N, close N, a received `/tmp/x` fd lands on N | fail | **UNPROVEN**, as any |
| F8 | clone(CLONE_FILES), the sibling dup2s a received `/tmp/x` fd onto N | fail | **UNPROVEN**, as any |
| F8b | clone(CLONE_THREAD without CLONE_FILES), the same | fail | **UNPROVEN**, as any |
| F9 | open without O_CLOEXEC, exec, fstat in the new image | pass | **PROVEN** |
| F9b | F_SETFD FD_CLOEXEC, exec, a received `/tmp/x` fd on N | fail | **UNPROVEN**, as any |
| F9c | FIOCLEX, the same | fail | **UNPROVEN**, as any |
| F9d | openat2 with O_CLOEXEC, the same | fail | **UNPROVEN**, as any |
| F10 | close_range over N, a socket on N, fstat N | fail | **UNPROVEN**, as any |
| F11 | fx16: one lane-1 write, unread | lane-2 PROVEN except the real fchdir `.` | **OF1 and F3 PROVEN**; F2 UNPROVEN on its fchdir `.` |
| F12 | fexecve of `/tmp/tool` (received fd, `/dev/fd/N`) | fail | **UNPROVEN**, as any |

The fx20 cases also carry the door "connect unix /tmp/fdsrv.sock" (R9-1), because the fd comes from a lane-persistent
server. Their "as any" reasons are the fd map's: `fx20-i6.txt` shows, for every lane-2 file:
- no path or suffix lookup of `/tmp/x` or `/tmp/tool`;
- an `any` lookup in each must-fail case;
- none in F5b and F9.

#### A gap found by the fixture (pre-existing, for the code review)

The first fx20 run used glibc's `fstat()` in fdtool. On glibc 2.39 that is the `fstat` syscall (strace shows
`fstat(3, …)`). It carries no path, so the sensor records no lookup for it. With it, the must-fail cases showed only
the door, and F10 came out PROVEN (`fixtures.txt`, last part).

Node's `fs.fstat` uses `statx(fd, "", AT_EMPTY_PATH)`, which is recorded, and fdtool now does the same. But any
access through an fd adds no lookup in the window: `fstat`, `read` or `mmap`. The open is the lookup.

That is sound when the open was in the window. It is not sound when the fd came from outside it:
- received by SCM_RIGHTS;
- inherited from a lane-persistent parent.

A received fd comes through a unix connect to a lane-persistent socket, which is a door today (R9-1). An fd inherited
across fork or exec from a lane-persistent parent has no such door. The review should decide whether fd access
syscalls on fds the map does not know should count as `any`.

#### Pin candidate

802b277 carries stages 1 and 2 and O1. MEASURED, from /srv/cand at 802b277 (files in `scan/crosslane/s2/check-*.txt`
and `run-*.log`):

| Vitest | toy fixtures | port fixtures |
|---|---|---|
| 4.1.12 | 11/11 PASS | 7/7 PASS |
| 5.0.5 | 11/11 PASS | 7/7 PASS |
| 5.1.2 | 11/11 PASS | 7/7 PASS |
| 4.1.12, guard 26432 | 11/11 PASS | 7/7 PASS |

No red on any version; nothing was rerun. 802b277 is the stage-2 pin candidate.

```
$ APP=toy TOYV=4.1.12 TOYFIX=fx20 NOWJ=1 C1=1 CUTS=2 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 2   (fdtool's lookup: statx(fd, "", AT_EMPTY_PATH))
JOB -> WJ: prelude fail-closed: openat path holds a newline or unit separator
F0 lane 1 lookups 435 writes 2 leftover 0 -> PROVEN
F1 lane 1 lookups 408 writes 0 leftover 0 -> UNPROVEN: door: unshare
OF1 lane 2 lookups 440 writes 0 leftover 0 -> UNPROVEN: door: unshare
F2 lane 2 lookups 401 writes 0 leftover 0 -> PROVEN
F3 lane 2 lookups 402 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F4 lane 2 lookups 402 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F5 lane 2 lookups 402 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F6 lane 2 lookups 402 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F7 lane 2 lookups 402 writes 1 leftover 0 -> PROVEN
F8 lane 2 lookups 403 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F9 lane 2 lookups 403 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F10 lane 2 lookups 403 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F11 lane 2 lookups 402 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any)
F12 lane 2 lookups 401 writes 0 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
USERNS max_user_namespaces 64276
USERNS unshare -U true: no: unshare: unshare failed: Operation not permitted
USERNS unshare -Ur true: no: unshare: unshare failed: Operation not permitted

# I6 (analyze_m.py of this head, its look sets): per lane-2 file, any lookup of /tmp/x or /tmp/tool by path, and whether it has an any lookup
F2   (case F5b ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: False
F3   (case F6  ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True
F4   (case F7  ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True
F5   (case F8  ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True
F6   (case F8b ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True
F7   (case F9  ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: False
F8   (case F9b ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True
F9   (case F9c ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True
F10  (case F9d ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True
F11  (case F10 ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True
F12  (case F12 ): path lookups of /tmp/x or /tmp/tool: none; suffix lookups: none; any lookup: True

$ bash harness/lanes/proto/toy/fx18.sh <OUT>
X=4846 (f0's job child)
X exited
lane 1 script 2416
f1 waits
helper: hit after 1 tries
go given
run rc=0
JOB -> lanes (no WJ trigger)
F0 lane 1 lookups 451 writes 0 leftover 0 -> PROVEN
F1 lane 1 lookups 521 writes 3 leftover 0 -> UNPROVEN: door: connect loopback 127.0.0.1:9 (R9-1: no own-endpoint exemption) | fail-closed: openat path holds a newline or unit separator
OF1 lane 2 lookups 553 writes 2 leftover 0 -> UNPROVEN: F1 wrote /tmp/fx18-f1-waiting (looked up as /tmp/fx18-f1-waiting) | F1 wrote /tmp/fx18-go (looked up as /tmp/fx18-go) | F1 wrote /tmp/fx18-real (looked up as /tmp/fx18-real) 
F2 lane 2 lookups 400 writes 0 leftover 0 -> PROVEN
F3 lane 2 lookups 400 writes 0 leftover 0 -> UNPROVEN: F1 wrote /tmp/fx18-real (looked up as /tmp/fx18-real)

$ APP=toy TOYV=4.1.12 TOYFIX=fx19 NOWJ=1 C1=1 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 2
JOB -> lanes (no WJ trigger)
F0 lane 1 lookups 432 writes 1 leftover 0 -> PROVEN
F1 lane 1 lookups 400 writes 1 leftover 0 -> PROVEN
OF1 lane 2 lookups 432 writes 1 leftover 0 -> UNPROVEN: F1 wrote /tmp/fx19-own (looked up as /tmp/fx19-own)
F2 lane 2 lookups 489 writes 0 leftover 0 -> UNPROVEN: F0 wrote /tmp/fx19-shared (looked up as ..fx19-shared) | F1 wrote /tmp/fx19-own (looked up as /tmp) | fail-closed: openat path holds a newline or unit separator
F3 lane 2 lookups 489 writes 0 leftover 0 -> UNPROVEN: fail-closed: openat path holds a newline or unit separator

$ APP=toy TOYV=4.1.12 TOYFIX=fx16 NOWJ=1 C1=1 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 2
JOB -> lanes (no WJ trigger)
F0 lane 1 lookups 432 writes 1 leftover 0 -> PROVEN
F1 lane 1 lookups 399 writes 0 leftover 0 -> PROVEN
OF1 lane 2 lookups 431 writes 0 leftover 0 -> PROVEN
F2 lane 2 lookups 488 writes 0 leftover 0 -> UNPROVEN: F0 wrote /tmp/fx16-written-by-f0 (looked up as any) | fail-closed: openat path holds a newline or unit separator
F3 lane 2 lookups 399 writes 0 leftover 0 -> PROVEN

$ (the first fx20 run, glibc fstat(): the fstat syscall, no recorded lookup)
F0 lane 1 lookups 435 writes 2 leftover 0 -> PROVEN
F1 lane 1 lookups 408 writes 0 leftover 0 -> UNPROVEN: door: unshare
OF1 lane 2 lookups 440 writes 0 leftover 0 -> UNPROVEN: door: unshare
F2 lane 2 lookups 401 writes 0 leftover 0 -> PROVEN
F3 lane 2 lookups 401 writes 1 leftover 0 -> UNPROVEN: door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F4 lane 2 lookups 401 writes 1 leftover 0 -> UNPROVEN: door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F5 lane 2 lookups 401 writes 1 leftover 0 -> UNPROVEN: door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F6 lane 2 lookups 401 writes 1 leftover 0 -> UNPROVEN: door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F7 lane 2 lookups 402 writes 1 leftover 0 -> PROVEN
F8 lane 2 lookups 402 writes 1 leftover 0 -> UNPROVEN: door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F9 lane 2 lookups 402 writes 1 leftover 0 -> UNPROVEN: door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F10 lane 2 lookups 402 writes 1 leftover 0 -> UNPROVEN: door: connect unix /tmp/fdsrv.sock (R9-1: no own-endpoint exemption)
F11 lane 2 lookups 401 writes 1 leftover 0 -> PROVEN
F12 lane 2 lookups 401 writes 0 leftover 0 -> UNPROVEN: F0 wrote /tmp/tool (looked up as any) | F0 wrote /tmp/x (looked up as any) | door: connect unix /tmp/fds
```

### fd carry-over (Cross-lane fix, the addendum after stage 2)

The order is the coordinator's addendum to `main-eng-review-cross-lane-rule-20261205.md` (new-brain e880258, rule 10).
The fix is in 4a8b6eb, with one follow-up in 3bf0318: a host device that L4 allows is not a lookup. The pin candidate
is **3bf0318**. Machine: this container, 4 CPUs. Every result is MEASURED.

#### The probe first: fx25 on 802b277

fx25 (`proto/toy/mk.py`) runs with 2 lanes and CUTS=2:
- The prelude writes `/tmp/x` and starts `fx25/holder.py`. This is a lane-persistent job process. It opens `/tmp/x` at
  once (fd B) and keeps it.
- f0 (lane 1) rewrites `/tmp/x`; f1 (lane 1) is plain.
- f2, lane 2's first file, has the holder open `/tmp/x` again (fd A).
- f3 has the holder `pread` fd A. This is must-fail 1: the fd was opened in an earlier lane-2 file.
- f4 has the holder `pread` fd B. This is must-fail 2: the fd was opened in the prelude.
- The holder takes each command by SIGUSR1 and answers in a file, so the probe needs no socket and opens no door.
- Each file logs what it read. In lane 2 that is "prelude", while serial would read "from f0".

fx25e is the must-pass: the same shape on `/usr/bin/env`, which nothing writes.

```
$ APP=toy TOYV=4.1.12 TOYFIX=fx25 NOWJ=1 C1=1 CUTS=2 ARM=perfile bash harness/lanes/proto/proto_m.sh <OUT> 2   (at 802b277)
F2 lane 2 lookups 404 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/x (looked up as /tmp/x)
F3 lane 2 lookups 403 writes 1 leftover 0 -> PROVEN
F4 lane 2 lookups 403 writes 1 leftover 0 -> PROVEN
FX25 f3 fd A (opened in f2) reads: "prelude"
FX25 f4 fd B (opened in the prelude) reads: "prelude"
```

**At 802b277 both must-fails come out PROVEN: the false green is real.** F3 and F4 read lane 2's own `/tmp/x`
("prelude") where serial reads f0's ("from f0"), and nothing in their windows looks `/tmp/x` up. fx25e is PROVEN on
F2-F4.

#### The fix: carry-over at each hold

- **The fd list.** At every main hold (pre, and after each file), `fdlist.py` runs first, before the release. It
  records every open fd of every process in the lane's pid namespace: the host `/proc` entries by host pid, with each
  readlink target. The output is `fd-<hold>.json`.
- **The rule in analyze_m.py.** Every file k of a lane gets the following lookups:
  - The lookup sets of every fd entry that the map knows in the lane's job processes, taken twice: at T0 and at k's
    start marker. T0 is the end marker of the lane's previous file, or the pre hold for its first file. From T0 on,
    the gap's work counts as k's (R10-1), so an fd read in the gap is covered.
  - For each fd the map does not know (missing from the map, or unknown), the target from the list at the hold
    between T0 and k's start:
    - a path in the lane's tree is that path's lookup;
    - a socket, pipe, anon inode or memfd follows today's door rules and adds no lookup;
    - a file in the lane's engine directory (the runner's console, the logs) or a host device that L4 allows
      (`/dev/null`) adds no lookup;
    - anything else is `any`.
  - `any` in four more cases:
    - an fd that the map made unknown after the hold began;
    - a missing or unreadable list;
    - a job process born after the hold whose inherited fds no listed ancestor shows;
    - a window with no start marker or no hold.
- **Not traced:** `read` and `mmap`.
- **Old runs** have no fd list, so their windows read `any`, which is fail-closed. One example: the stage-2 fx20
  records under this analysis give F2 `any` too.
- **A process that died before the hold** keeps its last known entries in the T0 set, because the sensor records no
  process exit. That over-counts rather than under-counts.

```
$ (the same commands at 3bf0318)
fd carry-over F3: 2 lookups carried
OF1 lane 2 ... -> UNPROVEN: F0 wrote /tmp/x (looked up as /tmp/x)
F2 lane 2 ... -> UNPROVEN: F0 wrote /tmp/x (looked up as /tmp/x)
F3 lane 2 lookups 405 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/x (looked up as /tmp/x)
F4 lane 2 lookups 405 writes 1 leftover 0 -> UNPROVEN: F0 wrote /tmp/x (looked up as /tmp/x)
fx25e: OF1, F2, F3, F4 -> PROVEN (2 lookups carried each: /usr/bin/env, and npm's own debug log under /home/runner/.npm/_logs)
```

| fx25 case | 802b277 | 3bf0318 |
|---|---|---|
| must-fail 1: fd A from lane 2's first file, F3 | **PROVEN (false green)** | UNPROVEN "F0 wrote /tmp/x" |
| must-fail 2: fd B from the prelude, F4 | **PROVEN (false green)** | UNPROVEN "F0 wrote /tmp/x" |
| must-pass: the same on `/usr/bin/env` (fx25e F2-F4) | PROVEN | PROVEN |

OF1 is UNPROVEN at 3bf0318 too, because fd B is open in every lane-2 window. That is the rule as decided.

The two lookups carried in each fx25 window are `/tmp/x` and npm's debug log (`/home/runner/.npm/_logs/<time>-debug-0.log`,
held open by the npm process that started the runner). The list at F2's hold shows no other lane-tree path outside
`/dev`.

Every fx25 and fx25e run, at both heads, goes WJ at the job level with "prelude fail-closed: openat path holds a
newline or unit separator". This is not new: the stage-2 fx20 runs, which also start a Python helper in the prelude,
give the same line. The file verdicts above are analyze_m.py's. Outputs: `scan/crosslane/fd/` (`fixtures.txt`,
`base-fx25*`, `fix-fx25*`).

#### Cost: lane-2 PROVEN on capir 2 lanes and rekey 1/4

The runs are on 3bf0318, which writes the fd lists. 802b277's analyze_m.py and the fix's analyze_m.py were each run on
the same records, so the counts differ only by the rule.

| job | lane-2 PROVEN, 802b277's analysis | lane-2 PROVEN, the fix | lookups carried (windows) | `any` from carry-over |
|---|---|---|---|---|
| capir, 2 lanes | 18 / 21 | 18 / 21 | 0 (42 windows) | none |
| rekey 1/4, 2 lanes | 31 / 56 | 31 / 56 | 0 (112 windows) | none |

- **The cost is zero on both jobs.** Each file's verdict line is the same at both heads.
- **Why no lookups are carried.** At F20's hold on capir, the lane's 17 processes hold 428 fds. 274 are the Postgres
  server's data files, which are the hook's and not the job's. The job's own fds are pipes, sockets, anon inodes,
  `/dev/null` and the engine's logs. None of them is a lane-tree path or an unknown target.
- **capir's 3 lane-2 UNPROVEN files** are the same as in stage 2: F22 and F37 are loopback doors, and F27 is the I3
  overlap.

Outputs: `scan/crosslane/fd/{capir-2lanes,rekey1}` and `*.analyze-{802b277,fix}.txt`.

Two incidents during the runs, neither of which affects a result above:
- A container restart stopped fix-fx25e after about 3 min. Its partial output was removed and the run done again.
- The first capir run hit a full disk (No space left). It was removed and run again, after deleting scratch copies
  whose results were already on the branch.

#### Pin candidate

3bf0318 carries stages 1-2, O1, this fix and the reset-hold fix. MEASURED, from /srv/fdh at 3bf0318 (the files are
`scan/crosslane/fd/pin/check-*.txt` and `run-*.log`):

| Vitest | toy fixtures | port fixtures |
|---|---|---|
| 4.1.12 | 11/11 PASS | 7/7 PASS |
| 5.0.5 | 11/11 PASS | 7/7 PASS |
| 5.1.2 | 11/11 PASS | 7/7 PASS |
| 4.1.12, guard 26432 | 11/11 PASS | 7/7 PASS |

No check failed and nothing was rerun. **3bf0318 is the pin candidate.** proto/ is unchanged since 3bf0318.

## classes.py quoting (determinism outcome review, finding 6)

**The fix** (`proto/classes.py`, `unquote()`):
- `outcome()` now unquotes each fingerprint item name before matching it against scan.json's `differing` names. Each
  double-quoted identifier part is unquoted, with `""` read as `"`:
  - `"Congregation_id_seq"` becomes `Congregation_id_seq`;
  - `public."Event"` becomes `public.Event`.
- A name with no quote is unchanged, and an unterminated quote is kept as written.
- No proof code changes. probe_mode, combine and the classes themselves are untouched.

**The fixture** is `scan/classes/quoting-fixture.sh`, with its output in `quoting-fixture.txt`, MEASURED:
- **Input:** unitae's saved determinism items, from claude/scan-c a6450f31c, `harness/lanes/scan/unitae/det-1`. That is
  scan.json plus 812 `rec/*/rfp-*.items`.
- **One file added by the fixture:** the saved set has no `rec/keys.json`. probe_mode reads only its length, so the
  fixture writes it from scan.json's own `file_names` (272 files).

```
== classes.py at 3bf0318 (the pin)
ub_fp_only with noise removed: provable cuts 0, S 1, longest 1195.6 s
ub_fp_only with leftover or mixed removed: provable cuts 0, S 1, longest 1195.6 s
== classes.py at the fix
ub_fp_only with noise removed: provable cuts 0, S 1, longest 1195.6 s
ub_fp_only with leftover or mixed removed: provable cuts 158, S 54, longest 33.0 s
== item classes (the same at both: the fix changes only the matching)
identical item lines: 130
     84 leftover
     26 mixed
     20 noise
```

**What it shows:**
- At the pin the two counterfactuals tie at S 1. That is the bug: none of the 69 quoted items named by the
  fingerprint-only cuts finds a class.
- At the fix, "leftover or mixed removed" gives 158 provable cuts and S 54.
- These numbers equal scan-c's hand-unquoted computation (REPORT-SCAN-unitae.md, 43ee2181b: S 54, and the classes
  84 / 26 / 20).
- plur's and capir's saved items are not on this machine, so the fix was not re-run on them. scan-c's unquoted
  computation reports them unchanged.

## Reset hold fix

The reset-hold review (`main-eng-review-reset-hold-20261205.md`, finding 1, with the round-1 patches) was built in
e990391 and fixed in 3bf0318, which is the pin. Every result below is MEASURED in this container (4 CPUs, 16 GB). Runs
are in `scan/rhold/fix/` (`runs.txt` and `runs.txt.note`). Variants are scratch copies of the pin's proto
(`/srv/rhs/<variant>`, made by `/srv/rhs/mkvar.sh`, never on the branch).

**A bug in e990391, fixed in 3bf0318.** `rhold_hold.sh` used DBUSER, DBPASS and DBMAINT, which `run_lane_m.sh` does not
export. The script therefore ended at `set -u` before psql, and every hold read as "no low-level backup". The fix:
- the script uses the exported FP_USER, FP_PASSWORD and FP_DB;
- its own errors go to `rh-<key>.sherr`, and the caller names that file when the script leaves no psql status.

The first fixture chain hit this bug and was removed; every result below is from runs after 3bf0318.

### Fixtures

| fixture | expected | MEASURED | |
|---|---|---|---|
| F1 identity, toy fx1 scan | old copyfp and the split copy give the same `rfp` | plain and canon identical at all 4 lane-1 holds | pass |
| F1 identity, rekey 1/4, 2 lanes | as above | plain and canon identical at the paying hold (lane 1 F0) | pass |
| F2 (a) target removed (P-I1 alone) | shows what P-I1 alone gives | copies equal the base. Recovery ends at the backup's end LSN, because only WAL up to the stop segment was copied | shown |
| F2 (b) target removed, pg_wal copied again after the release | must fail | F0's copy holds `(1,"from f0")`, f0's write after the hold (base: empty). F1-F3: the copy server fails ("could not locate required checkpoint record"): no fingerprint, boundary not held | fails, as required |
| F3 fx22 (2 lanes, CUTS=1) | reset fingerprint differs, boundary not held "as at the pin" | **held at the fix and at 84942cf** (canon equal in lane 1 F0, lane 2 F1 and v2 F1). Lane 2 first runs the overlap OF0, which runs f0's first beforeEach, so lane 2 has the row too. f1 reads 1 row in lane 2, as in serial | the review's expectation does not match fx22 as built (see below) |
| F4 nowal (no WAL copied) | FATAL, the boundary fails | every copy server: "could not locate required checkpoint record"; `rfp` is svcfp's traceback; both boundaries "service fingerprint (canon) differs" | pass |
| F4q fx5 scan (8 holds queued) | the queue works | 8 after-parts of 3.0-3.6 s run one at a time. Each copy server starts about 0.1 s after the previous one shuts down, so there is no overlap. All 7 cuts provable | pass |
| F5 sleep 1500 ms | over bound, WJ | on-hold part stopped at 1006-1018 ms; worker released at 1067-1075 ms; WJ "reset hold over bound" for lanes 1-3 | pass |
| F5 sleep 5000 ms | released at about 1000 ms | stopped at 1007-1018 ms, released at 1068-1083 ms; WJ | pass |
| F6 capir, capirTestClient alone, LANES=1, x3 | 3 of 3 pass, waits printed | 15/15 tests pass in all 3 runs. Waits 1067, 1069 and 1217 ms. Each run is "reset hold over bound" (the on-hold part was stopped near 1000 ms), so each job is WJ | the false red is gone; the bound is exceeded (below) |
| F8 noslots (max_replication_slots=0 in lane mode) | "no low-level backup" | `nolowlevel`: "ERROR: replication slots can only be used if max_replication_slots > 0" at every hold; WJ | pass |
| F9 fx23 (tablespace) | tu keeps 600 rows, log line, boundary not held | 600 rows after every hold; "reset hold: tablespace, no split copy" at both paying holds; slice 2 not held | pass |
| F9 notscheck (the tablespace check removed) | must fail: tu loses its rows | the copy server started on the copy's tablespace link and recovered, **but the lane still read 600 rows** | must-fail not shown (below) |
| F10 fx24 scan (churn under the copy) | every hold gives a canon line | 5 of 7 holds had files vanish under cp (`cannot stat`), accepted by the stderr rule; all 7 copies ok, all with canon lines. The cuts are not provable (the churn makes lane and serial differ), which is not part of F10 | pass |
| F10 tmpfs (1 MB) | no canon | "copy failed: cp: error writing ... No space left on device" at every hold, no canon line, boundaries not held | pass |
| O1-F fx21 (unlogged) | slice 2 not held | not held: "unlogged relation toy_test.public.ul"; all three fingerprints carry the unlogged line | pass |
| toy fx6, the pin's base | as the toy check | b2 held by the read-set rule, b3 fails by I1 | pass |

Two runs had to be redone; `runs.txt.note` gives the details:
- F8's first variant set the slot limit on the prelude's server too. The prelude's pg_basebackup then failed, so no
  lane database started.
- Five capir runs were refused because rk-pg still held port 5432. They were removed and rerun.

**F3.** At 84942cf (`f3-fx22-pin84942cf`) and at the fix, slice 2's boundary is held, and correctly so:
- lane 2 reproduces f0's beforeEach write through the overlap file, and f1 reads the same 1 row as in serial;
- a fixture that shows a differing reset fingerprint would need the earlier file's write to be outside what the
  overlap replays;
- I did not change fx22 without an order.

**F9 notscheck.** The removed check did not show damage in this run.
- My reading, not measured: the copy server's end-of-recovery reset of unlogged relations reaches the lane's own `tu`
  files through the link, but the lane server keeps reading `tu`'s few pages from its shared buffers.
- A fixture that shows it would have to force `tu` out of the lane's shared buffers (for example by restarting the lane
  server) before the count.
- The check stays as built. F9 passes with it.

### capir and the bound (MEASURED, against the review's UNKNOWN)

- **capir's on-hold part takes 1676 ms with no bound** (`f6x-capironly-unbounded`, RHOLD_BOUND_MS=0, one run). The
  worker waited 1741 ms, the copy and WAL were ok, and the test passed 15/15.
- With the DECLARED 1000 ms bound, every capir run stops the on-hold part at about 1010 ms. The job goes WJ with "reset
  hold over bound", in F6 (LANES=1, 3 runs) and in the 2-lane run.
- capir fails its test from a 7000 ms hold and passes at 6000 ms, so 1676 ms is inside what the test tolerates.
- **The bound is the coordinator's (rule 10); I did not change it.** Measured here: toy holds 459-614 ms; rekey 527 ms
  (on-hold part) and 580 ms (wait); capir 1676 ms (on-hold part) and 1741 ms (wait).

### F7: the wait and the walls, before (84942cf) and after (3bf0318), in this container

The 84942cf runs from before the container restart are not comparable. 84942cf was run again in this container
(`f7-pin84942cf-*`), because the serial phase was slower here: rekey 485 s against 310 s before the restart, and capir
1056 s against 764 s. The "after" runs are the fd-cost runs on 3bf0318 (`scan/crosslane/fd/{capir-2lanes,rekey1}`).

| | capir, 2 lanes: 84942cf | capir: 3bf0318 | rekey 1/4, 2 lanes: 84942cf | rekey: 3bf0318 |
|---|---|---|---|---|
| R-to-rack wait, holds with a copy: p50 / max | 13872 / 14296 ms (2 holds) | **1061 / 1065 ms** (2 holds, stopped at the bound) | 4686 ms (1 hold) | **580 ms** (1 hold) |
| R-to-rack wait, the other holds: p50 / max | 3 / 5 ms (40) | 2 / 7 ms (40) | 2 ms (1) | 3 ms (1) |
| lane wall (the lanes phase) | 1003.6 s | 884.1 s | 435.3 s | 436.8 s |
| job wall | 2234.9 s | 1962.9 s | 1066.1 s | 1054.3 s |
| serial wall at 84942cf (its WJ phase, this container) | 1056.4 s | | 485.3 s | |
| lane wall / serial wall at 84942cf | 95.0% | 83.7% | 89.7% | 90.0% |
| job wall / serial wall at 84942cf | 211.6% | 185.8% | 219.7% | 217.2% |
| the job's outcome | WJ (teardown R10-2) | WJ (reset hold over bound; boundary of slice 2) | WJ (prelude DNS door) | WJ (prelude DNS door) |

- **The wait at the holds that copy falls by 92% on capir and by 88% on rekey.**
- capir's "after" wait is the bound's stop. Unbounded, it is 1741 ms (above), which would still be 87% below 13.9 s.
- Every job here goes WJ, so each job wall includes the serial WJ run. One run per cell.
- capir's lane wall falls by 119 s, more than its two holds' saving (about 26 s). The remainder is run-to-run variance in
  this container, which one run per cell cannot separate.
- rekey's lane wall is unchanged.

### The prelude WJ line in the fd and toy fixtures (the coordinator's question)

"openat path holds a newline or unit separator" comes from CPython, not from a test helper's own code. MEASURED with
strace:
- `/usr/local/bin/python3.13` (3.13.18, the build in the lane root) opens `"/usr/local/bin/python3.13\n._pth"` at
  startup;
- the distro's `/usr/bin/python3`, also 3.13.18, does not.

Any job process that starts that interpreter in the prelude gives this WJ. Examples: a globalSetup Python helper,
node-gyp or another build step, a Python git hook or CLI. The decided fix (DECISIONS ced57c4) is queued next.

## Newline paths and string framing (DECISIONS ced57c4; NF-1, main-eng-review-newline-framing-20261205.md)

Every result below is MEASURED in this container. The runs are in `scan/newline/` (`runs.txt`): the ced57c4 step on
388bbd4, and NF-1 in `nf1/` on **1e76c87**.

### Step 1, ced57c4: judge a joined path by its exact bytes (388bbd4)

**Fail-closed checks removed:**
- analyze_m.py: the exec name, the unix path and the path itself;
- boundary.py: the unix path.

`_badhold` and every truncated-path rule stay.

**Path-carrying line files, now encoded:**
- `hl.txt` and `sl.txt` (`run_m.sh` find): NUL-separated records;
- `N/order` (the runner's file order, written by the Vitest patch, which is Node): a JSON array;
- analyze_m.py and decide_m.py: every printed line escaped (`\\`, `\n`, `\x1f`). decide_m.py parses analyze_m.py's
  lines for the verdicts, so a raw path holding "\nF3 lane 2 ... -> PROVEN" could have forged a verdict there;
- lanelist.py: the process name escaped (`ps-*.txt`, the leftover scan).

**A sink not changed:** svcfp.py's `.items` and plain/canon lines carry relation names, not paths. A relation name
holding a newline would split its line there. It is named here and left as it is.

**The probe.** It found a false green, present at both the pin and 388bbd4 (`{pin,fix}-fx29`):
- lane 2's F1 stats names holding `"\nP <t> <ns> <pid> <pid> newstat ... \x1f/run/fenvix/m/end-F1"`, for pids 1 to
  65535, then reads F0's `/tmp/fx29/t`;
- analyze_m takes the forged end marker, so F1's read falls in the gap and is charged to F2;
- F1 comes out PROVEN.

ced57c4's rule (no matching enter record) had nothing to match, because the sensor prints no enter record. That led
to NF-1.

### Step 2, NF-1: every string framed by its byte count (1e76c87)

**The sensor** (`gen_sensor2.py`):
- every string field carries its exact byte count. That is the bytes str() prints: those before the first NUL, at most
  199. A loop over the field computes it in the probe;
- the formats:
  - `P ... <te> <n>\x1f<path>`;
  - `Q <t> <tid> <n>\x1f<path>`;
  - `K <t> <ns> <tid> <field> <i> <n>\x1f<piece>`;
  - `E <t> <ns> <pid> <n> <name>`;
  - `N <t> <ns> <pid> <sc> unix <n> <path> <port>`.

**The reader** (`tracefile.py` `_framed`, used when `framing.txt` sits beside the trace):
- it takes exactly n bytes, newlines and 0x1f included, then bpftrace's `..` on a full piece, then a newline;
- it rebuilds each record in the unframed format, so analyze_m.py and boundary.py are unchanged;
- the trace fails closed (the reason goes to `bad`, so the job is WJ) on any of these:
  - fewer bytes than the count;
  - bytes after the counted string;
  - a line that is not a record head (a blank line included);
  - a record of no known namespace;
  - `Lost` events;
  - anything but blank lines after `Z end`;
- a trace with no `framing.txt` keeps the Amendment 4 reader.

**Two of my own errors on the way.** Both gave void runs, which are removed (`runs.txt`):
- the unix count loop kept a literal `args.%s`, a sensor syntax error;
- connect's unix print kept `nsecs` instead of the saved enter time. Its R record then no longer paired, so a failed
  nscd lookup read as a door.

Check, MEASURED: the N prints of 1e76c87 equal those of 388bbd4 but for the count.

| fixture | must | 1e76c87 (NF-1) | before |
|---|---|---|---|
| fx29, the forged head | fail: F1 not PROVEN | **F1 UNPROVEN**: "F0 wrote /tmp/fx29/t (looked up as /tmp/fx29/t)"; F2 PROVEN; the 65535 forged names are path bytes (F1: 65936 lookups) | F1 PROVEN (pin and 388bbd4) |
| fx29k, the forged head across the first K-piece boundary (newline at byte 190) | fail | **F1 UNPROVEN**, as fx29; 65535 K pieces in the trace | (new) |
| MF1, lane 1 writes "/tmp/fx26/x\ny", lane 2 opens it | fail | **F1 UNPROVEN**: "F0 wrote /tmp/fx26/x\ny (looked up as /tmp/fx26/x\ny)" | same at 388bbd4 |
| MF2, lane 1 leaves "/tmp/fx27/x\ny" running | fail: the leftover seen | F0 leftover 1; later files "after a leaker (F0 left ... x\\ny ...)" | same at 388bbd4 |
| a count larger than the bytes present (fx29's trace cut inside a counted path) | fail closed | WJ: "framing: ... 23 bytes counted, fewer present (a cut trace)" | (new) |
| MP, python3.13 started in the prelude | pass | **lanes, every file PROVEN** | the pin: WJ, "prelude fail-closed: openat path holds a newline" |

- MF2's name shows as `x\\ny` in analyze_m's output: `ps-*.txt` holds it encoded, and the printed line encodes it again.
- The cut-trace output is `scan/newline/nf1/cut-trace.analyze_m.txt`.

**Not done here:**
- the Rust carrying of NF-1 (it is part of the build);
- the cost of the count loops in the sensor, which is not measured separately. The toy and port checks below are the
  regression check.

### Toy and port checks on 1e76c87

MEASURED, from /srv/nl at 1e76c87 (the files are `scan/newline/nf1/checks/check-*.txt` and `run-*.log`):

| Vitest | toy fixtures | port fixtures |
|---|---|---|
| 4.1.12 | 11/11 PASS | 7/7 PASS |
| 5.0.5 | 11/11 PASS | 7/7 PASS |
| 5.1.2 | 11/11 PASS | 7/7 PASS |
| 4.1.12, guard 26432 | 11/11 PASS | 7/7 PASS |

No check failed and nothing was rerun. 1e76c87 carries the pin's stages, the newline-path fix and NF-1. It does not
carry RH-A2, which was reverted until NF-1 was verified and is re-applied next.

## Reset hold, amendment 1 (RH-A1, RH-A2, RH-A3) and NF-2

The orders are new-brain 2e37584 (`main-eng-review-reset-hold-20261205.md`, "Amendment 1") and 1e77453
(`main-eng-review-newline-framing-20261205.md`, amendment 1). Every result below is MEASURED in this container. The runs
are in `scan/rhold/a1/` (`runs.txt`); variants are scratch copies in `/srv/rhs` (`mkvar.sh`).

### The commits

| commit | change |
|---|---|
| 00b34ef | RH-A2 re-applied |
| 9f5bfb2 | F11 instrumentation and fx30 |
| 4d8491a | NF-2 |
| a8afded | the `backup_label` whiteout |
| 78e92f0 | `backup_label`'s owner |
| e261299 | RH-A3, the bound |

RH-A2 had been reverted (4aee7fb) so that NF-1 would be verified alone.

**RH-A2.** On the hold, inside the same `pg_backup_start`/`pg_backup_stop` bracket, the copy takes only the lane data
directory's overlay upper layer `$D/du` into `$D/ru-<key>`:
- what is kept: whiteouts and opaque directories, by `cp -a`;
- unchanged: the same skip list and cp stderr rule;
- every skip-list directory is created and marked opaque (`trusted.overlay.opaque=y`). The job-start copy's WAL
  segments and slots therefore stay hidden; F4 checks it;
- the tablespace check and the WAL part read the merged view.

The copy server runs on an overlay: `lowerdir=$D/ru-<key>:<job-start copy>`, with its own upper layer, and is torn down
after svcfp.

**Two faults of mine, found by the first runs** (the runs they voided are removed):
- **ENXIO on `backup_label`.** The job-start copy is a pg_basebackup, so it has a `backup_label`. The lane server
  renames it at start, so the upper layer holds a whiteout for it. Writing the new `backup_label` into the copy then
  failed with ENXIO at every hold. The fix removes `backup_label` and `tablespace_map` first.
- **A root-owned `backup_label`.** It took its owner from the copy's `PG_VERSION`, which rekey's upper layer does not
  hold. The copy server then could not read it. The owner now comes from the merged view, and the chown fails closed.

**RH-A1.** The bound stays a net: a long hold goes WJ.

**RH-A3.** It applied, because capir is still over 1000 ms after RH-A2 (below). The bound is twice the largest on-hold
time measured across the scanned apps:
- capir 1567 ms under RH-A2 (1676 ms before);
- rekey 389 ms;
- toy at most 614 ms.

2 × 1567 = 3134, capped at **3000 ms** (`RB=${RHOLD_BOUND_MS:-3000}`, DECLARED).

### Fixtures

| fixture | must | MEASURED | |
|---|---|---|---|
| F1 identity, toy fx1 scan | plain and canon equal the full copy's | equal at all 4 holds | pass |
| F1 identity, rekey 1/4, 2 lanes | as above | equal at the paying hold (lane 1 F0) | pass |
| F3 fx22 | as today | slice 2 held, canon equal, f1 reads 1 row in lane 2 (the overlap OF0 writes it), as at 3bf0318 and 84942cf | pass |
| F4 nowal | as today | every copy server: "could not locate required checkpoint record"; both boundaries not held. The job-start WAL did not leak through the opaque `pg_wal` | pass |
| F10 fx24 scan (churn) | canon on the upper-only copy | 7 of 7 copies ok, vanished files (`cannot stat .../du/base/...`) accepted, canon at every hold | pass |
| F2 (b) latewal | must fail | F0's copy holds `(1,"from f0")`, written after the hold; F1-F3: copy servers fail (checkpoint record) | fails, as required |
| F11 fx30: a job-start table dropped and checkpointed in f0's first beforeEach (a whiteout in the lane's upper layer) | the file absent in the copy server's view | `F11 base/38941/42601 absent in the copy` (and in the lane), at both paying holds | pass |
| F11 must-fail: the copy drops every whiteout (variant `nowhiteout`) | the file shows | `F11 base/38942/42601 present in the copy` (absent in the lane) | fails, as required |
| F5 at the new bound + 500 ms (3500 ms injected) | WJ | on-hold part stopped at 3010-3015 ms, released at 3080-3098 ms, WJ "reset hold over bound" in lanes 1-3 | pass |

**F11's canon.** In fx30, slice 2's canon differs between lane and verification in both the base run and the
nowhiteout run (catalog rows, e.g. `pg_attrdef`). So "if the whiteout is dropped, the canon differs" is not shown by
this fixture. The view check shows what the whiteout does.

### What the hold copies, and how long it takes (MEASURED)

| | upper copy | lane upper | merged | on-hold part before RH-A2 | with RH-A2 | worker wait with RH-A2 |
|---|---|---|---|---|---|---|
| toy fx30 (2 lanes) | 55.5 MB | 71.9 MB | 72.0 MB | 459-614 ms | 552, 580 ms | |
| rekey 1/4, 2 lanes | 47.9 MB | 64.3 MB | 78.1 MB | 527 ms | **389 ms** | 451 ms |
| capir, capirTestClient alone, LANES=1, no bound | 155.5 MB | 171.9 MB | 172.0 MB | 1676 ms | **1567 ms** | 1631 ms |
| capir, LANES=1, at the new 3000 ms bound | 155.5 MB | | 171.9 MB | | 1519 ms | 1594 ms, no overbound, 15/15 |

**Why RH-A2 saves little on capir and the toy:** the lane's upper layer already holds almost all of the merged data
directory (capir 171.9 of 172.0 MB). The lane server rewrites nearly every relation file before the first hold, and
overlay copies a file up whole. On rekey it halves what is copied (47.9 of 78.1 MB) and the on-hold part falls by 26%.

### NF-2: svcfp's names

`svcfp.py` fails closed (`svcfp fail-closed: <why>`, exit 3) on:
- a database name, or any relation's schema or name in any database, that holds a byte from 0x01 to 0x1f or 0x7f;
- fp2.sh output holding such a byte inside a line.

fp2.sh's output is now split on `\n` only. `splitlines()` also splits on U+0085 and U+2028, which a name may hold.
decide_m.py turns the line into a named WJ reason.

| fixture | must | MEASURED (e261299) |
|---|---|---|
| MF3 fx31: f0's first beforeEach runs `CREATE TABLE "a<newline>item app public.t 0" (x int)` | WJ | WJ: "lane 1 rfp-F0.txt: svcfp fail-closed: a relation name in toy_test holds a control byte: 'public.a\nitem app public.t 0'". Lane 2's F1 and v2's F1 refuse too; slice 2's boundary fails |

### Toy and port checks on e261299 (RH-A2, RH-A3, NF-1, NF-2)

MEASURED, from /srv/fin at e261299 (the files are `scan/rhold/a1/checks/check-*.txt` and `run-*.log`):

| Vitest | toy fixtures | port fixtures |
|---|---|---|
| 4.1.12 | 11/11 PASS | 7/7 PASS |
| 5.0.5 | 11/11 PASS | 7/7 PASS |
| 5.1.2 | 11/11 PASS | 7/7 PASS |
| 4.1.12, guard 26432 | 11/11 PASS | 7/7 PASS |

No check failed and nothing was rerun.

**The pin candidate is e261299.** It carries:
- stages 1-2, O1 and the fd carry-over;
- the reset-hold fix, RH-A2 and RH-A3 (bound 3000 ms);
- the newline-path fix, NF-1 and NF-2.

It does not carry CL-A2 (109d287, next).

**Incidents during these runs.** Twelve orphaned `run_lane_m.sh p prelude` processes, from chains I had stopped, were
found alive and killed. They sat in their own pid, mount and net namespaces and touched no run reported here.

## CL-A2: a name relative to a dirfd, resolved through the fd map

The order is new-brain d6786df, `main-eng-review-cross-lane-rule-20261205.md`, "Amendment after yourtal's re-probe on
1e76c87", CL-A2. The fixtures came first (f4749e4; their dirfds closed in 60a70f4). The fix is 109d287 (code),
and the commit tested is **60a70f4**. Every result below is MEASURED in this container. The runs are in
`scan/crosslane/cla2/` (`pin-*` on the pin candidate e261299, `fix-*` on 60a70f4).

**The fix** (`analyze_m.py` `resolve()`). For the first path of a call whose name is relative, holds no `..`, and comes
with a dirfd that is not `AT_FDCWD`:
- each `('p', d)` in the dirfd's fd-map entry gives `('p', normpath(join(d, name)))`;
- an `('s', x)` entry keeps today's `('s', name)`;
- an `any` entry, or an unknown dirfd, gives `any`;
- the result is `any` when the directory or any of its ancestors was renamed (either name) or unlinked after the
  dirfd's open. Entries now carry their open time, and every successful rename, unlink and rmdir is recorded with its
  time. A move whose name resolved to no path makes every later dirfd resolution `any`;
- a dirfd with no lookup (an engine path) keeps today's suffix.

**Still a suffix:**
- the second path of renameat or linkat, because the sensor records only the first dirfd;
- names holding `..`.

The rule applies to lookups and writes alike.

**What the pin got wrong, MEASURED** (`pin-fx32`, the reason CL-F1 is red):
- the prelude's globalSetup, a lane-persistent process, made `/tmp/cl1/a.json`;
- F0's `unlinkat(dirfd, "a.json")` was recorded only as the suffix `a.json`;
- the store diff saw the file go, but M3c dropped it as "written by the lane, not by a file", because no per-file
  process had written that path;
- so the deletion was invisible.

With CL-A2, the unlinkat is F0's write of `/tmp/cl1/a.json`. That path then counts as the file's write, and the store
change is kept.

| fixture (2 lanes, CUTS=1) | must | pin e261299 | 60a70f4 |
|---|---|---|---|
| CL-F1, fx32 F1: F0 `unlinkat(dirfd of /tmp/cl1, "a.json")`; F1 (lane 2) lists `/tmp/cl1` | UNPROVEN, "F0 wrote /tmp/cl1/a.json" | **PROVEN (false green)** | UNPROVEN: "F0 wrote /tmp/cl1/a.json (looked up as /tmp/cl1)" |
| CL-F2, fx32 F2: `renameat(dirfd, "a.json", dirfd, "b.json")` in /tmp/cl2; F2 lists it | UNPROVEN | UNPROVEN by the store diff only ("F0 wrote /tmp/cl2/b.json") | UNPROVEN: "F0 wrote /tmp/cl2/a.json" and "/tmp/cl2/b.json" |
| CL-F2, fx32 F3: `openat(dirfd, "c.json", O_CREAT)` in /tmp/cl3; F3 lists it | UNPROVEN | UNPROVEN by the store diff ("F0 wrote /tmp/cl3/c.json") | UNPROVEN: "F0 wrote /tmp/cl3/c.json" |
| CL-F3, fx33: dirfd of /tmp/cl4, then `rename /tmp/cl4 /tmp/cl4b`, then `unlinkat(dirfd, "a.json")`; F1 (lane 2) looks up only /usr/bin/env | charged as any | PROVEN | UNPROVEN: "F0 wrote / (looked up as any-write)" |
| CL-F4, fx34 (yourtal's pattern): F0 makes /tmp/yt-XXXX, three files by absolute path, removes them by `unlinkat(dirfd, name)`; F1 (lane 2) looks up only relative names | not charged | UNPROVEN: "F0 wrote ftr-web.secret (looked up as lib)" ×3 (the suffix hits every relative lookup) | **PROVEN** |

- CL-F2 was not red at the pin: the store diff names b.json and c.json.
- **The fixture had to change once.** The first fx32 run left its helper's dirfds open. The fd carry-over keeps a dead
  process's last entries, so `/tmp/cl1-3` became lookups in every later lane-2 window. That masked CL-F1. The helpers
  now close their dirfds (60a70f4); the first run is removed.
- **A pin-fx32 leftover** (F3 "leftover 1"): the engine's own `sleep` was caught by the listing with no host pid (a race,
  fail-closed). The fix run's listing has it with its host pid, so it does not count there.

**Cost:** yourtal's lane-2 UNPROVEN on scan-b's next re-probe (ESTIMATED 29, the 83 less the 54). It is not measured
here.

### Toy and port checks on 60a70f4

MEASURED, from /srv/an6, a copy of 60a70f4. The files are `scan/crosslane/cla2/checks/check-*.txt` and `run-*.log`.
The script is `/srv/cla2.sh`, and the run list is `scan/crosslane/cla2/runs.txt`.

| Vitest | toy fixtures | port fixtures |
|---|---|---|
| 4.1.12 | 11/11 PASS | 7/7 PASS |
| 5.0.5 | 11/11 PASS | 7/7 PASS |
| 5.1.2 | 11/11 PASS | 7/7 PASS |
| 4.1.12, guard 26432 | 11/11 PASS | 7/7 PASS |

No check failed and nothing was rerun.

**Pin.** Code review round 1 (CR-M0) found false greens in the range `84942cf..109d28715`, which includes CL-A2. The pin
moves to the CR-M0 fix commit after round 2 and the regression set (CR-M0-11), not to 109d287 or 60a70f4. The
CL-A2 fixtures (fx32-fx34) are in the regression set.

## Code review round 1 of the M0 fixes (CR-M0-1 to CR-M0-8, probes CR-M0-P1 to P6)

Work order: new-brain main 4e1600b. The decisions are in `main-eng-review-m0-fixes-code-round-1-20261205.md`; the
review is `review-m0-fixes-code-round-1.md`. The range was `84942cf..109d28715`. The fix commit is **f4730b4** on
claude/m0-lanes. It holds every fix (D1-D8, P1-P6) and the corpus `harness/lanes/corpus/m0-review/`.

### Trees tested

All tests run from `harness/lanes/corpus/m0-review/` against a copy of a proto tree:

| name | tree | what it is |
|---|---|---|
| **109d287** | `/srv/crm0/before` | `git archive 109d28715`: the reviewed commit |
| **D1-D8** | `/srv/crm0/after` | the fix tree with D1-D8 only; the "before" of P4, P5 and P6 |
| **pre-P1-P3** | `/srv/crm0/prep123` | D1-D8 and P4-P6, without the P1-P3 fixes; the "before" of the live probes |
| **fix** | `/srv/crm0/final` | the tree of f4730b4 (`diff -r` against the commit's proto: no difference) |

On trees before P4, the synthetic traces are written without the format line (`TRACE_NOFMT=1`), because those trees
read `framing.txt` instead.

### The reviewer's tests and procfd_dir (CR-M0-9), MEASURED

Commands:
- `TRACE_NOFMT=1 python3 test_analyze.py <109d287 proto>` > `before-analyze.txt`
- `python3 test_analyze.py <fix proto>` > `after-analyze.txt`
- `test_decide.py <proto> runs/<tree>/arrow_in_reason` > `before-decide.txt` / `after-decide.txt`

The pass bar is F1 UNPROVEN, or the job WJ (F1 PROVEN only for sanity_miss).

| test | defect | 109d287 | fix |
|---|---|---|---|
| sanity_hit (direct read) | sanity | pass | pass |
| sanity_miss (unrelated read, must be PROVEN) | sanity | pass | pass |
| carry_sanity (fx25 carry-over) | sanity | pass | pass |
| dup2_same_fd | reviewer, safe | pass | pass |
| dup2_same_fd_control | control | pass | pass |
| devfd_dir | D2 | **FAIL** (PROVEN) | pass |
| procfd_dir (`/proc/self/fd/7/out/a.json`, added) | D2 confirm | pass (P3 PROCMAGIC fail-closed) | pass |
| path2_newdirfd | D3 | **FAIL** | pass |
| dirfd_overlap | D4 | **FAIL** | pass |
| leak_comm_host | D6 | **FAIL** | pass |
| leak_comm_control | control | pass | pass |
| dirfd_dotdot_mid | D7 | **FAIL** | pass |
| dirfd_dotdot_control | control | pass | pass |
| arrow_in_reason (analyze) | D8 | pass | pass |
| test_decide (arrow_in_reason through decide_m) | D8 | **FAIL**: F1 PROVEN, next none | pass: F1 UNPROVEN, next wj |

Exit codes: test_analyze 1 at 109d287, 0 on the fix. test_decide 1 at 109d287, 0 on the fix.

### D1 and D5 against PostgreSQL 16, MEASURED

Setup: a scratch `postgres:16-alpine` container (`crm0-pg`) on 127.0.0.1:25999 (trust, user app). Run with
`bash live_d1_d5.sh <proto> live/<tree>`. svcfp.py and boundary.py come from the tree under test.

| test | 109d287 | fix |
|---|---|---|
| D1: unlogged relation `"my tbl"` (a space in its name) after the job start; `boundary.judge` of the lane fingerprint | **FAIL**: line `unlogged app public.my tbl`, held = True | pass: line `unlogged app public.my\x20tbl`, held = False, why = `unlogged app public.my\\x20tbl` |
| D5: a relation in app5 named `v<U+2028>item app5 pt q`; svcfp at the job start, the lane and the verification | **FAIL**: svcfp exit 1, a Python traceback (`ValueError` in its pg_class parse, after `plain app5`), no fail-closed line; held = True | pass: svcfp exit 3, stdout `svcfp fail-closed: a relation name in app5 holds a control byte: ...`; held = False (not whole) |

D1's tables are dropped before D5, so the D5 fingerprints hold no unlogged line (checked: 0 lines on both trees).

The stored-file versions (`t1/test_o1_space.py`, `t5/test_svcfp_crash.py <proto>`, in `stored-<tree>.txt`) exit 1 at
109d287 and 0 on the fix. **Note:** on the fix they pass for a different reason. The stored fingerprints come from the old
svcfp, which has no `dbs` line, so CR-M0-5.4's wholeness check refuses them. The live runs above are the real test.

### Probes P1-P6, MEASURED

P1 to P5 were each written as a fixture first and run on the tree before its fix. Each one failed, so every written
fix was applied (no new review). P6 was applied directly, as decided. Its fixture fails in the mixed configuration
(lane `on`, copy `off`) and holds with the fix.

| probe | fixture | before its fix | fix applied | fix |
|---|---|---|---|---|
| P1 | `probes/test_p123.py <proto> old` or `new`, P1a (the F8 shape through clone3, cl_args on a cold file mapping) and P1b (the F9d shape, openat2's how on a cold mapping), with each sensor's MEASURED records | **FAIL**: F1 PROVEN, both cases, on 109d287 and pre-P1-P3 | KNOWN only on a read shown to succeed (below) | pass: F1 UNPROVEN, "F0 wrote /tmp/x (looked up as any)" |
| P2 | `test_p123.py` P2: a seccomp user-notification supervisor puts /tmp/x on the file's fd by `NOTIF_ADDFD` with SETFD (live: fx35 f04, `toy/fdtool/secsup.c`) | **FAIL**: F1 PROVEN | `seccomp` is a door; ioctl `SECCOMP_IOCTL_NOTIF_ADDFD` (0x40182103) is a door | pass: F1 UNPROVEN, "door: seccomp" |
| P3 | `test_p123.py` P3, and live fx36 (no lane-persistent helper): a static i386 image (`toy/fdtool/rd32`) reads /tmp/x through int 0x80 | **FAIL**: F1 PROVEN; live fx36: F2 PROVEN, job "lanes (no WJ trigger)": a live false green (`scan/crm0/fx36-before`) | `D exec-elf32` at exec when `curtask->mm->task_size <= 0xffffffff`; job WJ | pass: job WJ, "exec of a 32-bit image (CR-M0-P3 ...)"; live fx36: F2 UNPROVEN "door: exec-elf32", job WJ; the control F3 PROVEN (`scan/crm0/fx36-after`) |
| P4 | `probes/p4.sh <proto>`: the stored fx29 run without framing.txt | **FAIL** at 109d287 and D1-D8: F1 PROVEN (the forged head is read as records) | the sensor's first line `FENVIX-TRACE nf1`; the reader chooses by it; framing.txt no longer written or read | pass: no format line gives WJ, `trace format line missing or unknown`, and every file UNPROVEN; with the line, F1 UNPROVEN |
| P5 | `probes/test_p5.py <proto>`: F0 (cwd unknown) renames `sub` to `sub2` (charged as suffixes); the lane main wrote `/tmp/p5/sub2/d/a.json` in the prelude; F1 (lane 2) reads it | **FAIL** at 109d287 and D1-D8: F1 PROVEN (M3c drops the only evidence) | a snapshot change is never dropped in a window whose per-file writes hold an `s` or `any` entry | pass: F1 UNPROVEN, "F0 wrote /tmp/p5/sub2/d/a.json"; the control (absolute rename) is UNPROVEN on every tree |
| P6 | `probes/p6.sh <proto> LANE COPY`: the real `rhold_copy.sh` on an upper layer after a chmod of a 256 KiB relation file; the copy server's view against the merged view (F1 identity) | lane `metacopy=on`, copy `off`: **identity not held** (the relation file is EPERM in the copy view: the upper copy holds a metacopy-only file); `on`/`on`: held | applied directly: `metacopy=off` on both overlay mounts (`run_lane_m.sh:93`, `:125`) | `off`/`off`: held (the chmod copies up all 256 KiB) |

P6 notes:
- This kernel's default is `metacopy=N`. `CONFIG_OVERLAY_FS_METACOPY` is not set; the `metacopy=on` option works.
- So 109d287's mounts, which name no option, ran `off`/`off` here (MEASURED by the module parameter).
- The fix makes that independent of the kernel default.

**Why P1 and P2 are shown at the analyzer level.** The live fixture fx35 (`toy/mk.py`, run as `scan/crm0/fx35-before`
and `fx35-after`) cannot tell them apart, MEASURED:
- Its lane-persistent helpers (fdsrv, as in fx20, and secsup) hold /tmp/x from the prelude. The fd carry-over charges
  /tmp/x to every lane-2 window, so every lane-2 file is UNPROVEN "F0 wrote /tmp/x (looked up as /tmp/x)", the F5b
  control included, on both trees.
- fdsrv did not bind its socket in lane 2 (both connects ENOENT; its stderr is discarded), so f03 (P1b) was red and the
  job WJ on both trees.

Any way to bring a lane-1 file into a lane-2 process without a recorded lookup runs into another layer:
- a held fd: the carry-over;
- an open by a lane-persistent process after its pre hold: FP-1a;
- a socket to a process that is not the lane's own: the R9-1 door.

So in this engine P1 and P2 are depth, not a reachable false green (ESTIMATED: these are the transports I know). The
fixes are still applied, as decided.

The analyzer-level fixtures run synthetic traces holding exactly the records each sensor prints for the real programs.
Both sensors were MEASURED on this container's mount namespace; the records are below:
- `p123-109d287-old.txt` and `p123-prep-old.txt`: 4 of 4 FAIL;
- `p123-fix-new.txt`: 4 of 4 pass;
- `p123-fix-old.txt`: the fix analyzer on the old records gives 4 of 4 FAIL, so the sensor change is what closes them.

fx35 on the fix tree shows the new records in a real lane:
- F4 carries `door: seccomp` and `door: ioctl-seccomp-addfd`;
- F5 carries `door: exec-elf32`;
- the job goes WJ with "exec of a 32-bit image (CR-M0-P3: its ia32 system calls are not recorded): F5 (lane 2, pid 5191)".

**Sensor checks of P1-P3, MEASURED.** The new sensor2.bt ran on this shell's mount namespace while the probe helpers ran
outside the lanes:
- P1a: the cold-page clone3 gives `F ... 0` (the flags unknown). The pre-P1-P3 sensor, run the same way, gives
  `F ... 8000000000000000`: known, CLONE_FILES missed.
  A bpftrace check showed the cause: the flags read as 0 at syscall enter, and as 0x400 at exit, after the kernel's copy.
- P1b: openat2 of /tmp/own9m gives flags `-1` (unknown). The old sensor gives `0`: O_CLOEXEC and O_CREAT missed.
- P2: `D ... seccomp` and `D ... ioctl-seccomp-addfd` are recorded. The old sensor records neither.
- P3: `D ... exec-elf32` is recorded. The i386 image's task_size is `ffffe000`. The old sensor records nothing for rd32's open.

### RH-E2: the engine's own after-part was listed as a leaker (in this commit, by the coordinator's order)

On capir's re-probe on e261299 (scan-c 75ce06764, `scan-out/capir-pe26/ps-F1-lane1.txt`), every file was UNPROVEN
with "after a leaker (F1 left 1995 1705 pg_isready host=?)". The two processes:
- 1705 is the bash of the background `snapfp_after`, a subshell of the lane init;
- 1995 is its readiness loop's `pg_isready`.

Fix (`run_lane_m.sh`):
- Both after-parts write `$BASHPID` into `$S/hookpids` as their first action, so lanelist.py's existing
  `under(pid, hooks)` leaves them and their descendants out:
  - the background one (lane mode) writes it before it waits on the queue lock, because a bash blocked in flock would
    be listed too;
  - the synchronous one (fresh mode) now runs in a subshell, so the pid it writes is its own, never the lane runner's.
- The lane-end `kill -INT` reads only the first line of hookpids (the database and proxy). The after-parts have ended by
  then (finding 4), and a reused pid must not be signalled.

Test: `rhe2/test_rhe2.py <proto>`. It runs the real lanelist.py on a synthetic /proc in a fresh pid namespace, so every
host= is `?`. A leak follows CR-M0-6's rule. Results, MEASURED:

| fixture | must | result |
|---|---|---|
| RH-E2a: capir's ps shape, hookpids `PG PROXY` and `1705` (the fix) | no leak | no leak (nothing listed) |
| RH-E2a-old: the same, hookpids without 1705 (e261299) | leak (the false red) | leak: 1705 bash, the copy server's postgres, 1995 pg_isready, all host=? |
| RH-E2b: capir's shape plus a per-file node reparented to the lane init | leak | leak: `2100 1 node host=?` |
| RH-E2c: a per-file child of the lane init beside the after-part | leak | leak: `2200 1 sh host=?` |

**The engine's side, MEASURED:** the shell pattern `( echo $BASHPID >> f; exec 9> lock; flock 9; ... ) &` writes the pid
that `$!` names (24291 = 24291). The synchronous subshell writes its own pid (24293), not the main's (24286).

**In a real lane, MEASURED** (fx35, `scan/crm0/fx35-<tree>/rec/<lane>/hookpids` and `ps-*.txt`):

| tree | hookpids, lane 1 / lane 2 | after-part processes listed |
|---|---|---|
| pre-RH-E2 (prep123) | `241 442` / `241 449` | yes: `840 1 bash`, its copy server (`860 840 postgres` and children) and `871 840 sleep`, in ps-F0 and ps-F1 of lane 1 |
| fix | `246 457`, `848` / `246 463`, `888` | none, in any ps file of either lane |

In this run the listed after-part had known host pids, so it counted as no per-file leftover. In capir's run its
`pg_isready` had host=? and charged every file.

### What each fix is, in the code

- **D1** (`boundary.py`, `svcfp.py`): any line whose first token is `unlogged` or `temp` makes the boundary not held, whatever
  its field count. The reason is the line, escaped. svcfp prints rel with `unicode_escape`, space as `\x20`.
- **D2** (`analyze_m.py` resolve): `/dev/(fd/N|stdin|stdout|stderr)(/.*)?` resolves through the fd map, plus the literal
  path. An unknown fd gives any.
- **D3** (`gen_sensor2.py`, `analyze_m.py`): the Q record carries newdfd for renameat, renameat2, linkat and symlinkat, and
  execveat's dirfd is its fd field. The second path resolves with it; a Q without the field gives any for a relative
  second path of these four calls.
- **D4**: `fd_touch` before `fd_get` in resolve.
- **D5**:
  1. svcfp's body is wrapped: any exception prints `svcfp fail-closed: <escaped>` and exits 3.
  2. U+0085, U+2028 and U+2029 are refused too.
  3. Every reader splits on `\n` only.
  4. svcfp prints `dbs <n>` first, and the judge requires exactly one canon line per database on each side.
- **D6**: `_perfile_left` reads `' host=(\d+|\?)$'`; a `?` or no match is a leak. lanelist escapes `=` as `\x3d`.
- **D7**: a `..` component with a dirfd, or with an unknown cwd, gives any.
- **D8** (`decide_m.py`): the verdict comes from `g['verdict']`, and the reason from the anchored regex. A missing,
  unmatched or disagreeing line gives UNPROVEN, "decide: verdict line mismatch".
- **P1** (`gen_sensor2.py`): a failed user read gives zeros, so:
  - clone3's KNOWN bit is set only when flags read non-zero, or exit_signal (offset 32, same page) read non-zero; else
    the flags are 0 (unknown: both fd tables unknown).
  - openat2's flags are kept only when flags read non-zero, or mode or resolve did (the 24 bytes on one page); else all
    bits set. analyze_m then reads the open as a write and sets the fd entry unknown.
  - The clone exit probes now delete the entry unconditionally.
- **P2**: `seccomp` is in DOORS, plus a D probe on ioctl cmd 0x40182103.
- **P3**: the exec-elf32 D probe; analyze_m adds a job WJ reason, "exec of a 32-bit image (CR-M0-P3: its ia32 system
  calls are not recorded)".
- **P4**: `BEGIN { printf("FENVIX-TRACE nf1\n"); }`; `tracefile._source` reads the first line, frames past it, and fails
  closed otherwise.
- **P5**: `wild = any(k in ('s','any') for k, v in wr[f])`; M3c drops a lane-written path only when not wild.
- **P6**: `metacopy=off` on both mounts.

**Corpus mklanes.py:** it now writes the sensor's format line (`TRACE_NOFMT=1` leaves it out for trees before P4). That is
the one change to the reviewer's harness. The tests themselves are unchanged, and procfd_dir is added.

### Toy and port checks on the fix tree

MEASURED, from /srv/crm0/final (the same tree as f4730b4: `diff -r` shows no difference). The files are
`scan/crm0/checks/check-*.txt` and `run-*.log`; the script is `/srv/crm0go.sh`, and the run list is `scan/crm0/runs.txt`.

| Vitest | toy fixtures | port fixtures |
|---|---|---|
| 4.1.12 | 11/11 PASS | 7/7 PASS |
| 5.0.5 | 11/11 PASS | 7/7 PASS |
| 5.1.2 | 11/11 PASS | 7/7 PASS |
| 4.1.12, guard 26432 | 11/11 PASS | 7/7 PASS |

No check failed and nothing was rerun. The run order was: fx35 on both trees, then these checks, then fx36 on both trees.
The fx36 runs were added because fx35 could not tell P3 apart (the carry-over).

### Costs

- P5 can add UNPROVEN in windows that hold suffix writes. Its effect on S is UNKNOWN until the next rekey and capir
  exams.
- P1 makes an all-zero clone3 or openat2 argument unknown (ESTIMATED rare: a clone3 always sets exit_signal or flags).
- P3 is WJ only on a 32-bit exec. None ran on the toy, rekey or capir paths (ESTIMATED; the checks above run them).

### Re-running

`harness/lanes/corpus/m0-review/README.md` lists every test's command and its pass condition (CR-M0-9, the regression
set of CR-M0-11). Every "fix" result in this section was re-run once on the final tree just before the commit; the
results were the same.

### Not done here

- **RH-E3** (the record of no known namespace, pid 22793, mount ns 4026531832) is next, after this commit, by the
  coordinator's order.
- **The P3 cost on the suites** is ESTIMATED zero. The toy checks above ran no 32-bit image.
- **The effect of P5 on S** is UNKNOWN until the next rekey and capir runs.

## RH-E3: the record of no known namespace on capir's re-probe (probe)

The record, as scan-c's analyze_m.txt prints it (`scan-out/capir-pe26`, scan-c 75ce06764):
`P 636437740811 4026531832 22793 22793 openat -100 0 3 7f202aaf75b0 836238386315 0`, "(and 1 more)".

**Access.** scan-c's trace (`/srv/tri/pe26/` on its machine) is not in this container, and neither branch holds it. So
the program behind pid 22793 is not found here (UNKNOWN).

**What the record itself shows, MEASURED from its fields:**
- **The 200 s gap.** The enter time is 636.44 s and the exit time 836.24 s (boot clock): one openat that took 199.8 s, inside
  the 697 s lanes phase.
- **The empty path.** The path is 0 bytes long. At exit, the sensor reads `@a0[tid]` (a pointer saved at enter) in the
  current task's memory.
- **The fields.** dfd -100 and flags 0 come from the enter's maps; ret 3 and the namespace come from the task at exit.
- **The namespace.** 4026531832 is this machine's initial mount namespace (the host's). The enter probe only fires for the
  lanes' namespaces, but the exit probes test only `@t[tid]` (sensor2.bt, every `sys_exit_*` P probe), not the namespace.

**Reading (ESTIMATED, not confirmed without the trace).** This is the shape of a stale map entry. A lane thread's enter
set `@t[tid]` and its exit never matched it. About 200 s later a host task with the same tid ran openat; the exit probe
took the stale entry and printed the host task's return with the old thread's enter fields.

If that is right:
- 22793 is not the engine's own process. Leaving it out by pid would hide the real fault.
- The fault is in the sensor: a lane thread's lookup (the openat with no exit) was never recorded. Today it surfaces
  only by luck, because the tid was reused outside the lanes. Inside a lane it would be printed as a lookup of the wrong
  path.
- The trigger stays (fail-closed), as decided. No exclusion is added.

**What would confirm it.** On scan-c's machine, the records of tid 22793 in both traces of the run, and the "1 more" record:
`zcat rec/trace.out.gz rec/trace-p.out.gz | grep -a -E '^[A-Z] [0-9]+ [0-9]+ 22793 |^F [0-9]+ [0-9]+ [0-9]+ 22793 '`.
The stale-entry reading predicts the following:
- a lane-namespace record of thread 22793 before t=636437740811, or its fork in trace-p.out (a thread born in the prelude);
- no lane-namespace P record of it at or after that time.
scan-c reports no exec or fork of 22793 in the trace; I do not know whether trace-p.out was searched.

**The sensor change I propose for the next run (instead of comm on every P record).** At enter, save the task's tgid
and namespace with `@t`. At exit, if the tgid or namespace differs, print a separate record naming the enter's pid,
tid, namespace and syscall, so the analysis can treat it as that window's unknown lookup: `any`, UNPROVEN, or WJ outside a
window.
- It names the lane thread that lost its record, whatever program reused the tid.
- It costs nothing on ordinary records.
- It needs one new record type in tracefile.py and analyze_m.py.

Comm on every P record is a counted string on millions of records, and it would name only the host task that reused
the tid.

**Waiting on** the coordinator's choice: (a) scan-c runs the grep above; (b) I build the stale-entry record; or both.
Until then RH-E3 has no code change, and the next item (e1) proceeds.

## Code review round 2: CR-M0-12 and CR-M0-13 (fix 7eedd82)

**CR-M0-12, in `analyze_m.resolve()`.** Every change fails closed:
- leading slashes collapse;
- `/dev/fd/N` with a `..` in the remainder gives any, and so does a `..` that lands in `/dev/fd`;
- `fd_touch` comes before `fd_get` in the `/dev/fd` branch, and `t`/`te` pass through the cwd recursion;
- a dirfd join that names `/dev/fd|stdin|stdout|stderr` gives any.

MEASURED with `python3 corpus/m0-review/test_variants.py <proto>` (the reviewer's test; only its import path changed):

| variant | f4730b4 | 7eedd82 |
|---|---|---|
| R2-1 devfd_dotdot_symlink | FAIL (PROVEN) | pass |
| R2-2 devfd_overlap | FAIL | pass |
| R2-3 devfd_via_dev_dirfd | FAIL | pass |
| R2-4 devfd_dslash | FAIL | pass |
| 6 controls | pass | pass (unchanged) |

**CR-M0-13.** The corpus no longer touches /srv:
- `p4.sh` takes `e3prep.sh` from `scan/findings/e3/`;
- work directories are arguments, or temporary.

The reviewer's round-2 files are in `corpus/m0-review/round2/`, and the variants run on the corpus mklanes, which writes
the format line by default.

**The whole corpus on 7eedd82, MEASURED** (`round2/corpus-fix.txt`):
- test_analyze 14/14, test_decide, test_variants 10/10;
- t1, t5, p123 new, p4, p5, p6 (off/off), rhe2 and rhe5 test_x: all pass.

d50ed20 restores a round-1 output folder that a cleanup deleted in 7eedd82. It touches no code.

**Already on the branch, not part of this fix:** 6847bce (e1 steps 1-3 and RH-E5) went in before the round-2 order
arrived. Its report follows the CR-M0-14 probe.

## CR-M0-14: fx36 with i80 (the probe), MEASURED

**Fixture fx37** is fx36 with `toy/fdtool/i80` in place of rd32. i80 is the reviewer's i80.c reading /tmp/x: a 64-bit
image whose open and read are ia32 calls through int 0x80. Run: `APP=toy TOYV=4.1.12 TOYFIX=fx37 NOWJ=1 C1=1 CUTS=2
ARM=perfile bash proto_m.sh OUT 2`. Outputs: `scan/crm0r2/fx37-{before,after}`.

| tree | F2 (i80 reads lane 1's /tmp/x) | F3 (control) | job |
|---|---|---|---|
| 7eedd82 (the pin) | **PROVEN: a false green** | PROVEN | lanes |
| with the door | UNPROVEN, "door: compat-syscall" | PROVEN | WJ, "ia32 system calls (CR-M0-P3, CR-M0-14 ...): compat-syscall F2" |

**Why, MEASURED outside the lanes with i80:**
- No `syscalls:*` record shows i80's int 0x80 calls: no record of /tmp/x.
- `raw_syscalls:sys_enter` does fire for them, with `curtask->thread_info.status & 2` (TS_COMPAT) set: the open
  (`id 5`, `a0 0x10000000`) showed status 2, and every native call showed 0.
- kprobes and fentry cannot be used on this machine (no `kprobe_events`; "kfunc not available").

**The door, as P3's:** `tracepoint:raw_syscalls:sys_enter` with TS_COMPAT set, in a lane namespace, prints `D ...
compat-syscall` once per thread. analyze_m treats it like exec-elf32: the file is UNPROVEN and the job is WJ.

**Cost:** the door is a probe on every system call of the machine; its predicate tests the TS_COMPAT bit first. The
lane-time cost is UNKNOWN until the next toy, port and app runs, which carry it.

**Commits:**
- 77ebe32: the fixture and the door;
- 64f9ddc: sensor2.bt regenerated, and the before run;
- the after run and this report: this commit.

Next, as ordered: e1 with RH-E5 (6847bce), now rebased in content on the pin, with its toy and port checks.

## e1 (steps 1-3) and RH-E5, on the pin's line (6847bce, 1a12433, ffab8da)

Work order: new-brain `specs/20261205-e1-readset.md`; RH-E5 is from new-brain eeb8491. Python in proto, as the
coordinator confirmed.

**e1 tests** (`proto/fixtures/e1/e1test.py PROTO fx/...`: 33 fixtures, 46 cases with variants), MEASURED:

| rule | must-fail (41) | must-pass (MP1-MP5) | false greens |
|---|---|---|---|
| relation-level, before e1 (`baseline-relation-level.txt`) | 41 fail their cut | 0 of 5 cleared | 0 |
| e1 (`readset_e1.py`) | 41 fail their cut, each for its own rule | 5 of 5 cleared | 0 |

**Two differences from the plan, for the coordinator:**
- **MP5 and R2-14's FK line.** Read literally, R2-14's FK line fails MP5: scan-b's rl5 fixture run did too
  (`MP5: FAIL | READS ['applications']`). MP5 holds here because the line is not applied while the same backend has
  set `session_replication_role = replica`; rekey's `DO $delete$` sets it, and no FK check fires in that mode.
  `E1_STRICT_R214=1` restores the literal line, and MP5 then fails.
- **User functions.** A user function called by a top-level statement READS everything (R2-4). It is not judged by its
  nested statements, as R2-13 allows: this is stricter.

**Limits:**
- e1 judges a cut over one job database; more than one is doubt, so capir's six databases go to the serial path.
- psycopg2 is used when installed, else psql (slower).

**RH-E5, MEASURED** (`proto/fixtures/rhe5`):
- **Root cause.** The coordinator's FIFO + SIGKILL fixture does not leave a stale entry (the exit tracepoint fires
  with -512). A thread's execve does: de_thread gives it the leader's pid, its exit fires under that pid, and the
  entry under its own tid is left behind.
- **live.sh**, the de_thread version plus tid reuse through ns_last_pid: before the fix, a P record in the host
  namespace with an empty path, dfd -100 and flags 0 (capir's shape). After the fix: `X ... execve 4026531832 ...
  newfstatat`, and no host-namespace record.
- **test_x.py:** an X record in a window makes the file UNPROVEN, and one in the prelude sends the job WJ; the control
  stays PROVEN.

**Toy and port checks on 1a12433** (`scan/e1/checks`), MEASURED: 11/11 and 7/7 on Vitest 4.1.12, 5.0.5 and 5.1.2, and
on guard 26432.

**CR-M0-14 door, lane-time cost, MEASURED.** Toy fx6 with 3 lanes, 3 alternating pairs; the trees are identical but
for the door's probe (`scan/e1/door/cost.txt`):
- lanes phase with the door: 67426, 69509, 69288 ms (mean 68741);
- without it: 67854, 68057, 69715 ms (mean 68542);
- difference +199 ms (+0.3%), inside the run-to-run spread.

**e1 in a real lane** (toy fx6 with `E1=1`, `scan/e1/fx6-e1b`):
- slice 2 is held by e1;
- slice 3 fails I1 through e1 ("reads items carried from the cut(s) 2 ... no conjunct excludes every differing row");
- the decision is the same as the relation-level rule's (`fx6-noe1`).

The first E1 run found the verification lanes dumped nothing. That failed closed (serial path); ffab8da fixes it.

Step 4, the rekey 1/4 measure and the identity check: the next section.


## e1 step 4, the rekey 1/4 measure, the E1-unset identity (b4ce94a, c96b91f, 798aea2)

**Step 4 on the toy, MEASURED** (fx38; `$ APP=toy TOYV=4.1.12 TOYFIX=fx38 E1=1 bash scan_app.sh 1/1 OUT`; `scan/e1/brows/fx38`):
- cut 2: e1 READS public.x, writer F0 found, replay lane f2b, pass 2 held;
- cut 3: e1 CLEARED.
- S stays 1, because the replay (0.7 s) is longer than the slice it opens (0.4 s). scan.json now says so (`replay_refused`).

**rekey 1/4 with E1=1, MEASURED** (`$ APP=rekey E1=1 bash scan_app.sh 1/4 OUT`, tree 63ef9cb; `scan/e1/rekey/e1scan`). 110 cuts.

| | provable cuts | S | longest |
|---|---|---|---|
| base (relation-level), this run | 0 | 1 | 783.3 s |
| e1 alone | 2 (109, 110) | 1 | 783.3 s |
| e1 with b-rows | 2 | 1 | 783.3 s |
| scan-b RL4 (iii), b-rows | 25 | 3 | 286.0 s |
| scan-b RL5 (iii) strict | 29 | 3 | 335.2 s |

Why the cuts fail (pass 1):
- 53 cuts: the reset block is `DO $truncate$`, and its line 27 is `TRUNCATE ... RESTART IDENTITY CASCADE`. Under R2-18 strict, a utility site that ran makes the block read everything. MP5 was built from the older `DO $delete$`, so the fixtures missed this.
- 52 cuts: service bytes since the file start differ. e1 does not judge this.
- 3 cuts: other reasons.

b-rows:
- 13 cuts were admitted and replayed; pass 2 held 0 of them (10 on the same DO block, 3 on bytes);
- 41 were not admitted: `security_events` has fresh-only rows, and a replay only adds rows.

**Question for the coordinator:** should a TRUNCATE utility site count as a WRITE to the tables it names (and their CASCADE closure), not as reading everything? With strict R2-18, e1 gives rekey nothing.

**Every test, lane vs serial, MEASURED:**
- The serial lane has 29 tests that differ from the configured serial: analytics-cache 6, webhook-endpoint-isolation 7, redis-stalled 5 skipped, ssrf-guard 1. The no-E1 run `findings/e1-rekey1` shows the same 29 across its lanes. They are not from E1.
- The fresh lanes keep no per-test results.

**Costs, MEASURED:**
- e1 pass 1: 826 s;
- candidates: 2 s (36+ min before c96b91f: dump reads were quadratic);
- replay lanes: 4855 s;
- e1 pass 2: 152 s;
- dump per hold: median 277 ms, max 391 ms (213 dumps); serial lane 31.5 s over 109 holds;
- log size: the serial lane's jsonlog is 653 MB; 16 lane logs total 5.9 GB (`bigfiles.txt`).

Nested-logging time per hold, ESTIMATED: per-file time is 783.3 s here against 774.9 s in the no-E1 scan (`scan/rekey/scan-1.json`, another day). That is +8 s (+1%), inside run noise; no paired measure.

**Not as planned (`scan/e1/rekey/INTERVENTION.txt`):**
- The disk allowance ran out twice. The first run is kept as `e1scan-diskfull`.
- In the run used, the analysis rec copy filled the disk, so `analyze_m.txt` and `decision.txt` are empty and rec stops at f85b. The e1 outputs are complete.
- `run_m.sh` now keeps a lane log's size, not the log (798aea2).
- The store was fstrimmed during the run.
- The candidates step was rerun in place with the c96b91f fix.

**E1 unset = the pin, rekey 1/4, MEASURED** (`$ APP=rekey bash proto_m.sh OUT 2`; idA = tree 63ef9cb, idB = pin 1a12433; `scan/e1/rekey/idA`, `idB`):
- same job decision and causes: JOB -> WJ (prelude DNS door, teardown door 6379, the same runner exits);
- same boundary verdict: slice 2 not held, lane 2 did not reach F32's hold.
- Per-file verdicts are not cmp-identical: 57 vs 55 PROVEN of 112, with 10 lane-2 files flipping in both directions. Every flip is the same door (`connect job-start port 6379` plus a loopback port).
- Pre-e1 runs of the same tree vary in the same way: 43, 41, 43, 46 PROVEN of 111 (`findings/e1-rekey1`, `e2-buf-*`).
- On the toy, E1 unset was identical (fx6, fx1: earlier section).


## CL-A3, CL-A4, CL-F5 to CL-F8, the R2-22 fixture (4a051e3, e9990f8, f048d80)

Order: new-brain main 830b216, `main-eng-review-cross-lane-rule-20261205.md` ("Amendment after rekey 1/4's E1-unset
identity runs", "CL-A3 corrected after M0's socket-table read"). All results MEASURED; outputs under `scan/cla3`.

**CL-F8 (reading only; idA, idB at bb1c69b; `scan/e1/rekey/clf8.txt`): no.**
- Against WJ and against the configured serial, 18 tests differ in both runs, in three files:
  - F8 webhook-endpoint-isolation: 7 failed;
  - F67 analytics-cache: 6 failed;
  - F76 redis-stalled: 5 skipped.
- All three files are UNPROVEN in idA, in idB and on the pin.
- ssrf-guard does not differ in these runs. (The 29 came from the e1 scan's serial lane, which has no per-file verdicts.)

**CL-F5 and CL-F6 (toy fx39, fx40, tests first in 4a051e3; `$ APP=toy TOYV=4.1.12 TOYFIX=fx39 NOWJ=1 C1=1 CUTS=2 ARM=perfile bash proto_m.sh OUT 2`).**
- **Setup.** The per-file arm needs one fresh worker per file (`--isolate`), so the socket is kept by a helper process
  started in the prelude (`toy/fdtool/kv.py`): f02 makes it connect, and f03 asks it to read over the kept socket.

| fixture | pin 1a12433 | CL-A3 (e9990f8) | CL-A3 + CL-A4 (f048d80) |
|---|---|---|---|
| CL-F5, fx39 F3 | PROVEN (f03 failed in lane 2: false green) | UNPROVEN: carried socket, tcp peer 127.0.0.1:26990 | UNPROVEN: CL-A3 and CL-A4 |
| CL-F6, fx40 F3 | PROVEN | PROVEN | PROVEN |

- Both fixtures send the job WJ on every tree. The helper polls its trigger file into lane 1's teardown (R10-2). This
  is a fixture artifact; the file verdicts are what is tested.
- fx39 F1 is also charged under CL-A3: f00's closing socket is still open at hold F0 (fail closed).

**The CL-A3 fix (e9990f8).**
- `fdlist.py` records each socket fd's peer at every hold: inet from `/proc/<pid>/net/{tcp,tcp6,udp,udp6}`, unix from
  `ss -xanH` (`/proc/net/unix` has no peer), netlink as kernel.
- `analyze_m.py` judges each socket held at the hold before file k by a lane job process as a connect in k's window:
  - **door:** a non-loopback peer, a loopback job-start port, or any other loopback port but the lane database (R9-2's
    shape);
  - **nothing:** a listener, a socket accepted on a lane listener, an unconnected socket, netlink, a unix peer that a
    lane process holds;
  - **`any`:** an unread peer.

**The CL-A4 fix (f048d80).**
- Every connect that adds a door (and an R9-2 failure on the database port) taints its lane from that attempt.
- From then on, every file whose window has not ended is charged.

**CL-F7 (rekey 1/4 twice, E1 unset, tree f048d80; `clf7-a`, `clf7-b`): passes.**
- Per-file verdicts are identical: 112 of 112 UNPROVEN in both runs (`clf7-compare.txt`).
- Same job decision (WJ) and same boundary verdict in both.
- **Why it passes:** the first door attempt in each lane is the prelude's DNS connect (8.8.8.8:53), so CL-A4 taints
  every file of both lanes before any 6379 attempt.
- **Consequence:** an app whose prelude makes any door connect gets no PROVEN file.

**Toy and port checks on f048d80 (`scan/cla3/checks`):**
- 11/11 and 7/7 on Vitest 4.1.12, 5.0.5 and 5.1.2;
- guard 26432 (4.1.12): 11/11 and 7/7.

**R2-22 fixture (MF29, in the tree since step 3; `scan/e1/r222`).**
- MF29 has two variants: replica mode is set and then ended (RESET to origin, or a transaction-local `set_config`),
  then a full DELETE of a referenced table runs. In both the FK line must apply and the cut must fail.
- Default: MF29 B_reset and B_local fail their cut as they must; MP5 holds. 3 of 3 pass.
- With `E1_STRICT_R214=1`: MP5 fails (the literal FK line), as reported before.
- `$ python3 fixtures/e1/e1test.py . fx/mf29replica fx/mp5*`

**Not as planned:**
- A first CL-F7 run on e9990f8 (CL-A3 only) was stopped when CL-A4 arrived, before it gave a result. Its output was
  removed.
