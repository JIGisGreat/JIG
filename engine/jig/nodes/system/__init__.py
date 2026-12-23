"""System nodes: environment variables, SSH keys, known hosts and host nicknames, containers, the
log, runs, the result cache, commands and Python scripts, as Preferences, Info, the queue and the
Terminal handle them, the tray's notifications, what the window shows, JIG's version, and its docs
(docs/architecture/operations/README.md)."""

from . import (
    about,
    command,
    container_actions,
    container_images,
    container_networks,
    container_run,
    containers,
    docs,
    host_nicknames,
    known_hosts,
    notifications,
    runs,
    script,
    ssh_keys,
    ssh_rotation,
    variables,
    window,
)

MODULES = (
    variables,
    ssh_keys,
    ssh_rotation,
    known_hosts,
    host_nicknames,
    containers,
    container_actions,
    container_images,
    container_networks,
    container_run,
    runs,
    command,
    script,
    notifications,
    window,
    about,
    docs,
)
