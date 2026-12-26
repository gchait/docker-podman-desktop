"""Boot a disposable systemd sandbox (dpd-fedora45 / dpd-ubuntu2604) and run commands in
it as root or as 'dev'."""

import shlex
import subprocess
import time
from collections.abc import Iterable
from pathlib import Path
from typing import final


@final
class Sandbox:
    def __init__(self, image: str, mounts: Iterable[tuple[Path, str]] = ()) -> None:
        self.name = f"dpd-{int(time.time() * 1000)}"
        args = [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            self.name,
            "--privileged",
            "--cgroupns=private",
            "--tmpfs",
            "/run",
            "--tmpfs",
            "/tmp",
            "-v",
            "/var/lib/docker",
            "-v",
            "/var/lib/containerd",
            "-v",
            "/var/lib/containers",
            "-v",
            "/home",
            "-v",
            "/var/tmp",
        ]
        for src, dst in mounts:
            args += ["-v", f"{src}:{dst}:ro"]
        _ = subprocess.run(args + [image], check=True, capture_output=True)
        self.wait_booted()
        # A real desktop has no container marker; tools such as Testcontainers change
        # behavior when they see one.
        _ = self.root(
            "unlink /.dockerenv; systemctl start docker.service; systemctl start"
            + " user@$(id -u dev).service"
        )
        self.uid = self.root("id -u dev")

    def wait_booted(self) -> None:
        for _ in range(60):
            state = self.root("systemctl is-system-running 2>/dev/null")
            if state in ("running", "degraded"):
                break
            time.sleep(1)

    def reboot(self) -> None:
        _ = subprocess.run(
            ["docker", "restart", "-t", "5", self.name], check=True, capture_output=True
        )
        self.wait_booted()

    def root(self, script: str) -> str:
        r = subprocess.run(
            ["docker", "exec", self.name, "bash", "-c", script],
            check=False,
            capture_output=True,
            text=True,
        )
        return (r.stdout + r.stderr).strip()

    def dev(self, script: str) -> str:
        env = (
            f"export XDG_RUNTIME_DIR=/run/user/{self.uid}"
            f" DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/{self.uid}/bus; cd ~; "
        )
        out = self.root(f"runuser -l dev -c {shlex.quote(env + script)}")
        return "\n".join(
            l for l in out.splitlines() if "is not a shared mount" not in l
        )

    def ip(self) -> str:
        return subprocess.run(
            ["docker", "inspect", "-f", "{{.NetworkSettings.IPAddress}}", self.name],
            check=False,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def stop(self) -> None:
        _ = subprocess.run(
            ["docker", "stop", "-t", "3", self.name], check=False, capture_output=True
        )

    def __enter__(self) -> "Sandbox":
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()
