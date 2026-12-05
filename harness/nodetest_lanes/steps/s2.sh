# step s2 (light-measure's node:test step s2): the lane's driver is detjs node-test --det with the pinned serial flags
KIND=nt; CWD=github-app; FILES='tests/integration/*.test.ts'
DURFROM="$(ls /root/h/out/serial-*/s2.jsonl 2>/dev/null)"
testcmd(){ echo "node $DETJS node-test --det --det-disable=time --test-concurrency=1 --experimental-test-isolation=process --test-reporter=spec --test-reporter-destination=stdout --test-reporter=$H/node_test_reporter.mjs --test-reporter-destination=$1"; }
