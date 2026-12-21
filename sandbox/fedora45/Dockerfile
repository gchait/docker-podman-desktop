# Disposable systemd-booted Fedora 45 desktop stand-in: distribution packages only.
FROM registry.fedoraproject.org/fedora:45
RUN dnf -y install systemd moby-engine docker-compose podman podman-compose \
        firewalld python3 nodejs npm maven procps-ng iproute shadow-utils util-linux \
    && dnf clean all
# File capabilities are missing on the id-mapping helpers in this layered image; a real
# install has them.
RUN setcap cap_setuid+ep /usr/bin/newuidmap && setcap cap_setgid+ep /usr/bin/newgidmap
RUN useradd -m dev && usermod -aG docker dev && mkdir -p /var/lib/systemd/linger \
    && touch /var/lib/systemd/linger/dev
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
