#!/bin/bash
# Query each distribution's own repositories for container engine packages.
# shellcheck disable=SC2016 # single-quoted scripts run in the container's shell
out=$(cd "$(dirname "${0}")/.." && pwd)/results/repo-versions-$(date -u +%F).txt
: > "${out}"
run() {
  {
    echo "=== ${1} ($(date -u +%FT%TZ))"
    timeout 900 docker run --rm "${1}" bash -c "${2}" 2>&1
    echo
  } >> "${out}"
}
F='dnf -q makecache >/dev/null 2>&1; dnf repoquery -q --latest-limit 1 --qf \
    "%{name} %{evr} %{repoid}\n" podman podman-docker podman-compose moby-engine \
    docker-cli docker-compose docker-compose-switch docker-buildx toolbox distrobox \
    2>/dev/null; cat /etc/os-release | grep ^PRETTY'
run registry.fedoraproject.org/fedora:45 "${F}"
run registry.fedoraproject.org/fedora:44 "${F}"
A='apt-get -qq update >/dev/null; grep ^PRETTY /etc/os-release; for p in podman \
    podman-docker podman-compose docker.io docker-compose docker-compose-v2 \
    docker-buildx docker-cli containerd distrobox podman-toolbox; do printf "%s " $p;
    apt-cache policy $p | sed -n "s/  Candidate: //p" | tr -d "\n"; printf " %s\n" \
    "$(apt-cache policy $p |
      grep -m1 -oE "[a-z]+/(main|universe|multiverse|restricted|contrib|non-free)" )";
    done; grep ^Components /etc/apt/sources.list.d/*.sources 2>/dev/null'
run ubuntu:26.04 "${A}"
run ubuntu:26.10 "${A}"
run debian:13 "${A}"
run opensuse/tumbleweed 'zypper -nq refresh >/dev/null; grep ^PRETTY /etc/os-release;
    zypper -n --no-refresh search -s -t package podman docker distrobox toolbox \
    2>/dev/null | grep -E "^(v|i| ) "'
run archlinux 'pacman -Sy >/dev/null 2>&1; for p in podman podman-docker \
    podman-compose docker docker-compose docker-buildx distrobox toolbox; do pacman \
    -Si $p 2>/dev/null | awk -v p=$p \
    "/^Repository/{r=\$3}/^Version/{v=\$3}END{print p, (v?v:\"none\"), r}"; done'
