# Docker or Podman on a Linux desktop?

Rootless Podman is the better default on a Linux desktop. It doesn't give your account root, and the host firewall still
filters the ports it publishes. Compose, dev containers and Testcontainers all work with it. The cost is a little setup:
Testcontainers needs the Podman socket and one environment variable, and a container that should start with the machine
needs a Quadlet file or the podman-restart service, plus `loginctl enable-linger`. The write-up is the post
[Docker or Podman on a Linux desktop?](https://guyc.at/blog/docker-podman-desktop/); this repository holds the tests,
their raw output and the findings behind it.

## Layout

- `reports/docker_podman_desktop.md`: the findings, each pointing at the result files it comes from, with the sources
  checked.
- `scripts/`: what was run. Paths resolve relative to the repository. `sandbox.py` boots a systemd sandbox from
  `sandbox/*/Dockerfile`, and `vm.py` boots the VMs.
- `fixtures/`: the Compose project, dev container and Testcontainers project used in the tests.
- `results/`: raw output, one file per test, each starting with its UTC timestamp.

## Running the tests

Build the sandbox images first: `docker build -t dpd-fedora45 sandbox/fedora45` and
`docker build -t dpd-ubuntu2604 sandbox/ubuntu2604`. The VM scripts need QEMU with `/dev/kvm` (`sudo` for access) and a
`vm/` folder, which is gitignored:

- `vm/keys/id_ed25519`: `ssh-keygen -q -t ed25519 -N '' -f vm/keys/id_ed25519`
- `vm/images/`: `Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2` from
  download.fedoraproject.org/pub/fedora/linux/releases/45/Cloud/x86_64/images/ and `resolute-server-cloudimg-amd64.img`
  from cloud-images.ubuntu.com/resolute/current/, each checked against the published checksum file.
