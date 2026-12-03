#!/bin/bash
# prereqs.sh : the machine prerequisites of the Step 0 prototype (rule11-iso-probes/r2/PREREQS.md), idempotent; run as
# root after every container start: tracefs, io_uring off, bpftrace and iproute2, user runner (1001), dockerd.
mountpoint -q /sys/kernel/tracing || mount -t tracefs nodev /sys/kernel/tracing
sysctl -qw kernel.io_uring_disabled=2
command -v bpftrace >/dev/null && command -v ss >/dev/null || { apt-get update -qq; apt-get install -y -qq bpftrace iproute2 >/dev/null; }
id runner >/dev/null 2>&1 || { groupadd -g 1001 runner && useradd -m -u 1001 -g 1001 runner; }
docker info >/dev/null 2>&1 || { (dockerd > /var/log/dockerd.log 2>&1 &); until docker info >/dev/null 2>&1; do sleep 0.5; done; }
echo "tracefs $(ls /sys/kernel/tracing/events/syscalls | wc -l) events; io_uring_disabled $(cat /proc/sys/kernel/io_uring_disabled); $(bpftrace --version); docker $(docker version -f '{{.Server.Version}}')"
