#!/bin/bash
# What ships preinstalled in image-based desktops.
out=$(cd "$(dirname "$0")/.." && pwd)/results/atomic-defaults.txt

for img in "$@"; do
  echo "=== $img ($(date -u +%FT%TZ))" >> "$out"
  timeout 1800 docker run --rm --entrypoint /bin/bash "$img" -c 'grep -E "^(PRETTY|VERSION)=" /etc/os-release; rpm -q podman podman-docker podman-compose moby-engine docker-ce docker-cli docker-compose toolbox distrobox containerd.io 2>&1; ls /usr/bin | grep -xE "docker|podman|toolbox|distrobox|docker-compose|podman-compose"' >> "$out" 2>&1
  docker rmi -f "$img" > /dev/null 2>&1
  echo >> "$out"
done
