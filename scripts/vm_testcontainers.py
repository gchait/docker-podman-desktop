#!/usr/bin/env python3
"""Testcontainers (Java) on a Fedora 45 VM: Docker (dev in the docker group), and rootless Podman with no
configuration, with DOCKER_HOST, and with DOCKER_HOST plus Ryuk disabled."""

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from vm import KEY, ROOT, VM

fixture = Path(__file__).resolve().parent.parent / "fixtures/testcontainers"

with VM(
    "tc-fedora", ROOT / "images/Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2"
) as vm:
    print(
        vm.root(
            "dnf -y -q --refresh install moby-engine podman maven >/dev/null 2>&1; rpm -q moby-engine podman maven; "
            "java -version 2>&1 | head -1; usermod -aG docker dev"
        ),
        flush=True,
    )
    subprocess.run(
        [
            "scp",
            "-q",
            "-r",
            "-i",
            str(KEY),
            "-P",
            str(vm.ssh_port),
            "-o",
            "StrictHostKeyChecking=no",
            "-o",
            "UserKnownHostsFile=/dev/null",
            str(fixture),
            "dev@127.0.0.1:proj",
        ],
        check=True,
    )
    print(
        vm.run(
            "dev",
            "cd proj && mvn -q -B test-compile >/dev/null 2>&1; echo compile_exit=$?",
        ),
        flush=True,
    )
    sock = "unix://$XDG_RUNTIME_DIR/podman/podman.sock"
    cases = [
        ("Docker right after install, nothing started", "", ""),
        (
            "Docker (docker group), socket started as after a reboot",
            "",
            "sudo systemctl start docker.socket",
        ),
        (
            "rootless Podman only, no configuration",
            "",
            "sudo systemctl stop docker.socket docker.service",
        ),
        (
            "rootless Podman, DOCKER_HOST",
            f"DOCKER_HOST={sock}",
            "systemctl --user enable --now podman.socket",
        ),
        (
            "rootless Podman, DOCKER_HOST + Ryuk disabled",
            f"DOCKER_HOST={sock} TESTCONTAINERS_RYUK_DISABLED=true",
            "",
        ),
    ]
    for label, env, prep in cases:
        print(f"--- {label}", flush=True)
        if prep:
            vm.run("op" if prep.startswith("sudo") else "dev", prep)
        print(
            "  docker.socket: "
            + vm.run(
                "op",
                "systemctl is-enabled docker.socket; systemctl is-active docker.socket | head -1",
            ),
            flush=True,
        ) if "docker" in label.lower() else None
        t = time.time()
        print(
            vm.run(
                "dev",
                f"cd proj && env {env} timeout 300 mvn -B test >/tmp/mvn.log 2>&1; echo mvn_exit=$?; "
                "grep -E 'Tests run: 1,|Could not find a valid' /tmp/mvn.log | sort -u | head -2",
            )
            + f"  ({time.time() - t:.0f}s)",
            flush=True,
        )
