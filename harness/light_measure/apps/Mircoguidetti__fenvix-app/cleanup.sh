#!/usr/bin/env bash
# light-measure: clean-up of fenvix-app's own prepare step, run by measure.py before every run that executes tests and
# after it. The workflow's "Databases for the tests" step starts scratch-pg, fenvix-db, fenvix-auth (no --rm) and the
# local Supabase auth proxy (a background node process); a fresh run needs them gone. Exit codes are ignored.
# Amendment A2 point 5: the local Supabase keeps its default state path ${TMPDIR:-/tmp}/fenvix-local-supabase
# (deploy's tests read $TMPDIR/fenvix-local-supabase/env.sh, as on GitHub).
STATE="${TMPDIR:-/tmp}/fenvix-local-supabase"
docker stop scratch-pg fenvix-auth fenvix-db >/dev/null 2>&1
docker rm scratch-pg fenvix-auth fenvix-db >/dev/null 2>&1
if [ -f "$STATE/proxy.pid" ]; then
  kill "$(cat "$STATE/proxy.pid")" >/dev/null 2>&1
fi
rm -rf "$STATE"
if [ -n "${RUNNER_TEMP:-}" ]; then rm -rf "$RUNNER_TEMP/cfn-lint"; fi
exit 0
