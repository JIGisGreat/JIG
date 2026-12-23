#!/bin/sh
# The image's entrypoint (Dockerfile). The container runs as the host user's uid (compose.yaml),
# which /etc/passwd doesn't know, so the Terminal's prompt read "I have no name!" and SSH, for the
# Git nodes, refused to start. That uid is named jig through nss_wrapper, an entry in a copy of
# the files rather than in /etc/passwd, which stays root's to write
# (docs/architecture/deployment/running.md#deployment).
set -e
if ! id -un >/dev/null 2>&1; then
    names=$(mktemp -d)
    uid=$(id -u)
    gid=$(id -g)
    cp /etc/passwd "$names/passwd"
    echo "jig:x:$uid:$gid:JIG:${HOME:-/jig}:/bin/bash" >>"$names/passwd"
    cp /etc/group "$names/group"
    if ! getent group "$gid" >/dev/null; then
        echo "jig:x:$gid:" >>"$names/group"
    fi
    export LD_PRELOAD=/usr/local/lib/libnss_wrapper.so
    export NSS_WRAPPER_PASSWD="$names/passwd" NSS_WRAPPER_GROUP="$names/group"
fi
exec "$@"
