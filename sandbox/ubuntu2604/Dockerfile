# Disposable systemd-booted Ubuntu 26.04 desktop stand-in: distribution packages only.
FROM ubuntu:26.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y systemd systemd-sysv dbus-user-session \
        docker.io docker-compose-v2 podman podman-compose uidmap ufw python3 nodejs \
        npm openjdk-21-jdk-headless maven procps iproute2 \
    && rm -rf /var/lib/apt/lists/*
RUN useradd -m -s /bin/bash dev && usermod -aG docker dev \
    && mkdir -p /var/lib/systemd/linger && touch /var/lib/systemd/linger/dev
STOPSIGNAL SIGRTMIN+3
CMD ["/sbin/init"]
