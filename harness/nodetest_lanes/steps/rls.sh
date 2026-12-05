# test:rls: one unit (bash supabase/tests/run-local.sh against rls_scratch on the job's port), in a lane of its own
KIND=unit; CWD=.; FILES='supabase/tests/run-local.sh'; DURFROM=""
UNITCMD="env TEST_DATABASE_URL=postgresql://postgres@localhost:54329/rls_scratch npm run test:rls"
