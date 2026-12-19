#!/bin/bash
# What ships preinstalled in image-based desktops.
out=$(cd "$(dirname "$0")/.." && pwd)/results/atomic-defaults.txt
: > "$out"
for img in quay.io/fedora/fedora-kinoite:45 quay.io/fedora/fedora-silverblue:45 ghcr.io/ublue-os/bazzite:stable ghcr.io/ublue-os/aurora:stable ghcr.io/ublue-os/bluefin:stable; do
  echo "=== $img ($(date -u +%FT%TZ))" >> "$out"
  timeout 1800 docker run --rm --entrypoint /bin/bash "$img" -c 'grep -E "^(PRETTY|VERSION)=" /etc/os-release; rpm -q podman podman-docker podman-compose moby-engine docker-ce docker-cli docker-compose toolbox distrobox containerd.io 2>&1; ls /usr/bin | grep -xE "docker|podman|toolbox|distrobox|docker-compose|podman-compose"' >> "$out" 2>&1
  docker rmi -f "$img" > /dev/null 2>&1
  echo >> "$out"
done
