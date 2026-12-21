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
x 'docker run -d -q -p 8001:80 docker.io/library/nginx:alpine >/dev/null'
x 'podman run -d -q --cgroups=disabled -p 8002:80 docker.io/library/nginx:alpine \
    >/dev/null'
x 'runuser -l dev -c "podman run -d -q -p 8003:80 docker.io/library/nginx:alpine" \
    >/dev/null'
sleep 5
ip=$(docker inspect -f '{{.NetworkSettings.IPAddress}}' "${name}")
probe() { for p in "8000 host process (control)" "8001 docker rootful" \
  "8002 podman rootful" "8003 podman rootless"; do
  # shellcheck disable=SC2086 # split "port label"
  set -- ${p}
  echo "port ${p}: $(docker run --rm alpine:3.20 sh -c \
    "wget -q -T 4 -O /dev/null http://${ip}:${1} 2>/dev/null && echo REACHABLE ||
      echo blocked")"
done; }
probe
x "echo '--- control: eth0 moved to the trusted zone';
    firewall-cmd -q --zone=trusted --change-interface=eth0;
    firewall-cmd --get-active-zones | tr '\\n' ' '; echo"
probe
x 'echo "podman network backend: $(podman info -f {{.Host.NetworkBackend}})" \
    "firewall driver:" \
    "$(podman info -f {{.Host.NetworkBackendInfo.Package}} 2>/dev/null)";
    grep -i firewall /tmp/dockerd.log | head -3'
docker rm -f "${name}" > /dev/null
