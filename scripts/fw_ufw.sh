#!/bin/bash
# ufw with incoming denied inside a disposable Ubuntu sandbox; probe published ports
# from a sibling container.
# shellcheck disable=SC2016 # single-quoted scripts run in the container's shell
img=${1:-ubuntu:26.04}
name=fw-ufw-$$
docker run -d --rm --name "${name}" --privileged -v /var/lib/docker \
  -v /var/lib/containers -v /home "${img}" sleep infinity > /dev/null
x() { docker exec "${name}" bash -c "${1}"; }
x 'export DEBIAN_FRONTEND=noninteractive; apt-get -qq update >/dev/null;
    apt-get -qq install -y ufw docker.io podman python3 uidmap >/dev/null 2>&1;
    grep ^PRETTY /etc/os-release; dpkg-query -W ufw docker.io podman;
    echo "ufw.conf as packaged: $(grep ^ENABLED /etc/ufw/ufw.conf)"'
x 'useradd -m dev'
x '(dockerd >/tmp/dockerd.log 2>&1 &); for i in $(seq 30);
    do [ -S /run/docker.sock ] && break; sleep 1; done'
x 'ufw default deny incoming >/dev/null; ufw default allow outgoing >/dev/null;
    ufw --force enable; ufw status verbose | head -4'
x '(python3 -m http.server 8000 >/dev/null 2>&1 &)'
x 'docker run -d -q -p 8001:80 docker.io/library/nginx:alpine >/dev/null'
x 'podman run -d -q --cgroups=disabled -p 8002:80 docker.io/library/nginx:alpine \
    >/dev/null'
x 'runuser -l dev -c "podman run -d -q -p 8003:80 docker.io/library/nginx:alpine" \
    >/dev/null'
sleep 5
ip=$(docker inspect -f '{{.NetworkSettings.IPAddress}}' "${name}")
for p in "8000 host process (control)" "8001 docker rootful" "8002 podman rootful" \
  "8003 podman rootless"; do
  # shellcheck disable=SC2086 # split "port label"
  set -- ${p}
  r=$(docker run --rm alpine:3.20 sh -c \
    "wget -q -T 4 -O /dev/null http://${ip}:${1} && echo REACHABLE || echo blocked")
  echo "port ${p}: ${r}"
done
x 'ufw disable >/dev/null; echo "--- control: ufw disabled"'
for p in "8000 host process (control)" "8001 docker rootful" "8002 podman rootful" \
  "8003 podman rootless"; do
  # shellcheck disable=SC2086 # split "port label"
  set -- ${p}
  r=$(docker run --rm alpine:3.20 sh -c \
    "wget -q -T 4 -O /dev/null http://${ip}:${1} && echo REACHABLE || echo blocked")
  echo "port ${p}: ${r}"
done
x 'echo "podman network backend: $(podman info -f {{.Host.NetworkBackend}});" \
    "rootless port handler:" \
    "$(runuser -l dev -c "podman info -f {{.Host.RootlessNetworkCmd}}")"'
docker rm -f "${name}" > /dev/null
