#!/usr/bin/env python3
"""Does a rootless Quadlet unit start at boot without lingering? Reboot with linger off,
check before and after the user's systemd manager starts (which a login does via
pam_systemd)."""

import sys
import time

from quadlet import install_unit
from sandbox import Sandbox

with Sandbox(sys.argv[1]) as sb:
    print(sb.root("grep ^PRETTY /etc/os-release"))
    _ = sb.dev(install_unit())
    print("before reboot: q.service " + sb.dev("systemctl --user is-active q.service"))
    print(
        "linger: "
        + sb.root(
            "loginctl disable-linger dev; ls /var/lib/systemd/linger/ | tr '\\n' '"
            + " '; echo '(empty = off)'"
        )
    )
    sb.reboot()
    time.sleep(20)
    print(
        f"after boot, nobody logged in: user@{sb.uid}.service "
        + sb.root(f"systemctl is-active user@{sb.uid}.service")
        + "; systemd-q container "
        + sb.dev(
            "podman ps -a --filter name=systemd-q --format '{{.State}}' | grep . ||"
            + " echo absent"
        )
    )
    _ = sb.root(
        f"systemctl start user@{sb.uid}.service"
    )  # what pam_systemd does at login
    elapsed = 0
    for checkpoint in (15, 30, 60):
        time.sleep(checkpoint - elapsed)
        elapsed = checkpoint
        print(
            f"{checkpoint}s after the user manager starts (login): q.service "
            + sb.dev("systemctl --user is-active q.service")
            + "; container "
            + sb.dev("podman ps -a --filter name=systemd-q --format '{{.State}}'")
        )
    print(sb.dev("journalctl --user -u q.service --no-pager 2>/dev/null | tail -5"))
    print("linger on, reboot again:")
    _ = sb.root("loginctl enable-linger dev")
    sb.reboot()
    time.sleep(20)
    print(
        f"after boot, nobody logged in: user@{sb.uid}.service "
        + sb.root(f"systemctl is-active user@{sb.uid}.service")
        + "; q.service "
        + sb.dev("systemctl --user is-active q.service")
    )
