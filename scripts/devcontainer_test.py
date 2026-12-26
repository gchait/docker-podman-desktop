#!/usr/bin/env python3
"""Bring up one dev container (image + Feature + postCreate in the bind-mounted
workspace) with @devcontainers/cli against rootful Docker and rootless Podman, and
report who owns the file the container wrote.

Usage: devcontainer_test.py SANDBOX_IMAGE
"""

import sys
import time
from pathlib import Path

from sandbox import Sandbox

fixture = Path(__file__).resolve().parent.parent / "fixtures/devcontainer"

with Sandbox(sys.argv[1], mounts=[(fixture, "/fixture")]) as sb:
    print(sb.root("grep ^PRETTY /etc/os-release"))
    print(
        sb.dev(
            "npm config set prefix ~/.npm-global >/dev/null; npm install -g"
            + " --silent @devcontainers/cli@0.91.0 >/dev/null 2>&1;"
            + " ~/.npm-global/bin/devcontainer --version"
        )
    )
    cases = [
        ("rootful Docker (docker group)", ""),
        ("rootless Podman (--docker-path podman)", "--docker-path podman"),
    ]
    for label, flag in cases:
        print(f"--- {label}")
        print(sb.dev("rm -rf proj; cp -r /fixture proj"))
        t = time.time()
        out = sb.dev(
            f"timeout 900 ~/.npm-global/bin/devcontainer up {flag}"
            + " --workspace-folder proj >/tmp/dc.log 2>&1; echo up_exit=$?; grep -o"
            + " '\"outcome\":\"[a-z]*\"' /tmp/dc.log | tail -1; grep -iE 'error'"
            + " /tmp/dc.log | tail -3"
        )
        print(out + f"\n  (took {time.time() - t:.0f}s)")
        print(
            "  userns flags the CLI passed: "
            + (
                sb.dev(
                    "grep -oE -- '--userns[= ][^ ]*' /tmp/dc.log | sort -u | tr"
                    + " '\\n' ' '"
                )
                or "none"
            )
        )
        print(
            sb.dev(
                f"~/.npm-global/bin/devcontainer exec {flag} --workspace-folder"
                + " proj sh -c 'id; node --version; touch"
                + " /workspaces/proj/created-by-exec' 2>&1 | tail -3"
            )
        )
        print("host view of workspace files:")
        print(
            sb.dev(
                "stat -c '  %n owner=%U(%u)' proj/created-in-container"
                + " proj/created-by-exec 2>&1; rm -f proj/created-by-exec 2>&1 | sed"
                + " 's/^/  delete as dev: /'"
            )
        )
        cleanup = "docker" if not flag else "podman"
        _ = sb.dev(f"{cleanup} ps -aq | xargs -r {cleanup} stop -t 1 >/dev/null 2>&1")
