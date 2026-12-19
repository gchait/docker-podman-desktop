#!/usr/bin/env python3
"""What Universal Blue images preinstall. Pulled with Podman inside a sandbox, because the host's Docker 26.1.5
panics decoding their zstd layers."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sandbox import Sandbox

IMAGES = [
    "ghcr.io/ublue-os/bazzite:stable",
    "ghcr.io/ublue-os/aurora:stable",
    "ghcr.io/ublue-os/aurora-dx:stable",
    "ghcr.io/ublue-os/bluefin-dx:stable",
]
PROBE = (
    "grep -E '^(PRETTY|VERSION)=' /etc/os-release; "
    "rpm -q podman podman-compose moby-engine docker-ce docker-ce-cli docker-compose-plugin docker-compose "
    "toolbox distrobox containerd.io 2>&1 | grep -v 'is not installed'; "
    "for u in docker.service docker.socket podman.socket; do printf '%s=%s ' $u $(systemctl is-enabled $u 2>&1 | head -1); done; echo"
)

with Sandbox("dpd-fedora45") as sb:
    for img in IMAGES:
        print(f"=== {img}")
        print(
            sb.root(
                f"podman pull -q {img} >/dev/null 2>&1 || echo pull failed; "
                f'podman run --rm --cgroups=disabled --entrypoint /bin/bash {img} -c "{PROBE}" 2>&1; '
                f"podman rmi -f {img} >/dev/null 2>&1"
            )
        )
