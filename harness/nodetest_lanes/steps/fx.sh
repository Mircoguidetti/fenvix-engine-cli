# fixture step (H-10 a must-fail): /root/h/fx, two files, one lane each; 54399 is declared a database port for this
# fixture only (EXTRA_DB_PORTS) and bound by nothing in the lane
KIND=nt; CWD=../fx; FILES='*.test.mjs'; DURFROM=""; EXTRA_DB_PORTS=54399
testcmd(){ echo "node $DETJS node-test --det --det-disable=time --test-concurrency=1 --experimental-test-isolation=process --test-reporter=spec --test-reporter-destination=stdout --test-reporter=$H/node_test_reporter.mjs --test-reporter-destination=$1"; }
