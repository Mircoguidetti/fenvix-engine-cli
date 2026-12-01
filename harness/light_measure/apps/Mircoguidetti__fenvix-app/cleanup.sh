#!/usr/bin/env bash
# light-measure: clean-up of fenvix-app's own prepare step, run by measure.py before and after every run.
# The workflow's "Databases for the tests" step starts scratch-pg, fenvix-db, fenvix-auth (no --rm) and the
# local Supabase auth proxy (a background node process); a fresh run needs them gone. Exit codes are ignored.
docker stop scratch-pg fenvix-auth fenvix-db >/dev/null 2>&1
docker rm scratch-pg fenvix-auth fenvix-db >/dev/null 2>&1
if [ -n "${LOCAL_SUPABASE_STATE:-}" ] && [ -f "$LOCAL_SUPABASE_STATE/proxy.pid" ]; then
  kill "$(cat "$LOCAL_SUPABASE_STATE/proxy.pid")" >/dev/null 2>&1
fi
if [ -n "${LOCAL_SUPABASE_STATE:-}" ]; then rm -rf "$LOCAL_SUPABASE_STATE"; fi
if [ -n "${RUNNER_TEMP:-}" ]; then rm -rf "$RUNNER_TEMP/cfn-lint"; fi
exit 0
