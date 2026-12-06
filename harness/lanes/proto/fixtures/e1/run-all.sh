#!/bin/bash
# run-all.sh : start the review server, run every fixture, stop the server. Outputs in fx/<name>/out.txt.
cd /srv/rdo2-review
./pg.sh init && ./pg.sh start
for f in fx1seq fx2keys fx3hidden fx4order fx5cache fx6advance; do ./venv/bin/python run.py fx/$f > fx/$f/out.txt 2>&1; done
fx/fx2keys/patchcheck.sh 2>/dev/null > fx/fx2keys/patchcheck.txt
./pg.sh stop
