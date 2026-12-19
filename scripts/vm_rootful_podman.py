#!/usr/bin/env python3
"""Rootful Podman's published port vs the host firewall on a VM with no Docker installed, then the same after
installing and starting Docker (which may set the iptables FORWARD policy to DROP).

Usage: vm_rootful_podman.py fedora|ubuntu
"""

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from vm import ROOT, VM

distro = sys.argv[1]
image = (
    ROOT
    / "images"
    / {
        "fedora": "Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2",
        "ubuntu": "resolute-server-cloudimg-amd64.img",
    }[distro]
)
NGINX = "docker.io/library/nginx:alpine"


def probe(vm):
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
            f"http://127.0.0.1:{vm.forwards[8002]}/",
        ],
        check=False,
        capture_output=True,
        text=True,
    ).stdout
    return "REACHABLE" if code == "200" else "blocked"


def state(vm):
    return vm.root(
        "printf 'ip_forward=%s ' $(sysctl -n net.ipv4.ip_forward); "
        "iptables -S FORWARD 2>/dev/null | head -1 || echo 'no iptables'"
    )


with VM(f"rootful-{distro}", image, forwards=[8002]) as vm:
    if distro == "fedora":
        print(
            vm.root(
                "dnf -y -q swap fedora-release-identity-cloud fedora-release-identity-workstation >/dev/null 2>&1; "
                "dnf -y -q install fedora-release-workstation >/dev/null 2>&1; "
                "dnf -y -q --refresh install firewalld podman iptables-nft >/dev/null 2>&1; "
                "rpm -q podman netavark firewalld; systemctl enable --now firewalld"
            ),
            flush=True,
        )
        firewalls = [
            (
                "FedoraWorkstation zone",
                "firewall-cmd -q --set-default-zone=FedoraWorkstation",
            ),
            ("public zone", "firewall-cmd -q --set-default-zone=public"),
        ]
        install_docker = (
            "dnf -y -q install moby-engine >/dev/null 2>&1; systemctl start docker"
        )
    else:
        print(
            vm.root(
                "export DEBIAN_FRONTEND=noninteractive; apt-get -qq update >/dev/null; "
                "apt-get -qq install -y podman ufw >/dev/null 2>&1; dpkg-query -W podman netavark ufw"
            ),
            flush=True,
        )
        firewalls = [
            (
                "ufw on, deny incoming",
                (
                    "ufw default deny incoming >/dev/null; ufw allow 22/tcp >/dev/null; "
                    "ufw --force enable >/dev/null"
                ),
            ),
            ("ufw off", "ufw --force disable >/dev/null"),
        ]
        install_docker = "export DEBIAN_FRONTEND=noninteractive; apt-get -qq install -y docker.io >/dev/null 2>&1; systemctl start docker"
    vm.root(f"podman run -d -q -p 8002:80 {NGINX} >/dev/null")
    time.sleep(4)
    print(
        "local: "
        + vm.root("curl -s -m3 -o /dev/null -w %{http_code} http://127.0.0.1:8002/")
    )
    for phase, prep in (
        ("no Docker installed", ""),
        ("Docker installed and running", install_docker),
    ):
        if prep:
            vm.root(prep)
            time.sleep(3)
        for label, cmd in firewalls:
            vm.root(cmd)
            time.sleep(2)
            print(
                f"{phase}, {label}: rootful Podman {probe(vm)}   [{state(vm)}]",
                flush=True,
            )
