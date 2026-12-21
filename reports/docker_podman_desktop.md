# Details behind the post

[The post](https://guyc.at/blog/docker-podman-desktop/) has the findings. This file has
what the post leaves out, with the files in `results/` that each part comes from.

## How the tests ran

The tests ran on December 3 and 4, 2026, on a WSL2 host with kernel 6.18, in disposable
privileged containers and QEMU/KVM virtual machines, so the host itself never changed.
Packages came from each distribution's own repositories unless a section says otherwise.

`scripts/sandbox.py` boots a container with systemd from `sandbox/*/Dockerfile`,
standing in for a Fedora 45 or Ubuntu 26.04 desktop. `scripts/vm.py` boots the Fedora 45
Cloud and Ubuntu 26.04 cloud images. The Fedora VM switches to the Workstation release
identity before installing firewalld, so firewalld's install script picks the
Workstation zone. On Ubuntu the sudo user is `op`, because the image already has an
`admin` group.

## Versions

`repo-versions-2026-12-04.txt` and `upstream-latest-2026-12-04.txt` add two things to
the post's table. Fedora 44 had Docker 29.10.1, Compose 5.8.0, Podman 5.8.9 and
podman-compose 1.6.0, and upstream podman-compose was 1.6.0. Tumbleweed packages
podman-compose as `python313-podman-compose` and `python314-podman-compose`.
`repo-versions.txt` and `upstream-latest.txt` are an earlier pass from December 3, when
Fedora 45 had moby-engine 29.9.3, Fedora 44 had Compose 5.7.1, and no podman-compose
turned up for Tumbleweed. The `docker-group.txt` test ran on that moby-engine 29.9.3.

In Ubuntu, podman, podman-compose and docker-compose-v2 are in `universe` on 26.04 and
26.10, and docker.io moves from `universe` on 26.04 to `main` on 26.10
(`misc-checks.txt`).

The image-based desktops (`atomic-defaults.txt`, `ublue-defaults.txt`) had these builds:

| Image                  | Build          | Container tools                                     |
| ---------------------- | -------------- | --------------------------------------------------- |
| Silverblue and Kinoite | 45.20261203.0  | podman 6.2.1, toolbox 0.4                           |
| Bluefin                | 45.20261201    | podman 6.2.1, toolbox 0.3, distrobox 1.8.2.5        |
| Bazzite                | 45.20261203    | podman 6.2.1, distrobox                             |
| Aurora                 | 45.20261201.1  | podman 6.2.1, distrobox, toolbox                    |
| Aurora-DX, Bluefin-DX  | as their bases | adds docker-ce 29.10.1, docker-compose-plugin 5.8.1 |

The DX images also add containerd.io 2.4.2 and podman-compose 1.6.0. Bluefin-DX enables
`docker.socket` and `podman.socket`, so Docker starts on first use there too, not at
boot.

## Firewall

`firewall-*.txt` has the probes behind the post's table. As a control, every port
answered with ufw off or with the interface in firewalld's `trusted` zone. The VMs
(`vm-*.txt`) gave the same results, and they also showed rootless Podman on port 1024
blocked under `FedoraWorkstation`, whose open range starts at 1025
(`fedora-firewall-defaults.txt`). Neither distribution changes
`net.ipv4.ip_unprivileged_port_start` in sysctl.d (`misc-checks.txt`).

`ufw default allow routed` made rootful Podman reachable under ufw, because netavark's
nftables rules don't override the DROP policy ufw sets on the forward chain
(`firewall-diag.txt`). Under firewalld's `public` zone, rootful Podman stayed reachable
even after 10.88.0.0/16 was removed from the trusted zone, `<forward/>` was removed from
`public`, and podman0 was in no zone (`firewall-diag-firewalld.txt`). These tests don't
show why. The Docker-first ordering is in `vm-fedora45.txt`, `vm-fedora45-debug.txt` and
`vm-rootful-podman-*.txt`.

## Compose, dev containers and Testcontainers

The Compose project is in `fixtures/compose/`. Through Podman's socket,
`docker compose ps` doesn't show "(healthy)", though `--wait` still waits for the
healthcheck (`compose-*.txt`). Compose skipped v3 and v4: Docker's
[Compose history page](https://docs.docker.com/compose/intro/history/) calls v5
"functionally identical to Compose v2", with a Go SDK added.

The dev container runs (`devcontainer-*.txt`) used @devcontainers/cli 0.91.0 with
`--docker-path podman` for Podman.

The Testcontainers runs (`testcontainers-*.txt`) used the PostgreSQL module, with the
same result on Fedora 45 and Ubuntu 26.04:

| Setup                                             | Result                                            |
| ------------------------------------------------- | ------------------------------------------------- |
| Docker, defaults                                  | Pass                                              |
| Rootless Podman, `DOCKER_HOST` only, Ryuk on      | Pass                                              |
| Rootless Podman with the Docker socket overridden | Pass                                              |
| Rootless Podman, Ryuk off                         | Pass                                              |
| Rootless Podman, nothing configured               | Fail: "Could not find a valid Docker environment" |

On the Fedora VM, installing moby-engine enables `docker.socket` without starting it, so
Testcontainers can't find Docker until a reboot or a manual start
(`vm-testcontainers-fedora45.txt`).

## Restarts, reboots and logout

The units as each distribution packages them (`restart-*.txt`):

| Unit                   | Fedora 45 | Ubuntu 26.04 |
| ---------------------- | --------- | ------------ |
| docker.service         | disabled  | enabled      |
| docker.socket          | enabled   | enabled      |
| podman.socket (user)   | disabled  | disabled     |
| podman-restart.service | disabled  | disabled     |

After the main process was killed, each restart counter went to 1. Without lingering,
the user manager is inactive at boot, and a Quadlet container stays "created" until a
login starts the manager (`linger-*.txt`, `linger-diag-fedora45.txt`).

The logout test ran on the Fedora 45 VM with systemd 262 and `KillUserProcesses` unset,
which means no (`vm-logout-fedora45.txt`). Without lingering, `user@` was inactive 30
seconds after the last session ended, and both a Quadlet container and a plain
`podman run -d` container were gone. With lingering, `user@` stayed active and both kept
running.

## Sandbox quirks

- Nested container storage needs volumes for `/var/lib/docker`, `/var/lib/containerd`,
  `/var/lib/containers` and `/var/tmp`.
- Fedora's layered image lacks file capabilities on `newuidmap` and `newgidmap`, so the
  Dockerfile restores them.
- Rootful Podman without systemd needed `--cgroups=disabled`, which only the firewall
  tests use.
- The sandbox removes `/.dockerenv` at boot. With it, Testcontainers reaches published
  ports through a gateway address instead of localhost and times out against rootless
  Podman.
- The host's Debian 13 Docker 26.1.5 panics in its zstd decoder ("startStreamDecoder" in
  `journalctl -u docker`) when it pulls Universal Blue images, so those were pulled with
  Podman inside a sandbox.
- A stale Fedora mirror served podman 6.1.3 on some VM runs, and `dnf --refresh` got
  6.2.1.
