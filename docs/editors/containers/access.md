# Access and the socket

> Status: Implemented.

JIG reaches Docker or Podman through its socket, which is root on the host. This page covers when JIG may use it, how it finds the socket, and how it speaks to the API behind it.

## Access

The Docker socket is **root on the host**: anyone who can use it can start a container that mounts `/` and do anything there. JIG reaching it is the same power, so it's opt-in and kept to this machine.

- **Opt-in.** JIG uses a socket only when one is there for it ([Finding the socket](#finding-the-socket)).
  - Installed by hand, that's the user's own Docker or Podman.
  - In Docker, JIG's container gets none unless `compose.yaml`'s commented line mounting `/var/run/docker.sock` is turned on, with the socket's group in `group_add`, since JIG runs as the user. The container must then be recreated to take it (`docker compose up -d --force-recreate`): a restart, and sometimes `up -d`, keeps the old container without the mount.
- **Kept to this machine, as the Terminal is** ([terminal.md](../terminal.md#security)).
  - Containers are reached when the engine listens on a loopback address (`127.0.0.1`, the default, `localhost` or `::1`): the address it bound at start.
  - Anywhere else they're off unless `JIG_CONTAINERS=1` turns them on. It's read only at start, and the startup warning says which.
  - In Docker, JIG listens on `0.0.0.0` inside its container, so there it takes `JIG_CONTAINERS: "1"` beside the socket. That's safe with the port published on `127.0.0.1` only, as `compose.yaml` does.
  - Off, every operation is refused, saying why and how to turn them on. Container Status says so without failing.
- **Only the user changes it.** `JIG_CONTAINERS` is one of JIG's own variables, which no node or agent can set ([deployment/settings.md](../../architecture/deployment/settings.md#settings)). `JIG_CONTAINERS=0` turns containers off wherever the engine listens. Scratch engines and the browser suite start with it, so testing never reaches the machine's own Docker.
- **Rootless Podman** is the safer choice where it fits: its socket is the user's, and a container there can reach only what the user can.
- **On Windows** containers are off: JIG reaches the API only over a Unix socket.

## Finding the socket

JIG tries these places in order, and uses the first that's a socket it may open (`containers/discovery.py`):

| Place | `source` |
|---|---|
| `DOCKER_HOST`, when it's `unix://` and a path. One over TCP or SSH isn't reached, and the status lists it as `unsupported` | `DOCKER_HOST` |
| `/var/run/docker.sock` | `docker` |
| `$XDG_RUNTIME_DIR/podman/podman.sock`, rootless Podman's (`systemctl --user enable --now podman.socket`) | `podman_rootless` |
| `/run/podman/podman.sock`, Podman's as root | `podman` |

- `DOCKER_HOST` is read from Preferences' variables, so it can be set there.
- The status lists each place with what was found: `ok`, `missing`, `denied` (there, but JIG's user may not open it) or `not_socket`.
- With none, it says how to give one, and, in a container, that the container must be recreated once the socket is mounted.
- With one JIG may not open, it names it and says to add the user to the socket's group.

## The API

JIG speaks Docker's Engine API over the socket, with `httpx2`, already a dependency: no Docker SDK and no `docker` program (`containers/client.py`). Podman answers the same API on its own socket.

- **Telling them apart.** Each operation pings, reads `/version`, and tells Docker from Podman by the names `/version` gives its components or platform.
- **Oldest version.** An API older than **1.41** (Docker 20.10, Podman 4) is refused, naming the version and asking for an update.
- **No prefix.** Requests go to the engine's own API version, unprefixed, since newer Docker refuses old prefixes.
