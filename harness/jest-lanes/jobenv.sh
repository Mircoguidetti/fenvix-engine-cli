# The integration job's environment (backenly ci.yml integration job, harness/exam/suites/backenly.json), for a lane
# whose Postgres is on PGP and Redis on RDP (defaults: the job's 5432 and 6379).
PGP=${PGP:-5432}; RDP=${RDP:-6379}
export DATABASE_URL=postgresql://postgres:postgres@localhost:$PGP/backenly_test
export DIRECT_URL=$DATABASE_URL TEST_DATABASE_URL=$DATABASE_URL
export REDIS_URL=redis://localhost:$RDP JWT_SECRET=ci-not-a-real-secret WORKSPACE_POOL_MAX=2 WORKSPACE_POOL_MAX_POOLS=8
export PG_BINDIR=/usr/lib/postgresql/16/bin CI=true
