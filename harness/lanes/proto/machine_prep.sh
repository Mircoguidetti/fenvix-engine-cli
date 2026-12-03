#!/bin/bash
# machine_prep.sh: this container's prerequisites for the prototype (r2/PREREQS.md), idempotent; needed again after a
# container or worker restart.
mountpoint -q /lanes || { [ -f /srv/lanes.img ] || { truncate -s 40G /srv/lanes.img; mkfs.ext4 -q -F /srv/lanes.img; }; mkdir -p /lanes; mount -o loop /srv/lanes.img /lanes; }
[ -d /sys/kernel/tracing/events/syscalls ] || mount -t tracefs nodev /sys/kernel/tracing
sysctl -qw kernel.io_uring_disabled=2
id runner >/dev/null 2>&1 || { groupadd -g 1001 runner; useradd -m -u 1001 -g 1001 runner; }
# after a worker restart a containerd of the old dockerd can survive and block the new one ("timeout waiting for
# containerd to start"): stop it and its pid file first
docker ps >/dev/null 2>&1 || { pkill -x dockerd; pkill -x containerd; sleep 1; rm -f /var/run/docker/containerd/containerd.pid /var/run/docker.pid
  (nohup dockerd >/var/log/dockerd.log 2>&1 &); for i in $(seq 1 40); do docker ps >/dev/null 2>&1 && break; sleep 1; done; }
[ -f /etc/ssl/ccr-ca.crt ] || { cp /root/.ccr/ca-bundle.crt /etc/ssl/ccr-ca.crt; chmod 644 /etc/ssl/ccr-ca.crt; }
echo "lanes $(mountpoint -q /lanes && echo ok) tracefs $(ls /sys/kernel/tracing/events/syscalls | wc -l) io_uring $(cat /proc/sys/kernel/io_uring_disabled) docker $(docker version --format '{{.Server.Version}}')"
