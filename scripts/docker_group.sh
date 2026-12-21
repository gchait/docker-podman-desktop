#!/bin/bash
# Inside a disposable privileged Fedora sandbox: can a docker-group user (or a rootless
# podman user) write root-owned files?
docker run --rm --privileged -v /var/lib/docker -v /var/lib/containers -v /home \
  registry.fedoraproject.org/fedora:45 bash -c '
dnf -yq install moby-engine podman shadow-utils util-linux >/dev/null 2>&1
rpm -q moby-engine podman
setcap cap_setuid+ep /usr/bin/newuidmap; setcap cap_setgid+ep /usr/bin/newgidmap
(dockerd >/tmp/dockerd.log 2>&1 &) ; for i in $(seq 30); do [ -S /run/docker.sock ] && \
  break; sleep 1; done
useradd -m dev; usermod -aG docker dev
echo "dev groups: $(id -Gn dev)"
echo "--- docker as dev"
runuser -u dev -- docker run --rm -q -v /etc:/host-etc docker.io/library/alpine:3.20 \
  sh -c "touch /host-etc/written-by-dev && echo container uid \$(id -u)"
ls -l /etc/written-by-dev
echo "--- rootless podman as dev"
runuser -l dev -c "podman run --rm -q -v /etc:/host-etc docker.io/library/alpine:3.20 \
  sh -c \"id -u; touch /host-etc/podman-by-dev\"" 2>&1 | tail -2
ls -l /etc/podman-by-dev 2>&1
'
