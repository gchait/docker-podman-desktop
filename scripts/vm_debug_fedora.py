#!/usr/bin/env python3
"""Fedora 45 VM: why rootful Podman's published port is unreachable with firewalld, and
whether rootless Podman can publish port 80."""

import time

from vm import FEDORA_WORKSTATION, IMAGES, NGINX, VM

with VM(
    "debug-fedora",
    IMAGES["fedora"],
    forwards=[8001, 8002, 80],
) as vm:
    print(
        vm.root(
            FEDORA_WORKSTATION
            + (
                "dnf -y -q --refresh upgrade podman netavark >/dev/null 2>&1; dnf -y -q"
                " install firewalld moby-engine podman >/dev/null 2>&1; rpm -q podman"
                " netavark firewalld moby-engine; systemctl enable --now firewalld"
                " docker"
            )
        ),
        flush=True,
    )
    print(
        "netavark firewall driver: "
        + vm.root(
            "podman info -f '{{.Host.NetworkBackendInfo.Package}}'; grep -rs"
            + " firewall_driver /usr/share/containers/containers.conf"
            + " /etc/containers/ | head -3"
        )
    )
    _ = vm.root(
        f"docker run -d -q -p 8001:80 {NGINX} >/dev/null; podman run -d -q -p"
        + f" 8002:80 {NGINX} >/dev/null"
    )
    time.sleep(4)
    print(
        "zone",
        vm.root("firewall-cmd --get-default-zone"),
        "docker",
        vm.probe(8001),
        "rootful podman",
        vm.probe(8002),
    )
    print(
        vm.root("nft list ruleset | grep -nE 'table|chain|8002|10.88|dnat' | head -60")
    )
    _ = vm.root("systemctl stop firewalld")
    time.sleep(2)
    print("firewalld stopped: docker", vm.probe(8001), "rootful podman", vm.probe(8002))
    _ = vm.root(
        "systemctl start firewalld; podman network reload --all >/dev/null 2>&1"
    )
    time.sleep(2)
    print(
        "firewalld started again + podman network reload: rootful podman",
        vm.probe(8002),
    )
    print("--- rootless port 80")
    print(
        vm.run(
            "dev",
            (
                f"podman run -d --name low -p 80:80 {NGINX}; echo exit=$?; sleep 3;"
                " podman ps -a --format '{{.Names}} {{.Status}} {{.Ports}}'; ss -ltnp"
                " 2>/dev/null | grep ':80 '"
            ),
        )
    )
    print(
        "probe 80 (zone "
        + vm.root("firewall-cmd --get-default-zone")
        + "): "
        + vm.probe(80)
    )
    print(
        vm.root(
            "getcap /usr/bin/pasta /usr/bin/pasta.avx2 2>/dev/null; sysctl"
            + " net.ipv4.ip_unprivileged_port_start"
        )
    )
