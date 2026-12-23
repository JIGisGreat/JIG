# The Containers editor

> Status: Implemented.

The Containers editor (`src/lib/editors/containers/`) lists the containers, images, networks and volumes on the machine and manages them. This page covers its layout, each kind's list, the sidebar, asking first and undo, its menus and keys, and how it's kept live without polling.

## Layout

The editor shows one kind at a time, a page at a time: **Containers**, **Images**, **Networks** or **Volumes**.

- **The toolbar (T)** chooses the kind. At its top are the host's details: which engine answers on which socket (Docker or Podman, its version and API). Under them is a list of the four kinds, each with its icon and how many there are, as the Database editor's tables are. View, and the keys 1 to 4, choose the kind too.
- **The header** has, after the menus:
  - the kind's main action: Add Container, Pull Image, New Network or New Volume;
  - the search, and the kind's filter (by state, or in use) with how many each leaves, shown in the header rather than the funnel unless View says otherwise;
  - the toolbar's and sidebar's toggles.
- **The list** asks the engine for 100 rows, and for the next 100 as it scrolls near its end. Only the rows in view are drawn, so hundreds stay quick. Its headings sort the whole list, the engine sorting before it pages.
- **When containers can't be reached,** the list says why in its place:
  - off by the loopback rule or `JIG_CONTAINERS`, or on Windows;
  - no socket: each place tried and what was there, and how to give one;
  - one JIG may not open: the group to join;
  - an engine that doesn't answer.

  It offers Try Again and the docs.

## Containers

After Portainer's list, each row has: name (JIG's own marked), state, quick actions, stack, image, created, IP address, published ports, and CPU and memory while it runs.

- **Quick actions:** Start or Resume, and while it runs Stop, Restart and Pause, then Remove….
- **Group by Stack**, a view option on by default, puts the containers under their Compose project's heading. The heading folds, and has the stack's Start and Stop and how many run.
- **JIG's own container** has what would stop it disabled, its tooltip saying why.
- **Logs**, on every row, shows its output in an Info editor ([Logs](logs-and-console.md#logs)).
- **Console**, on every row, opens a shell in it in a Terminal ([The console](logs-and-console.md#the-console)). It's off for one that isn't running, one with no shell ([No shell](logs-and-console.md#no-shell)), or while the Terminal is off by its rule, its tooltip saying why.

## Images, networks and volumes

- **Images** show their tags, ID, size, created and how many containers use them, with Pull Again and Remove. The pulls going are lines over the list, each with its progress, as a model download shows it, and Stop.
- **Networks** show their name, driver, scope, whether internal, their containers and created.
- **Volumes** show their name, driver, stack, the containers using them and created.

Each has Remove on its row. Prune Images…, Prune Volumes… and Prune Every Unused Volume… are in the kind's menu.

## The sidebar

The sidebar shows the item selected:

- **A container:** its state and actions, with its Run tab beside it ([The Run tab](logs-and-console.md#the-run-tab)); its name, to rename it; CPU and memory as they change; and what Docker says of it (image, stack, created, restart policy, ports, networks, command, mounts and environment).
- **Add Container:** its short form ([Creating one](managing.md#creating-one)).
- **A network:** the containers on it, each disconnected there, and Connect for another.
- **An image or a volume:** what Docker says of it.

## Asking first and undo

- **Removing a container** opens its dialog, with Stop It First for one running, and Its Anonymous Volumes Too.
- **What deletes data elsewhere** (a volume, pruning) is sent unconfirmed. The engine's 409 `confirm` opens the confirm dialog, and it's sent again confirmed once it's answered.
- **What can be put back** is an undo step whose reverse is the opposite action: starting and stopping, pausing and resuming, renaming, connecting and disconnecting, and a network made.
- **What isn't a step:** removing, pruning, pulling, killing, restarting and a container made. What they did can't be put back as it was.

## Menus and keys

- **Add:** Add Container…, Pull Image…, New Network…, New Volume….
- **The kind's own** (Container, Image, Network or Volume): what acts on the one selected, also a row's right-click, a container's Logs and Console among them.
- **View:** the kinds, Group by Stack, Refresh, Toolbar, Sidebar.

| Key | Does |
|---|---|
| 1 to 4 | The kinds |
| J and K (or Down and Up) | The next and previous row |
| C | Add Container |
| X or Delete | Remove (asking first where it deletes data) |
| R | Refresh |
| / | The search |
| T | The toolbar |
| N | The sidebar |

## Kept live

Nothing is polled.

- **Following Docker's events.** While a window has a Containers editor open, it says so on its events socket (`{"type": "containers", "open": true, "stats": [...]}`). The engine follows Docker's event stream (`GET /events`, the four kinds only) once for every window. It announces each change as `containers` changing, with its `kind`, `event`, `id` and `name` (and a network's `container`), passing over what changes nothing listed (a process run inside, a resize).
- **Asking again for what changed.** The editor asks again only for what changed: one container inspected and put in its place, or a kind's rows when something was made, removed or renamed (`containers/watching.py`, `operations/container_watch.py`).
- **Losing the daemon.** When the stream ends or the socket can't be reached, the `daemon` is announced `lost`. The stream is opened again after 1, 2, 5, 10, then every 30 seconds, and `back` is announced once it is, when the editor asks for everything again.
- **Closing.** Once no window has the editor open, nor a container's output in Info ([Logs](logs-and-console.md#logs)), the stream is closed.

**Stats** are read only for the running containers a window shows: the one selected and the rows in view, at most 64 for every window together. They're read with `GET /containers/{id}/stats?stream=true`, one stream per container however many windows show it, closed once none does. Each reading, about once a second, is announced as `containers` changing with `stats`:

- CPU as `docker stats` says it: a percentage of one CPU, so up to the CPUs × 100;
- memory used, without its page cache;
- its limit.
