#!/usr/bin/env bash
# light-measure: clean-up of openrag's own prepare step, run by measure.py before every run that executes tests and
# after it. The api-tests job's "Build and start services" step (ci.yml#L313-361) runs `docker compose build` and
# `docker compose up -d` in tests/integration/api/api_run (no project name set, so the project is the directory name
# "api_run"): containers mock-vllm, rdb (postgres:15), etcd, minio, milvus, openrag, the named volume test_data and
# the network api_run_default. The workflow's own Cleanup step (ci.yml#L382-386) is `docker compose down -v`; a fresh
# GitHub runner also has none of the images that step builds, so those are removed too (pulled base images stay, as
# for every app). Exit codes are ignored.
SRC=/root/lm/linagora__openrag/src
DIR=$SRC/tests/integration/api/api_run
PROJ=api_run
if [ -f "$DIR/docker-compose.yaml" ]; then
  (cd "$DIR" && docker compose -p "$PROJ" down -v --remove-orphans --timeout 20) >/dev/null 2>&1
fi
# fallback when the compose file is gone (tree cleaned): containers, volumes, network by the project label
ids=$(docker ps -aq --filter "label=com.docker.compose.project=$PROJ" 2>/dev/null)
[ -n "$ids" ] && docker rm -f $ids >/dev/null 2>&1
vols=$(docker volume ls -q --filter "label=com.docker.compose.project=$PROJ" 2>/dev/null)
[ -n "$vols" ] && docker volume rm -f $vols >/dev/null 2>&1
docker network rm "${PROJ}_default" >/dev/null 2>&1
# the two images the step builds (compose names them <project>-<service>)
docker image rm -f "${PROJ}-openrag" "${PROJ}-mock-vllm" >/dev/null 2>&1
exit 0
