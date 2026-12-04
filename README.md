# Docker or Podman on a Linux desktop: research notes

Measurements behind the guyc.at post [Docker or Podman on a Linux desktop?](https://guyc.at/blog/docker-podman-desktop/).
Raw output is in `results/`, and every number below comes from those files. All tests ran on December 3 and 4, 2026,
inside disposable privileged containers and QEMU/KVM virtual machines on a WSL2 host (kernel 6.18), so the host itself
was never changed. Install from each distribution's own repositories unless stated otherwise.

## Layout

- `scripts/`: what was run. Paths resolve relative to the repo. `sandbox.py` boots a systemd sandbox from
  `sandbox/*/Dockerfile` (images `dpd-fedora45`, `dpd-ubuntu2604`, built with
  `docker build -t dpd-fedora45 sandbox/fedora45` etc.). `vm.py` boots the VMs.
- `fixtures/`: the Compose project, dev container and Testcontainers project used in the tests.
- `results/`: raw output, one file per test, each starting with its UTC timestamp.
- `vm/`: not in git. Recreate before running the VM scripts:
  - `vm/keys/id_ed25519`: `ssh-keygen -q -t ed25519 -N '' -f vm/keys/id_ed25519`
  - `vm/images/`: `Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2` from
    download.fedoraproject.org/pub/fedora/linux/releases/45/Cloud/x86_64/images/ and
    `resolute-server-cloudimg-amd64.img` from cloud-images.ubuntu.com/resolute/current/, each checked against the
    published checksum file.

## Existing coverage (December 2026)

Generic comparisons, none desktop-specific and none measured: Linux Journal (Aug 2025), dev.to/pockit (Feb 2026,
unsourced benchmark numbers), TheServerSide (Feb 2024), Codersera (Jun 2026, servers). None covers distribution
packaging, the firewall interaction, dev containers, Testcontainers or reboot behavior. linuxize returned 403 and
tech-insider 410. Separately documented: the docker group equals root (Tecmint, Linux Handbook) and Docker bypassing
ufw/firewalld (docs.docker.com/engine/network/packet-filtering-firewalls/).

## Findings

### Versions in each distribution's own repositories (`repo-versions.txt`, `upstream-latest.txt`)

Upstream on December 3: Docker Engine 29.10.1, Compose 5.8.1, Podman 6.2.1, podman-compose 1.6.0.

| Distribution     | Docker               | Compose                     | Podman | podman-compose |
| ---------------- | -------------------- | --------------------------- | ------ | -------------- |
| Fedora 45        | 29.9.3 (moby-engine) | 5.8.0                       | 6.2.1  | 1.6.0          |
| Fedora 44        | 29.9.3               | 5.7.1                       | 5.8.9  | 1.6.0          |
| Ubuntu 26.04 LTS | 29.1.3 (docker.io)   | 2.40.3 (docker-compose-v2)  | 5.7.0  | 1.5.0          |
| Ubuntu 26.10     | 29.7.2               | 2.40.3                      | 5.8.6  | 1.6.0          |
| Debian 13        | 26.1.5               | 2.26.1 (docker-compose)     | 5.4.2  | 1.3.0          |
| Tumbleweed       | 29.9.2               | 5.8.1                       | 6.2.0  | not packaged   |
| Arch             | 29.10.1              | 5.8.1                       | 6.2.1  | 1.6.0          |

Ubuntu (`misc-checks.txt`, apt `Section`): podman, podman-compose and docker-compose-v2 are in `universe` on both;
docker.io is in `universe` on 26.04 and `main` on 26.10.

### Preinstalled on image-based desktops (`atomic-defaults.txt`, `ublue-defaults.txt`)

Fedora Kinoite 45 and Silverblue 45 (builds 45.20261203.0): podman 6.2.1 and toolbox 0.4, no Docker. Bluefin
(45.20261201): podman 6.2.1, toolbox 0.3, distrobox 1.8.2.5, no Docker. Bazzite (45.20261203) and Aurora
(45.20261201.1): podman 6.2.1 and distrobox, Aurora also toolbox, no Docker. Aurora-DX and Bluefin-DX, the developer
variants, add Docker's own packages: docker-ce 29.10.1, docker-compose-plugin 5.8.1 and containerd.io 2.4.2, plus
podman-compose 1.6.0. Bluefin-DX enables `docker.socket` and `podman.socket` (wants symlinks, plus an
`enable docker.socket` preset), so Docker there starts on first use, not at boot.

### The docker group is root (`docker-group.txt`, Fedora 45, moby-engine 29.9.3, podman 6.2.1)

A user in the `docker` group ran `docker run -v /etc:/host-etc alpine touch /host-etc/...` and created a root-owned
file in `/etc`. The same user with rootless Podman got "Permission denied".

### Published ports and the host firewall (`firewall-*.txt`)

Probe from a sibling machine to ports published by each engine, with the firewall denying incoming traffic. Control:
every port answered with the firewall off (ufw) or the interface in the `trusted` zone (firewalld).

| Firewall (distribution default)               | Host process | Docker rootful | Podman rootful | Podman rootless |
| --------------------------------------------- | ------------ | -------------- | -------------- | --------------- |
| ufw, deny incoming (Ubuntu 26.04)             | blocked      | **reachable**  | blocked        | blocked         |
| firewalld `public` (Fedora non-desktop, etc.) | blocked      | **reachable**  | **reachable**  | blocked         |
| firewalld `FedoraWorkstation`                 | reachable    | reachable      | reachable      | reachable       |

- ufw ships disabled: `/etc/ufw/ufw.conf` has `ENABLED=no` as packaged (Ubuntu 26.04, ufw 0.36.2).
- Fedora's firewalld scriptlet links `firewalld-workstation.conf` (DefaultZone=FedoraWorkstation) when `VARIANT_ID` is
  workstation, silverblue, kde or kinoite. That zone opens TCP and UDP 1025-65535 (`fedora-firewall-defaults.txt`), so
  on Fedora desktops every published port above 1024 is reachable whatever the engine.
- Rootless Podman publishes through pasta, a userspace listener, so the INPUT rules apply.
- Neither Fedora 45 nor Ubuntu 26.04 overrides `net.ipv4.ip_unprivileged_port_start` in sysctl.d (`misc-checks.txt`),
  so the kernel default (1024, per the kernel ip-sysctl docs) keeps rootless Podman off ports
  below 1024. Not measurable in the sandbox: Docker sets that sysctl to 0 inside its containers.

### Compose (`compose-*.txt`)

One project with a healthcheck-gated `depends_on`, a profile, a file secret, service DNS and a named volume. All pass
on Fedora 45 and Ubuntu 26.04: `docker compose` on Docker, `podman-compose` on rootless Podman, and `docker compose`
against rootless Podman's socket. `podman compose` delegates to the docker-compose plugin when it's installed. Through
Podman's socket, `docker compose ps` doesn't show "(healthy)", though `--wait` still waits for health. Container names
differ: `p-db-1` (docker compose) vs `p_db_1` (podman-compose).

### Dev containers (`devcontainer-*.txt`, @devcontainers/cli 0.91.0)

Image plus the Node Feature (needs a build) plus a postCreate command. Passes on Docker and rootless Podman
(`--docker-path podman`) on Fedora 45 and Ubuntu 26.04. Files written in the workspace from the container are owned by
the desktop user in all four runs; for Podman the CLI passes `--userns=keep-id` itself.

### Testcontainers (`testcontainers-*.txt`, testcontainers-java 2.0.5, PostgreSQL module)

| Setup                                        | Fedora 45 | Ubuntu 26.04 |
| -------------------------------------------- | --------- | ------------ |
| Docker, defaults                             | pass      | pass         |
| Rootless Podman, `DOCKER_HOST` only (Ryuk on) | pass      | pass         |
| Rootless Podman + socket override            | pass      | pass         |
| Rootless Podman, Ryuk disabled               | pass      | pass         |
| Rootless Podman only, no configuration       | fail: "Could not find a valid Docker environment" | same |

So a Podman-only desktop needs `systemctl --user enable --now podman.socket` and
`DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock`; nothing else.

### Crash and reboot (`restart-*.txt`)

| Unit enablement as packaged | Fedora 45 | Ubuntu 26.04 |
| --------------------------- | --------- | ------------ |
| docker.service              | disabled  | enabled      |
| docker.socket               | enabled   | enabled      |
| podman.socket (user)        | disabled  | disabled     |
| podman-restart.service      | disabled  | disabled     |

- After SIGKILL of the container's main process, all three came back: Docker `--restart unless-stopped`, rootless
  Podman `--restart always`, and a rootless Quadlet unit with `Restart=always` (restart counters went to 1).
- After a reboot: Quadlet came back on both. Podman's `--restart always` container stayed exited on both, because
  `podman-restart.service` isn't enabled. On Fedora `docker.service` was inactive after boot, so Docker's
  `unless-stopped` container stays down until the first `docker` command socket-activates the daemon; on Ubuntu the
  daemon starts at boot and the container comes back.

## Sandbox caveats (not desktop behavior)

- Nested storage needs volumes for `/var/lib/docker`, `/var/lib/containerd`, `/var/lib/containers`, `/var/tmp`.
- Fedora's layered image lacks file capabilities on `newuidmap`/`newgidmap`; the Dockerfile restores them.
- Rootful Podman without systemd needed `--cgroups=disabled` (firewall tests only).
- `/.dockerenv` is removed at boot: Testcontainers otherwise reaches published ports through a gateway address instead
  of localhost and times out against rootless Podman.
- The host's Debian 13 Docker 26.1.5 panics in its zstd decoder pulling Universal Blue images
  (`journalctl -u docker`, "startStreamDecoder"), so those were pulled with Podman inside a sandbox.

## Sources opened and checked (December 4, 2026)

- docs.docker.com/engine/network/packet-filtering-firewalls/ : Docker routes container traffic in the `nat` table,
  "diverted before it reaches the INPUT and OUTPUT chains that ufw uses"; with firewalld it "creates a firewalld zone
  called docker, with target ACCEPT".
- docs.docker.com/desktop/setup/install/linux/ : "Docker Desktop on Linux runs a Virtual Machine (VM)"; "requires KVM
  support"; paid subscription for "more than 250 employees or more than $10 million USD in annual revenue".
- docs.docker.com/subscription/desktop-license/ : free for "fewer than 250 employees AND less than $10 million".
- java.testcontainers.org/supported_docker_environment/ : Podman needs
  `DOCKER_HOST=unix://${XDG_RUNTIME_DIR}/podman/podman.sock`, and for rootless Podman it says to set
  `TESTCONTAINERS_RYUK_DISABLED=true`. Measured here, Ryuk worked with rootless Podman 6.2.1 and 5.7.0, so that advice
  is stricter than needed on these versions.
- docs.podman.io podman-run(1), `--restart`: "Podman provides a systemd unit file, podman-restart.service, which
  restarts containers after a system reboot"; in systemd services, use systemd's restart instead.
- docs.podman.io podman-systemd.unit(5): rootless Quadlet files live in `~/.config/containers/systemd/`, are "read
  during boot" and generate services; the generator applies `[Install]` "in the same way systemctl enable does".
- docs.kernel.org/networking/ip-sysctl.html : `ip_unprivileged_port_start` "Default: 1024".

## Not measured here

Docker Desktop for Linux (runs a VM; license terms) needs a GUI install: cite docs.docker.com instead.

## Review round 1 (December 4, 2026)

- Versions refreshed (`repo-versions-2026-12-04.txt`, `upstream-latest-2026-12-04.txt`): Fedora 45 moby-engine is now
  29.10.1; Tumbleweed packages podman-compose 1.6.0 as `python313-podman-compose` and `python314-podman-compose`.
- Fedora's rootless Docker scripts come from `moby-engine-rootless-extras`, not `moby-engine`.
- Compose has no v3 or v4: the v5.0.0 release notes say both were skipped, and docs.docker.com/compose/intro/history/
  says v5 is "functionally identical to Compose v2", with a Go SDK as its main addition.
- Lingering (`linger-*.txt`, `linger-diag-fedora45.txt`): the sandbox image pre-enables linger for `dev`, so the earlier
  Quadlet "Running" after reboot was with linger on. With linger off, the user manager is inactive at boot and the
  Quadlet container stays "created"; it starts once the user manager starts (a login). With linger on, it runs at boot.
  loginctl(1): with lingering "a user manager is spawned for the user at boot and kept around after logouts".
- ufw and rootful Podman (`firewall-diag.txt`): ufw's "deny (routed)" sets FORWARD policy DROP; netavark's nft rules
  don't override it. `ufw default allow routed` made rootful Podman reachable. Docker adds jumps to its own chains at
  the start of FORWARD (docs.docker.com/engine/network/firewall-iptables/).
- firewalld public and rootful Podman (`firewall-diag-firewalld.txt`): still reachable after removing 10.88.0.0/16 from
  the trusted zone and after removing `<forward/>` from public; podman0 is in no zone. Cause not found.
- Still sandbox-limited: rootless binding below 1024 (Docker sets the sysctl to 0 in containers), a real login session,
  and firewalld as an installed service. A QEMU VM (qemu-system-x86_64 is installed, /dev/kvm exists) would cover them.

## VM verification (December 4, 2026)

`scripts/vm.py` boots Fedora 45 Cloud (swapped to the Workstation release identity before installing firewalld, so the
firewalld scriptlet picks the Workstation zone) and Ubuntu 26.04 cloud images under QEMU/KVM (`sudo` for /dev/kvm),
images in `vm/images` checked against the published SHA256 sums. Ubuntu has an `admin` system group, so the sudo user
is `op`. Results: `vm-*.txt`.

- Real sysctl `ip_unprivileged_port_start` = 1024 on both; rootless `-p 80:80` fails: "pasta failed ... Listen failed
  for HOST TCP port */80: Permission denied".
- Fedora as installed: firewalld enabled, `firewalld.conf -> firewalld-workstation.conf`, zone FedoraWorkstation with
  1025-65535 open. Ubuntu: `ufw status` inactive as installed.
- Firewall probes match the sandbox table, plus: rootless Podman on port 1024 is blocked under FedoraWorkstation.
- Rootful Podman: reachable through both firewalld zones and blocked by ufw (FORWARD DROP), with or without Docker
  installed, as long as Podman enabled IP forwarding first. When Docker started first (it enabled forwarding), the
  FORWARD policy became DROP and rootful Podman was unreachable even with firewalld stopped (`vm-fedora45.txt`,
  `vm-fedora45-debug.txt`, `vm-rootful-podman-*.txt`).
- Reboot table and linger confirmed with real ssh logins on both distributions.
- Testcontainers on Fedora: right after installing moby-engine, `docker.socket` is enabled but not started, so Docker
  isn't found until a reboot or a manual start; otherwise as in the sandbox (`vm-testcontainers-fedora45.txt`).
- The Fedora mirror served podman 6.1.3 on some runs (stale metadata); `--refresh` gave 6.2.1.
- Logout (`vm-logout-fedora45.txt`, Fedora 45, systemd 262, KillUserProcesses unset = no): without linger, 30 s after
  dev's last session ended, user@ was inactive and both a Quadlet container and a plain `podman run -d` container were
  gone; with linger, user@ stayed active and both kept running.
