# toy/testenv.sh: sourced. The port check's toy suite (toy/mk.py) under Vitest $TOYV, fixture $TOYFIX. Both arms are the
# per-file arm (forks, isolate, no file parallelism); the lanes reach the database on the job's port 5432 (the proxy),
# the host's serial run on toy-pg's published port (TOYPORT).
TOYV=${TOYV:-4.1.12}; TOYFIX=${TOYFIX:-fx1}; TOYPORT=${TOYPORT:-25432}; SHARD=${SHARD:-1/1}
TESTENV="HOME=/home/runner PATH=/opt/node24/bin:/usr/local/bin:/usr/bin:/bin CI=true TOYFIX=$TOYFIX \
TEST_DATABASE_URL=postgresql://toy:toy@localhost:${JOBPGPORT:-5432}/toy_test"
ARMARGS="--pool=forks --isolate --no-file-parallelism"
testcmd(){ echo "npx vitest run $ARMARGS --reporter=default --reporter=json --outputFile.json=$1"; }
