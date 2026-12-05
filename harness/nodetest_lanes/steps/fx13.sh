# fixture step (H-13 must-fail): /root/h/fx13, a psql child on a served port and one on a port the lane does not serve
KIND=nt; CWD=../fx13; FILES='*.test.mjs'; DURFROM=""
testcmd(){ echo "node $DETJS node-test --det --det-disable=time --test-concurrency=1 --experimental-test-isolation=process --test-reporter=spec --test-reporter-destination=stdout --test-reporter=$H/node_test_reporter.mjs --test-reporter-destination=$1"; }
