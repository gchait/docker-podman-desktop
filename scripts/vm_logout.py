#!/usr/bin/env python3
"""Fedora 45 VM: do rootless containers (a Quadlet unit and a plain `podman run -d`)
keep running after the user's last session ends, with and without lingering? Observed as
root from another account."""

import time

from quadlet import install_unit
from vm import IMAGES, VM

with VM("logout-fedora", IMAGES["fedora"]) as vm:
    print(
        vm.root(
            "dnf -y -q --refresh install podman >/dev/null 2>&1; rpm -q podman"
            + " systemd; grep -E '^#?KillUserProcesses' /etc/systemd/logind.conf"
            + " /usr/lib/systemd/logind.conf 2>/dev/null"
        ),
        flush=True,
    )
    uid = vm.root("id -u dev")
    for linger in ("disable", "enable"):
        _ = vm.root(f"loginctl {linger}-linger dev")
        _ = vm.run(
            "dev",
            install_unit("sleep 1001")
            + (
                "; podman rm -f adhoc >/dev/null 2>&1; podman run -d -q --name adhoc"
                " docker.io/library/alpine:3.20 sleep 1002 >/dev/null"
            ),
        )
        time.sleep(3)
        print(
            f"--- linger {linger}d, dev logged in: "
            + vm.root(
                f"systemctl is-active user@{uid}.service; pgrep -u dev -a -x sleep"
                + " | tr '\\n' ' '"
            ),
            flush=True,
        )
        time.sleep(
            30
        )  # dev's ssh session has ended; give logind and the user manager time to act
        print(
            "    30s after dev's last session ended: sessions="
            + vm.root("loginctl list-sessions --no-legend | grep -c ' dev '")
            + f" user@{uid}="
            + vm.root(f"systemctl is-active user@{uid}.service")
            + " processes: "
            + (vm.root("pgrep -u dev -a -x sleep | tr '\\n' ' '") or "none"),
            flush=True,
        )
