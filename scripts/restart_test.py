#!/usr/bin/env python3
"""Which long-running containers come back after a crash and after a reboot: Docker
restart policy, rootless Podman restart policy, and a rootless Quadlet unit. Uses only
what the packages enable by default.

Usage: restart_test.py SANDBOX_IMAGE
"""

import sys
import time

from quadlet import install_unit
from sandbox import Sandbox


def states(sb: Sandbox) -> str:
    # Read the daemon's state before any docker CLI call: the socket unit would start it
    # on first use.
    svc = sb.root("systemctl is-active docker.service")
    d = sb.root(
        "docker ps -a --format '{{.Names}}={{.State}}' 2>&1 | tr '\\n' ' '; "
        + "printf 'restarts=%s' $(docker inspect -f '{{.RestartCount}}' d-unless)"
    )
    p = sb.dev(
        "podman ps -a --format '{{.Names}}={{.State}}' 2>&1 | tr '\\n' ' '; "
        + "printf 'restarts=%s' $(podman inspect -f '{{.RestartCount}}' p-always)"
    )
    q = sb.dev(
        "printf '%s NRestarts=%s' $(systemctl --user is-active q.service)"
        + " $(systemctl --user show -P NRestarts q.service)"
    )
    return (
        f"  docker.service before any docker call: {svc}\n  docker: {d}\n  podman:"
        f" {p}\n  quadlet q.service: {q}"
    )


with Sandbox(sys.argv[1]) as sb:
    print(sb.root("grep ^PRETTY /etc/os-release"))
    print(
        "unit enablement as packaged: "
        + sb.root(
            "for u in docker.service docker.socket podman.socket"
            + " podman-restart.service; do printf '%s=%s ' $u $(systemctl is-enabled"
            + " $u 2>&1); done"
        )
    )
    print(
        "user units as packaged: "
        + sb.dev(
            "for u in podman.socket podman-restart.service; do printf '%s=%s ' $u"
            + " $(systemctl --user is-enabled $u 2>&1); done"
        )
    )
    _ = sb.root(
        "docker run -d -q --name d-unless --restart unless-stopped"
        + " docker.io/library/alpine:3.20 sleep infinity >/dev/null"
    )
    _ = sb.dev(
        "podman run -d -q --name p-always --restart always"
        + " docker.io/library/alpine:3.20 sleep infinity >/dev/null"
    )
    _ = sb.dev(install_unit(service="Restart=always"))
    time.sleep(5)
    print("--- started\n" + states(sb))

    pids = {
        "docker d-unless": sb.root("docker inspect -f '{{.State.Pid}}' d-unless"),
        "podman p-always": sb.dev("podman inspect -f '{{.State.Pid}}' p-always"),
        "quadlet q": sb.dev("podman inspect -f '{{.State.Pid}}' systemd-q"),
    }
    print("--- crash: SIGKILL to each container's main process, then 20s")
    for pid in pids.values():
        _ = sb.root(f"kill -9 {pid}")
    time.sleep(20)
    print(states(sb))

    print("--- reboot: restart the sandbox, start nothing by hand, wait 30s after boot")
    sb.reboot()
    time.sleep(30)
    print(states(sb))
