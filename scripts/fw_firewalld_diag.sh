#!/bin/bash
# firewalld inside a disposable Fedora sandbox, zone given as $1; probe published ports
# from a sibling container.
# shellcheck disable=SC2016 # single-quoted scripts run in the container's shell
zone=${1:-public}
name=fw-fwd-$$
docker run -d --rm --name "${name}" --privileged -v /var/lib/docker \
  -v /var/lib/containers -v /home registry.fedoraproject.org/fedora:45 sleep infinity \
  > /dev/null
x() { docker exec "${name}" bash -c "${1}"; }
x 'dnf -yq install firewalld moby-engine podman python3 dbus-daemon >/dev/null 2>&1;
    rpm -q firewalld moby-engine podman'
x 'setcap cap_setuid+ep /usr/bin/newuidmap; setcap cap_setgid+ep /usr/bin/newgidmap;
    useradd -m dev'
x 'mkdir -p /run/dbus; dbus-daemon --system --fork;
    (firewalld --nofork >/tmp/firewalld.log 2>&1 &); for i in $(seq 30);
    do firewall-cmd --state >/dev/null 2>&1 && break; sleep 1; done;
    firewall-cmd --state'
x "firewall-cmd -q --set-default-zone=${zone};
    firewall-cmd -q --zone=${zone} --change-interface=eth0;
    echo default zone: \$(firewall-cmd --get-default-zone);
    firewall-cmd --zone=${zone} --list-all | grep -E \"^  (services|ports):\";
    firewall-cmd --get-active-zones | tr '\n' ' '; echo"
x '(dockerd >/tmp/dockerd.log 2>&1 &); for i in $(seq 30);
    do [ -S /run/docker.sock ] && break; sleep 1; done'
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
    firewall-cmd --get-active-zones | tr "\n" " "; echo;
    echo "trusted sources: $(firewall-cmd --zone=trusted --list-sources)";
    firewall-cmd --get-policies | tr "\n" " "; echo'
x 'firewall-cmd -q --zone=trusted --remove-source=10.88.0.0/16;
    echo "--- after removing 10.88.0.0/16 from the trusted zone"'
probe
x 'echo "podman bridge zone: $(firewall-cmd --get-zone-of-interface=podman0 2>&1)";
    firewall-cmd -q --zone=public --remove-forward;
    echo "--- after removing <forward/> from the public zone"'
probe
docker stop -t 1 "${name}" > /dev/null
