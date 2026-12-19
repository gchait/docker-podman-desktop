#!/usr/bin/env python3
"""Does a rootless Quadlet unit start at boot without lingering? Reboot with linger off, check before and after
the user's systemd manager starts (which a login does via pam_systemd)."""

import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sandbox import Sandbox

QUADLET = "[Container]\nImage=docker.io/library/alpine:3.20\nExec=sleep infinity\n\n[Install]\nWantedBy=default.target\n"

with Sandbox(sys.argv[1]) as sb:
    print(sb.root("grep ^PRETTY /etc/os-release"))
    sb.dev(
        "mkdir -p ~/.config/containers/systemd && cat > ~/.config/containers/systemd/q.container <<'EOF'\n"
        + QUADLET
        + "EOF\nsystemctl --user daemon-reload && systemctl --user start q.service"
    )
    print("before reboot: q.service " + sb.dev("systemctl --user is-active q.service"))
    print(
        "linger: "
        + sb.root(
            "loginctl disable-linger dev; ls /var/lib/systemd/linger/ | tr '\\n' ' '; echo '(empty = off)'"
        )
    )
    subprocess.run(
        ["docker", "restart", "-t", "5", sb.name], check=True, capture_output=True
    )
    for _ in range(60):
        if sb.root("systemctl is-system-running 2>/dev/null") in (
            "running",
            "degraded",
        ):
            break
        time.sleep(1)
    time.sleep(20)
    print(
        f"after boot, nobody logged in: user@{sb.uid}.service "
        + sb.root(f"systemctl is-active user@{sb.uid}.service")
        + "; systemd-q container "
        + sb.dev(
            "podman ps -a --filter name=systemd-q --format '{{.State}}' | grep . || echo absent"
        )
    )
    sb.root(f"systemctl start user@{sb.uid}.service")  # what pam_systemd does at login
    for wait in (15, 30, 60):
        time.sleep(wait - (0 if wait == 15 else (15 if wait == 30 else 30)))
        print(
            f"{wait}s after the user manager starts (login): q.service "
            + sb.dev("systemctl --user is-active q.service")
            + "; container "
            + sb.dev("podman ps -a --filter name=systemd-q --format '{{.State}}'")
        )
    print(sb.dev("journalctl --user -u q.service --no-pager 2>/dev/null | tail -5"))
    print("linger on, reboot again:")
    sb.root("loginctl enable-linger dev")
    subprocess.run(
        ["docker", "restart", "-t", "5", sb.name], check=True, capture_output=True
    )
    for _ in range(60):
        if sb.root("systemctl is-system-running 2>/dev/null") in (
            "running",
            "degraded",
        ):
            break
        time.sleep(1)
    time.sleep(20)
    print(
        f"after boot, nobody logged in: user@{sb.uid}.service "
        + sb.root(f"systemctl is-active user@{sb.uid}.service")
        + "; q.service "
        + sb.dev("systemctl --user is-active q.service")
    )
