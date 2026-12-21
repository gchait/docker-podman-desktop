# Docker or Podman on a Linux desktop?

The tests and raw output behind [the post](https://guyc.at/blog/docker-podman-desktop/),
which has the findings.

## Layout

- `reports/docker_podman_desktop.md` has the details the post leaves out and which
  result file each comes from.
- `scripts/` has the tests, with paths relative to the repository.
- `fixtures/` has the Compose project, dev container and Testcontainers project the
  tests use.
- `results/` has the raw output, one file per test, each starting with its UTC
  timestamp.

## Running the tests

Build the sandbox images first with `docker build -t dpd-fedora45 sandbox/fedora45` and
`docker build -t dpd-ubuntu2604 sandbox/ubuntu2604`. The VM scripts need QEMU, `sudo`
for `/dev/kvm`, and a gitignored `vm/` folder holding:

- `vm/keys/id_ed25519`, a key pair from
  `ssh-keygen -q -t ed25519 -N '' -f vm/keys/id_ed25519`.
- `vm/images/Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2` from
  [Fedora's cloud images](https://download.fedoraproject.org/pub/fedora/linux/releases/45/Cloud/x86_64/images/)
  and `vm/images/resolute-server-cloudimg-amd64.img` from
  [Ubuntu's cloud images](https://cloud-images.ubuntu.com/resolute/current/), each
  checked against its published checksum file.
