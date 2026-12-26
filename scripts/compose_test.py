#!/usr/bin/env python3
"""Run one Compose project through each engine/frontend pairing in a systemd sandbox.

Usage: compose_test.py SANDBOX_IMAGE   (dpd-fedora45 | dpd-ubuntu2604)
"""

import sys
import time
from pathlib import Path

from sandbox import Sandbox

fixture = Path(__file__).resolve().parent.parent / "fixtures/compose"

with Sandbox(sys.argv[1], mounts=[(fixture, "/fixture")]) as sb:
    print(
        sb.root(
            "grep ^PRETTY /etc/os-release; systemctl is-system-running; "
            + "rpm -q moby-engine docker-compose podman podman-compose 2>/dev/null"
            + " || dpkg-query -W docker.io docker-compose-v2 podman podman-compose"
        )
    )
    print(
        sb.dev(
            "cp -r /fixture proj; systemctl --user start podman.socket; systemctl"
            + " --user is-active podman.socket"
        )
    )
    sock = f"unix:///run/user/{sb.uid}/podman/podman.sock"
    cases = [
        (
            "docker compose on rootful Docker (docker group)",
            "docker compose",
            "--wait",
            "ps -a",
        ),
        ("podman-compose on rootless Podman", "podman-compose", "", "ps"),
        (
            "docker compose on rootless Podman socket",
            f"env DOCKER_HOST={sock} docker compose",
            "--wait",
            "ps -a",
        ),
    ]
    for label, c, wait, ps in cases:
        p = "cd proj && export COMPOSE_PROJECT_NAME=p; "
        print(f"--- {label}")
        print(sb.dev(p + f"{c} version 2>&1 | tail -1"))
        t = time.time()
        out = sb.dev(
            p
            + (
                f"timeout 180 {c} up -d {wait} >/tmp/up.log 2>&1; echo up_exit=$?; tail"
                " -4 /tmp/up.log"
            )
        )
        print(out.splitlines()[0] + f" after {time.time() - t:.0f}s")
        if not out.startswith("up_exit=0"):
            print("  " + "\n  ".join(out.splitlines()[1:]))
        time.sleep(3)
        print(sb.dev(p + f"{c} {ps} 2>&1"))
        print(sb.dev(p + f"{c} logs app 2>&1 | grep -E 'PING|SECRET'"))
        print(sb.dev(p + f"{c} down -v >/dev/null 2>&1; echo down_exit=$?"))
    print("--- what `podman compose` delegates to")
    print(sb.dev("podman compose version 2>&1 | head -2"))
