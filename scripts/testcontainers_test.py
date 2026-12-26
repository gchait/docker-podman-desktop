#!/usr/bin/env python3
"""Run one Testcontainers (Java) Postgres test against rootful Docker and rootless
Podman, with Ryuk on and off.

Usage: testcontainers_test.py SANDBOX_IMAGE
"""

import sys
import time
from pathlib import Path

from sandbox import Sandbox

fixture = Path(__file__).resolve().parent.parent / "fixtures/testcontainers"

with Sandbox(sys.argv[1], mounts=[(fixture, "/fixture")]) as sb:
    print(sb.root("grep ^PRETTY /etc/os-release; java -version 2>&1 | head -1"))
    print(
        sb.dev(
            "systemctl --user start podman.socket; cp -r /fixture proj; cd proj; "
            + "mvn -q -B dependency:go-offline >/dev/null 2>&1; echo deps_exit=$?"
        )
    )
    sock = f"/run/user/{sb.uid}/podman/podman.sock"
    cases = [
        ("rootful Docker (docker group), defaults", ""),
        ("rootless Podman, DOCKER_HOST only", f"DOCKER_HOST=unix://{sock}"),
        (
            "rootless Podman, DOCKER_HOST + socket override",
            f"DOCKER_HOST=unix://{sock} TESTCONTAINERS_DOCKER_SOCKET_OVERRIDE={sock}",
        ),
        (
            "rootless Podman, DOCKER_HOST + Ryuk disabled",
            f"DOCKER_HOST=unix://{sock} TESTCONTAINERS_RYUK_DISABLED=true",
        ),
        ("rootless Podman only, no configuration (Docker stopped)", "STOP_DOCKER"),
    ]
    for label, env in cases:
        print(f"--- {label}")
        if env == "STOP_DOCKER":
            _ = sb.root("systemctl stop docker.socket docker.service")
            env = ""
        t = time.time()
        out = sb.dev(
            f"cd proj; env {env} timeout 300 mvn -B test >/tmp/mvn.log 2>&1; echo"
            + " mvn_exit=$?; grep -E 'Tests run:|ENGINE=|BUILD (SUCCESS|FAILURE)'"
            + " /tmp/mvn.log | sort -u | head -4; grep -iE 'ryuk|Could not find a"
            + " valid Docker|permission denied|Exception:' /tmp/mvn.log | sort -u |"
            + " head -4"
        )
        print(out + f"\n  (took {time.time() - t:.0f}s)")
        time.sleep(10)
        left = sb.dev(
            "podman ps -a --format '{{.Image}} {{.Status}}' 2>/dev/null; docker ps"
            + " -a --format '{{.Image}} {{.Status}}' 2>/dev/null"
        )
        print(
            "  containers left behind 10s later: "
            + (left.replace("\n", "; ") or "none")
        )
        _ = sb.dev(
            "podman rm -af >/dev/null 2>&1; docker ps -aq | xargs -r docker rm -f"
            + " >/dev/null 2>&1"
        )
