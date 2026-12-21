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
x 'podman run -d -q --cgroups=disabled -p 8002:80 docker.io/library/nginx:alpine \
    >/dev/null'
sleep 5
ip=$(docker inspect -f '{{.NetworkSettings.IPAddress}}' "${name}")
probe() {
  echo "port 8002 rootful podman: $(docker run --rm alpine:3.20 sh -c \
    "wget -q -T 4 -O /dev/null http://${ip}:8002 2>/dev/null && echo REACHABLE ||
      echo blocked")"
}
probe
x 'echo "netavark firewall driver:" \
    "$(podman info -f {{.Host.NetworkBackendInfo.FirewallDriver}} 2>/dev/null)";
    echo "iptables FORWARD policy: $(iptables -S FORWARD | head -1)"; nft list ruleset \
    | grep -cE "table inet netavark" | sed "s/^/netavark nft tables: /";
    ufw status verbose | grep Default'
x 'ufw default allow routed >/dev/null; ufw reload >/dev/null;
    echo "--- after ufw default allow routed: $(iptables -S FORWARD | head -1)"'
probe
docker stop -t 1 "${name}" > /dev/null
