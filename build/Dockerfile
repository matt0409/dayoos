# DAYO OS builder container — ISO build tools on the target distro base.
# The build runs debootstrap + chroot inside this container (see build.sh),
# so no host packages are needed beyond Docker.
# Default: Debian 13 (Trixie) builder. Ubuntu builds pass
# --build-arg BASE_IMAGE=ubuntu:26.04 (see build-iso.sh DISTRO=ubuntu).
ARG BASE_IMAGE=debian:trixie
FROM ${BASE_IMAGE}

ARG TARGETARCH
ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        apt-utils \
        debootstrap \
        squashfs-tools \
        xorriso \
        grub-common \
        grub-efi-${TARGETARCH}-bin \
        mtools \
        dosfstools \
        debhelper \
        dpkg-dev \
        fakeroot \
        ca-certificates \
        gnupg \
        curl \
        git \
        python3 \
        file \
        binutils \
    && if [ "${TARGETARCH:-amd64}" = amd64 ]; then \
         apt-get install -y --no-install-recommends \
           grub-pc-bin isolinux syslinux-common; \
       fi \
    && rm -rf /var/lib/apt/lists/*

# Scratch mounts used by build.sh: /src (repo, ro), /work, /cache, /out
RUN mkdir -p /cache/apt/archives/partial /work /out /src
