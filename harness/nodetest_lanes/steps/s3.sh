# step s3 (light-measure's node:test step s3): the lane's driver is detjs node-test --det with the pinned serial flags
KIND=nt; CWD=infra/github-app; FILES='test/*.test.ts'
DURFROM="$(ls /root/h/out/serial-*/s3.jsonl 2>/dev/null)"
testcmd(){ echo "node $DETJS node-test --det --det-disable=time --test-concurrency=1 --experimental-test-isolation=none --test-reporter=spec --test-reporter-destination=stdout --test-reporter=$H/node_test_reporter.mjs --test-reporter-destination=$1"; }
