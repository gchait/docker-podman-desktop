"""The rootless Quadlet unit the tests start: q.service, running an Alpine container."""

UNIT = """[Container]
Image=docker.io/library/alpine:3.20
Exec={command}

[Service]
{service}

[Install]
WantedBy=default.target
"""


def install_unit(command: str = "sleep infinity", service: str = "") -> str:
    """A shell command that writes the unit for the current user and (re)starts it."""
    return (
        (
            "mkdir -p ~/.config/containers/systemd && cat >"
            " ~/.config/containers/systemd/q.container <<'EOF'\n"
        )
        + UNIT.format(command=command, service=service)
        + "EOF\nsystemctl --user daemon-reload && systemctl --user restart q.service"
    )
