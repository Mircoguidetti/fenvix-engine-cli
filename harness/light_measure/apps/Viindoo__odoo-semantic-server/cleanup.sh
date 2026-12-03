#!/usr/bin/env bash
# light-measure: clean-up of odoo-semantic-server's own prepare step, run by measure.py before every run that executes
# tests and after it. The workflow's "Start DB services and wait until healthy" step runs `docker compose up -d --wait`
# (project name pinned to odoo-semantic-mcp in docker-compose.yml): containers neo4j and postgres plus the NAMED
# volumes neo4j_data and pg_data. The volumes survive `docker compose down` without -v, so a fresh run (as on a new
# GitHub runner: empty data dirs, initdb.d/01-pgvector.sql executed) needs them removed. Exit codes are ignored.
SRC=/root/lm/Viindoo__odoo-semantic-server/src
PROJ=odoo-semantic-mcp
if [ -f "$SRC/docker-compose.yml" ]; then
  (cd "$SRC" && docker compose -p "$PROJ" down -v --remove-orphans --timeout 20) >/dev/null 2>&1
fi
# fallback when the compose file is gone (tree cleaned): containers and volumes by the project label
ids=$(docker ps -aq --filter "label=com.docker.compose.project=$PROJ" 2>/dev/null)
[ -n "$ids" ] && docker rm -f $ids >/dev/null 2>&1
vols=$(docker volume ls -q --filter "label=com.docker.compose.project=$PROJ" 2>/dev/null)
[ -n "$vols" ] && docker volume rm -f $vols >/dev/null 2>&1
docker network rm "${PROJ}_default" >/dev/null 2>&1
exit 0
