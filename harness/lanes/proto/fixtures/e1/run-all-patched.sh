#!/bin/bash
# run-all-patched.sh : the patch check. Starts the review server, runs the patched rule once on every fixture
# (out_patched.txt), plus the two variant runs (fx9update with FIX_UPDATE=1, fx8lock with STRICT_UTILITY=1), stops the server.
cd /srv/rdo2-review
./pg.sh start
for f in fx1seq fx2keys fx3hidden fx4order fx5cache fx6advance fx7utility-a fx7utility-b fx7utility-c fx8lock fx9update; do
  ./venv/bin/python run_patched.py fx/$f > fx/$f/out_patched.txt 2>&1
done
FIX_UPDATE=1 VERBOSE=1 ./venv/bin/python run_patched.py fx/fx9update > fx/fx9update/out_patched_fix.txt 2>&1
STRICT_UTILITY=1 ./venv/bin/python run_patched.py fx/fx8lock > fx/fx8lock/out_patched_strict.txt 2>&1
./pg.sh stop
