#!/usr/bin/env python3
"""Fedora 45 VM: why rootful Podman's published port is unreachable with firewalld, and whether rootless Podman can
publish port 80."""

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from vm import ROOT, VM

NGINX = "docker.io/library/nginx:alpine"


def probe(vm, port):
    code = subprocess.run(
        [
            "curl",
            "-s",
            "-m",
            "5",
            "-o",
            "/dev/null",
            "-w",
            "%{http_code}",
            f"http://127.0.0.1:{vm.forwards[port]}/",
        ],
        check=False,
        capture_output=True,
        text=True,
    ).stdout
    return "REACHABLE" if code == "200" else "blocked"


with VM(
    "debug-fedora",
    ROOT / "images/Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2",
    forwards=[8001, 8002, 80],
) as vm:
    print(
        vm.root(
            "dnf -y -q swap fedora-release-identity-cloud fedora-release-identity-workstation >/dev/null 2>&1; "
            "dnf -y -q install fedora-release-workstation >/dev/null 2>&1; "
            "dnf -y -q --refresh upgrade podman netavark >/dev/null 2>&1; "
            "dnf -y -q install firewalld moby-engine podman >/dev/null 2>&1; "
            "rpm -q podman netavark firewalld moby-engine; systemctl enable --now firewalld docker"
        ),
        flush=True,
    )
    print(
        "netavark firewall driver: "
        + vm.root(
            "podman info -f '{{.Host.NetworkBackendInfo.Package}}'; "
            "grep -rs firewall_driver /usr/share/containers/containers.conf /etc/containers/ | head -3"
        )
    )
    vm.root(
        f"docker run -d -q -p 8001:80 {NGINX} >/dev/null; podman run -d -q -p 8002:80 {NGINX} >/dev/null"
    )
    time.sleep(4)
    print(
        "zone",
        vm.root("firewall-cmd --get-default-zone"),
        "docker",
        probe(vm, 8001),
        "rootful podman",
        probe(vm, 8002),
    )
    print(
        vm.root("nft list ruleset | grep -nE 'table|chain|8002|10.88|dnat' | head -60")
    )
    vm.root("systemctl stop firewalld")
    time.sleep(2)
    print(
        "firewalld stopped: docker", probe(vm, 8001), "rootful podman", probe(vm, 8002)
    )
    vm.root("systemctl start firewalld; podman network reload --all >/dev/null 2>&1")
    time.sleep(2)
    print(
        "firewalld started again + podman network reload: rootful podman",
        probe(vm, 8002),
    )
    print("--- rootless port 80")
    print(
        vm.run(
            "dev",
            f"podman run -d --name low -p 80:80 {NGINX}; echo exit=$?; sleep 3; "
            "podman ps -a --format '{{.Names}} {{.Status}} {{.Ports}}'; ss -ltnp 2>/dev/null | grep ':80 '",
        )
    )
    print(
        "probe 80 (zone "
        + vm.root("firewall-cmd --get-default-zone")
        + "): "
        + probe(vm, 80)
    )
    print(
        vm.root(
            "getcap /usr/bin/pasta /usr/bin/pasta.avx2 2>/dev/null; sysctl net.ipv4.ip_unprivileged_port_start"
        )
    )
