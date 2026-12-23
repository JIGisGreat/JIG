# Listing and managing

> Status: Implemented.

This page covers what JIG lists of the containers, images, networks and volumes on the machine, and the container it runs in itself. Then it covers what can be done to them: the actions, making a container, stacks, pulling an image, what's asked first, and how errors are said. Last come the operations and nodes for all of it.

## What's listed

Each kind is read whole, sorted steadily and cut into pages by JIG, since the API doesn't page: `offset` and `limit` (50 by default, 500 at most), with `total` (`containers/listing.py`). Dates are UTC, to the second.

Before the page is cut, the list endpoints search, narrow and sort the whole, as the editor asks (`containers/ordering.py`):

- **`q`** matches words as the editor's search does: a container's name, image, stack, state, ID and addresses; an image's tags; the rest's name, driver and stack.
- **`show`** narrows to a container's state (`running`, `paused`, `stopped`), or to what's `used` or `unused` (an image `dangling` too).
- **`sort`** names a column, and **`desc`** turns it round.
- **`group`** puts containers under their Compose project, those in none last.

Each page says how many each `show` would leave (`counts`). Grouped, it gives each project's containers and how many run (`stacks`), whatever the page holds.

| Kind | Order | Fields |
|---|---|---|
| Containers, running or not | Name | `id`, `short_id`, `name`, `state` (running, exited, paused…), `status` (as `docker ps` says it), `image`, `image_id`, `created`, `ips` (network and address), `ports` (published only: `ip`, `public`, `private`, `type`), `project` and `service` (Docker Compose's labels), `own` |
| Images | First tag, untagged last | `id`, `short_id`, `tags`, `size`, `created`, `containers` (how many use it), `in_use` |
| Networks | Name | `id`, `short_id`, `name`, `driver`, `scope`, `internal`, `created`, `containers` |
| Volumes | Name | `name`, `driver`, `mountpoint`, `scope`, `created`, `project`, `containers`, `in_use` |

**Inspecting** one gives the same fields and `inspect`, Docker's whole document for it, a container's environment included. A container is named by its name, its id or the start of it; an image by `name:tag` or id. A name with a `..` part, or that doesn't start with a letter or digit, is refused before it reaches the API.

### JIG's own container

When JIG runs in a container, that container is marked `own` in the list and named in the status (`containers/own.py`).

- **How it's found.** Its id comes from the root of the mount at `/etc/hostname`, `/etc/hosts` or `/etc/resolv.conf`, which Docker and Podman give from the container's own folder, or from its cgroup. Failing both, inside a container, it's the one container whose id its host name begins, as Docker sets it.
- **What's refused.** JIG can't stop, restart, pause, kill, rename or remove it, nor disconnect it from a network, nor remove the image, a volume or a network it uses. Each is refused in the engine, saying so, so a node, an agent and the API are refused alike.
- **What's allowed.** Starting or resuming it, which it is already, and connecting it to another network.
- **Stacks.** A stack it's in is stopped without it ([Stacks](#stacks)).

## Actions

Each action finds its container, image, network or volume first, by name, id or the start of an id. It refuses JIG's own, as [above](#jigs-own-container). Then it acts on the id it found, and logs what it did and who asked ("Stopped container web"). Started already or stopped already, Docker answers 304: that's done, `changed` false, and nothing logged.

| Kind | Actions |
|---|---|
| Containers | Start, Stop (`timeout`, 10 seconds before it's killed), Restart, Pause, Resume, Kill (`signal`, SIGKILL by default), Rename, Remove (`force` stops it first; `volumes` deletes its anonymous volumes), Create |
| Stacks | Start and Stop every container of a Compose project ([Stacks](#stacks)) |
| Images | Pull ([Pulling an image](#pulling-an-image)), Remove (a tag, and the image with its last; `force` for one a stopped container uses), Prune (dangling ones) |
| Networks | Create (`name`, `driver`, bridge by default), Remove, Connect and Disconnect a container |
| Volumes | Create (`name`, or Docker names it; `driver`, local), Remove, Prune (unused ones: on Docker 23 and newer only anonymous ones unless `every`) |

### Creating one

Add Container's short form is as `docker run` writes it (`containers/creating.py`):

- an image that's here (pull it first);
- a name (Docker gives one when empty);
- ports to publish (`8080:80`, `127.0.0.1:8080:80/tcp`, `[::1]:53:53/udp`, or `80` for any free port);
- volumes and folders to mount (`data:/var/lib/data`, `/srv/site:/usr/share/nginx/html:ro`);
- environment (an object, or `NAME=value` lines);
- a restart policy (no, always, unless-stopped, on-failure);
- started when asked.

Each is checked before it's sent, saying which isn't one. A command, labels and limits are for later.

**A start refused.** When the container is made but Docker refuses to start it (a port already taken, a mount that isn't there), it's left made, never removed behind the user's back. Create answers with `started` false and a `warning` saying why. The log keeps it as a warning, Add Container shows it as one and selects the container, and the node outputs it as **Warning**.

Create Container's **Environment** is its variables by name, secret as Run in Container's are, so their values stay out of the log.

### Stacks

A stack is the containers sharing a `com.docker.compose.project` label. No Compose file is read, edited or deployed.

- **Start** starts each that isn't running, resuming a paused one.
- **Stop** stops each running one, by name, and skips JIG's own, naming it in `skipped`.
- One that fails doesn't stop the rest. The action then fails naming it, after the others are done.

### Pulling an image

A pull runs in the background, as a model download does ([ai/models/model-store.md](../../ai/models/model-store.md)).

- **Progress** is announced as `containers` changes with `pull` (`image`, `step`, bytes `done` of `total` known, `layers`, and `error`), at most four times a second. It comes from the lines of JSON Docker streams for each layer (`containers/pulling.py`).
- **Its steps** are `download` and `extract`, then `done`, `failed` or `stopped`.
- **Stopping it** closes the stream, and Docker stops pulling, keeping the layers it has.
- **Tags.** An image without a tag is pulled at `latest`, never every tag.
- **The node.** Pull Container Image waits for it, its progress on the node. If the node stops waiting, the pull goes on.
- **Private registries.** A private registry's images need `docker login` on the machine, for now.

### Asked first

What deletes data is refused unless the request says `confirm`: removing a volume, removing a container with its volumes, and pruning images or volumes. The API answers 409 with code `confirm`, so the editor asks, and sends it again confirmed ([architecture/api.md](../../architecture/api.md)). A node is the confirmation: it runs only when it's placed and linked toward the Group Output, and an agent asks first, as for any side effect ([ai/tools/approving.md](../../ai/tools/approving.md)).

### Errors

Docker's and Podman's refusals are said plainly (`client.py`'s `send`):

- 404 as *There's no container web*;
- 409 by what it was: *Container web is running: stop it first, or remove it with Force*, *There's already a container named web*, *Container db isn't running*, *Image nginx:1 is used by a container*;
- anything else as *Docker refused:* and what it said.

They're 400 from the API, and the node fails saying so.

## Operations and nodes

Every one of these is an operation, and its endpoint and node are thin adapters over it: `operations/containers.py` reads, `container_actions.py` does a container's and a stack's actions, and `container_images.py` does images, networks and volumes. The nodes are in the Add menu's Containers domain. The reading ones aren't side effects. Each fails, saying why, when containers are off or can't be reached, with a 503 from the API.

| Operation | API | Node |
|---|---|---|
| Status | `GET /api/containers/status`: `available`, `enabled`, `why`, `socket`, `source`, `tried`, `kind`, `name`, `version`, `api_version`, `own` | Container Status: Available, Kind, Why, Status (never fails) |
| List containers | `GET /api/containers/containers` (`offset`, `limit`): `items`, `total`, `offset`, `limit` | List Containers: Items, Total |
| List images | `GET /api/containers/images`, as above | List Container Images |
| List networks | `GET /api/containers/networks` | List Container Networks |
| List volumes | `GET /api/containers/volumes` | List Container Volumes |
| Inspect | `GET /api/containers/containers/{id}`, `…/images/{name}`, `…/networks/{id}`, `…/volumes/{name}`; 404 for none | Inspect Container, Inspect Container Image, Inspect Container Network, Inspect Container Volume: Item |
| Read logs | `GET /api/containers/containers/{id}/logs` (`tail`, `since`, `stdout`, `stderr`, `plain`): `id`, `name`, `tty`, `running`, `lines`, `truncated` ([Logs](logs-and-console.md#logs)) | Read Container Logs: Text, Lines, Truncated |
| A console | `POST /api/containers/containers/{id}/console` (`command`, `user`, `folder`, `cols`, `rows`): the Terminal session ([The console](logs-and-console.md#the-console)) | None: it's interactive, as a terminal is. Run in Container runs a command to its end ([Run in Container](logs-and-console.md#run-in-container)) |
| Run a command | `POST /api/containers/containers/{id}/runs` (`id`, `command`, `shell`, `folder`, `user`, `timeout`) and `POST /api/containers/runs/{id}/stop`, the Run tab's ([The Run tab](logs-and-console.md#the-run-tab)) | Run in Container: Standard Output, Standard Error, Exit Code |
| A container's actions | `POST /api/containers/containers/{id}/start`, `/stop` and `/restart` (`timeout`), `/pause`, `/resume`, `/kill` (`signal`), `/rename` (`name`); `DELETE …/{id}` (`force`, `volumes`, `confirm`): `id`, `name`, `changed` | Start, Stop, Restart, Pause, Resume, Kill, Rename and Remove Container: Container, ID, Changed |
| Create a container | `POST /api/containers/containers`: `image`, `name`, `ports`, `volumes`, `environment`, `restart`, `start`; `started`, and a `warning` when the start was refused | Create Container: Container, ID, Started, Warning |
| Stacks | `POST /api/containers/stacks/{project}/start`, `/stop`: `project`, `done`, `skipped`, `failed` | Start Stack, Stop Stack: Project, Containers (and Skipped) |
| Pull an image | `POST /api/containers/pulls` (`image`, `tag`) starts one; `GET /api/containers/pulls` those going; `POST …/pulls/{image}/stop` | Pull Container Image: Image, ID |
| Images | `DELETE /api/containers/images/{name}` (`force`); `POST …/images/prune` (`confirm`): `deleted`, `reclaimed` | Remove Container Image, Prune Container Images |
| Networks | `POST /api/containers/networks` (`name`, `driver`), `DELETE …/{id}`, `POST …/{id}/connect`, `/disconnect` (`container`) | Create and Remove Container Network, Connect Container to Network, Disconnect Container from Network |
| Volumes | `POST /api/containers/volumes` (`name`, `driver`), `DELETE …/{name}` (`confirm`), `POST …/volumes/prune` (`confirm`, `every`) | Create and Remove Container Volume, Prune Container Volumes |

**Side effects.** Every action changes what runs on the machine, so every one is a side effect, Start and Resume too. Each runs only when linked toward the Group Output, a Live run never starts one, a run with one keeps to the main slot, and an agent asks before calling one ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#live-runs)). Each outputs what it acted on, for the next step to link from. Stop, Restart, the stacks' and Pull Container Image are slow, as they wait on containers stopping or a download.

A container input suggests the containers by name, an image input the images' tags, and a network or volume input those there are.
