#!/usr/bin/env python3
"""Desktop-behavior tests that need a real machine: low ports for rootless Podman, the host firewall as an installed
service, and what comes back after a reboot with and without lingering, using real ssh logins.

Usage: vm_tests.py fedora|ubuntu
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
PORTS = {
    8000: "host process",
    8001: "Docker",
    8002: "rootful Podman",
    8003: "rootless Podman",
    1024: "rootless Podman on 1024",
}
NGINX = "docker.io/library/nginx:alpine"
QUADLET = "[Container]\nImage=docker.io/library/alpine:3.20\nExec=sleep infinity\n\n[Service]\nRestart=always\n\n[Install]\nWantedBy=default.target\n"


def say(*a):
    print(*a, flush=True)


def probe(vm, label):
    say(f"--- probes: {label}")
    for g, name in PORTS.items():
        h = vm.forwards[g]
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
                f"http://127.0.0.1:{h}/",
            ],
            check=False,
            capture_output=True,
            text=True,
        ).stdout
        say(f"  {g} {name}: {'REACHABLE' if code == '200' else 'blocked'} ({code})")


def dev_state(vm):
    """Observe dev's services without logging dev in: as root, from outside dev's session."""
    uid = vm.root("id -u dev")
    return (
        "  docker.service before any docker call: "
        + vm.root("systemctl is-active docker.service")
        + f"\n  user@{uid}.service: "
        + vm.root(f"systemctl is-active user@{uid}.service")
        + "\n  docker containers: "
        + vm.root("docker ps -a --format '{{.Names}}={{.State}}' | tr '\\n' ' '")
        + "\n  dev's container processes: "
        + (vm.root("pgrep -u dev -a -x sleep | tr '\\n' ' '") or "none")
    )


with VM(f"tests-{distro}", image, forwards=list(PORTS)) as vm:
    if distro == "fedora":
        say(
            vm.root(
                "dnf -y -q swap fedora-release-identity-cloud fedora-release-identity-workstation >/dev/null 2>&1; "
                "dnf -y -q install fedora-release-workstation >/dev/null 2>&1; grep ^VARIANT_ID /etc/os-release"
            )
        )
        say(
            vm.root(
                "dnf -y -q install firewalld moby-engine docker-compose podman python3 >/dev/null 2>&1; "
                "rpm -q firewalld moby-engine podman; "
                "echo firewalld enabled as installed: $(systemctl is-enabled firewalld); "
                "echo firewalld.conf: $(readlink /etc/firewalld/firewalld.conf)"
            )
        )
        vm.root("systemctl enable --now firewalld")
        say(
            vm.root(
                "echo default zone: $(firewall-cmd --get-default-zone); firewall-cmd --list-ports"
            )
        )
    else:
        say(
            vm.root(
                "export DEBIAN_FRONTEND=noninteractive; apt-get -qq update >/dev/null; "
                "apt-get -qq install -y docker.io podman ufw >/dev/null 2>&1; "
                "dpkg-query -W docker.io podman ufw; echo ufw as installed: $(ufw status | head -1)"
            )
        )
        vm.root(
            "ufw default deny incoming >/dev/null; ufw allow 22/tcp >/dev/null; ufw --force enable >/dev/null"
        )
        say(vm.root("ufw status verbose | grep -E '^(Status|Default)'"))
    say(
        vm.root(
            "grep ^PRETTY /etc/os-release; uname -r; "
            "for u in docker.service docker.socket; do printf '%s=%s ' $u $(systemctl is-enabled $u); done; echo"
        )
    )
    say(
        "net.ipv4.ip_unprivileged_port_start = "
        + vm.root("sysctl -n net.ipv4.ip_unprivileged_port_start")
    )

    # Ports. dev is logged in over ssh for these commands; linger keeps the containers after the session ends.
    vm.root("loginctl enable-linger dev; systemctl start docker.service")
    vm.root("systemd-run --unit=probe-http python3 -m http.server 8000 >/dev/null 2>&1")
    vm.root(f"docker run -d -q --name d-web -p 8001:80 {NGINX} >/dev/null")
    vm.root(f"podman run -d -q --name p-web -p 8002:80 {NGINX} >/dev/null")
    say(
        "rootless -p 80:80: "
        + vm.run("dev", f"podman run -d -q --name low -p 80:80 {NGINX} 2>&1 | tail -1")
    )
    vm.run(
        "dev",
        f"podman rm -f low >/dev/null 2>&1; podman run -d -q --name r-web -p 8003:80 {NGINX} >/dev/null; "
        f"podman run -d -q --name r-1024 -p 1024:80 {NGINX} >/dev/null",
    )
    time.sleep(5)
    say(
        "local check from inside: "
        + vm.root(
            "for p in 8000 8001 8002 8003 1024; do printf '%s=%s ' $p $(curl -s -m3 -o /dev/null -w %{http_code} http://127.0.0.1:$p/); done"
        )
    )
    if distro == "fedora":
        probe(
            vm, "firewalld default zone " + vm.root("firewall-cmd --get-default-zone")
        )
        vm.root("firewall-cmd -q --set-default-zone=public")
        time.sleep(2)
        probe(vm, "firewalld public zone")
        say(
            vm.root(
                "firewall-cmd --get-active-zones | tr '\\n' ' '; echo; nft list chain inet firewalld filter_FORWARD 2>&1 | head -30"
            )
        )
        vm.root("firewall-cmd -q --set-default-zone=FedoraWorkstation")
    else:
        probe(vm, "ufw on, deny incoming")
        vm.root("ufw --force disable >/dev/null")
        probe(vm, "control: ufw off")
        vm.root("ufw --force enable >/dev/null")
    vm.root(
        "docker rm -f d-web >/dev/null; podman rm -f p-web >/dev/null; systemctl stop probe-http"
    )
    vm.run("dev", "podman rm -af >/dev/null 2>&1")

    # Reboot behavior.
    vm.root(
        "docker run -d -q --name d-unless --restart unless-stopped docker.io/library/alpine:3.20 sleep infinity >/dev/null"
    )
    vm.run(
        "dev",
        "podman run -d -q --name p-always --restart always docker.io/library/alpine:3.20 sleep infinity >/dev/null; "
        "mkdir -p ~/.config/containers/systemd && cat > ~/.config/containers/systemd/q.container <<'EOF'\n"
        + QUADLET
        + "EOF\nsystemctl --user daemon-reload && systemctl --user start q.service",
    )
    say("--- before reboot\n" + dev_state(vm))
    for linger in ("disable", "enable"):
        vm.root(f"loginctl {linger}-linger dev")
        vm.reboot()
        time.sleep(30)
        say(f"--- after reboot, linger {linger}d, dev not logged in\n" + dev_state(vm))
        say(
            "  dev logs in over ssh; 20s later: "
            + vm.run(
                "dev",
                "sleep 20; printf 'q.service=%s ' $(systemctl --user is-active q.service); "
                "podman ps -a --format '{{.Names}}={{.State}}' | tr '\\n' ' '",
            )
        )
