#!/bin/bash
# yourtal/services.sh: the integration job's services, each started fresh (the job's start state), at the CI digests
# and ports: postgres (integration.yml:74-86, 26432 on every interface as an Actions service port), RustFS and its
# public-read policy (:171-219), Valkey (:235-248), Cerbos with the repository's policies and config (:250-276).
# Refuses (exit 3) if another app's containers hold the ports.
B=/home/runner/yourtal
PG=postgres:18.6-alpine@sha256:77f585114c32fbca283dc835b0596f4e52b51b4c6662d7810b2f4084f60a1873
for c in $(docker ps --format '{{.Names}}'); do case $c in yourtal-*|yt-pg) ;; *) docker port $c 2>/dev/null | grep -qE ':(26432|26379|26592|26900)$' && { echo "port held by $c: refused"; exit 3; };; esac; done
docker rm -f yt-pg yourtal-rustfs yourtal-redis yourtal-cerbos >/dev/null 2>&1
docker run -d --name yt-pg -e POSTGRES_USER=yourtal -e POSTGRES_PASSWORD=yourtal_local_only -e POSTGRES_DB=yourtal -p 26432:5432 \
  --health-cmd "pg_isready -U yourtal" --health-interval 5s --health-timeout 5s --health-retries 10 $PG >/dev/null || exit 1
docker run -d --name yourtal-rustfs -p 127.0.0.1:26900:9000 -e RUSTFS_ROOT_USER=yourtal -e RUSTFS_ROOT_PASSWORD=yourtal_local_only \
  -e RUSTFS_OBS_LOGGER_LEVEL=info rustfs/rustfs@sha256:8cc9801755448b71a786705ce76692c77e14936cccd87cf2fc31842e58f4d1ff >/dev/null || exit 1
ok=; for _ in $(seq 1 45); do curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:26900/health >/dev/null 2>&1 && { ok=1; break; }; sleep 2; done
[ -n "$ok" ] || { echo "RustFS never became live on 26900"; docker logs yourtal-rustfs; exit 1; }
rustfs_sigv4(){ curl --noproxy '*' -fsS --aws-sigv4 "aws:amz:us-east-1:s3" --user "yourtal:yourtal_local_only" "$@"; }
rustfs_sigv4 --retry 5 --retry-all-errors --retry-delay 2 -X PUT http://127.0.0.1:26900/yourtal-media >/dev/null 2>&1 || true
rustfs_sigv4 --retry 5 --retry-all-errors --retry-delay 2 -X PUT "http://127.0.0.1:26900/yourtal-media?policy" -H "content-type: application/json" \
  -d '{"Version":"2012-10-17","Statement":[
 {"Sid":"PublicReadStudioMedia","Effect":"Allow","Principal":{"AWS":["*"]},
  "Action":["s3:GetObject"],
  "Resource":["arn:aws:s3:::yourtal-media/hls/*","arn:aws:s3:::yourtal-media/posters/*",
              "arn:aws:s3:::yourtal-media/teasers/*","arn:aws:s3:::yourtal-media/captions/*"]}]}' >/dev/null || { echo "RustFS policy failed"; exit 1; }
docker run -d --name yourtal-redis -p 127.0.0.1:26379:6379 \
  valkey/valkey:9.1.2-alpine@sha256:48332870af354a799964c0012ae1194a0bf2bf894eb508f945810596dc2d8d11 valkey-server --save "" --appendonly no >/dev/null || exit 1
ok=; for _ in $(seq 1 30); do docker exec yourtal-redis valkey-cli ping 2>/dev/null | grep -q PONG && { ok=1; break; }; sleep 1; done
[ -n "$ok" ] || { echo "Valkey never answered PING on 26379"; exit 1; }
docker run -d --name yourtal-cerbos -p 127.0.0.1:26592:3592 -v "$B/policies:/policies:ro" -v "$B/infra/cerbos/config.yaml:/config/config.yaml:ro" \
  ghcr.io/cerbos/cerbos:0.55.0@sha256:4b9d3b58c4f11c1b8953bc798d8d086e64f276882253ab169625fddc7f432515 server --config=/config/config.yaml >/dev/null || exit 1
for _ in $(seq 1 40); do docker exec yourtal-cerbos /cerbos healthcheck --config=/config/config.yaml >/dev/null 2>&1 && break; sleep 2; done
docker exec yourtal-cerbos /cerbos healthcheck --config=/config/config.yaml >/dev/null || { echo "Cerbos unhealthy"; exit 1; }
docker logs yourtal-cerbos 2>&1 | grep -q 'Found 0 executable policies' && { echo "Cerbos started with 0 policies"; exit 1; }
docker logs yourtal-cerbos 2>&1 | grep -o 'Found [0-9]* executable policies' | tail -1
for i in $(seq 1 300); do PGPASSWORD=yourtal_local_only psql -h 127.0.0.1 -p 26432 -U yourtal -d yourtal -qAtc 'select 1' >/dev/null 2>&1 && { echo "yourtal services up"; exit 0; }; sleep 0.2; done
echo "yt-pg did not start"; exit 1
