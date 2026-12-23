# Containers

> Status: Implemented: finding the socket and telling Docker from Podman, its API version checked, listing containers, images, networks and volumes a page at a time and inspecting them, JIG's own container, the loopback rule, managing them (a container's actions, stacks, pulls, removing, pruning and making, each an operation with its endpoint and node, `engine/jig/containers/`), the Containers editor kept live by Docker's event stream, a container's output in Info, and a console in the Terminal, with Run in Container and the sidebar's Run tab, what's left running ended, and a container with no shell said plainly.

Containers are the containers on the machine JIG runs on, Docker's or Podman's, listed and managed from JIG. The user and their agents can run a service as they would by hand. Every action is an operation with a node ([architecture/operations/README.md](../../architecture/operations/README.md)).

Reaching Docker is reaching root on the host, so it's opt-in and kept to this machine. Blender has nothing like it, so this follows **Portainer**, which most people who run containers by hand already know ([window/editor-types.md](../window/editor-types.md)).

## Its pages

- [Access and the socket](access.md): when JIG may reach containers, how it finds the socket, and the API it speaks.
- [Listing and managing](managing.md): what's listed, JIG's own container, the actions, making a container, stacks, pulling, what's asked first, errors, and the operations and nodes.
- [The Containers editor](editor.md): its layout and lists, the sidebar, undo, menus and keys, and how it's kept live.
- [Logs and the console](logs-and-console.md): a container's output, in a node and in Info; a console in the Terminal; Run in Container and the Run tab; ending what runs, and containers with no shell.
- Where Containers departs from Portainer, and why, is below.

## Departures from Portainer

| Behaviour | Portainer | JIG | Why |
|---|---|---|---|
| Where it runs | A container of its own, given the socket, managing any number of environments | Part of JIG, this machine's Docker or Podman only, through the socket JIG finds | One machine, the one JIG works on; other hosts wait for v0.9 |
| Reached from elsewhere | Always, behind its own sign-in | Off when JIG listens beyond this machine, unless `JIG_CONTAINERS=1` | The socket is root on the host, and JIG's sign-in can be turned off |
| Ownership and teams | Each resource owned by users and teams | None | JIG has one user |
| Choosing the kind | A menu of pages, each its own page | The toolbar's list (and View, 1 to 4) switches the list in place, the item selected in the sidebar beside it | A JIG editor is one area: what the body shows is chosen in its T panel and the details are in its N panel, as Blender's are |
| A list's pages | Pages of 10 to 100 chosen at the bottom | Scrolled, the next 100 asked for near the end | Every JIG list scrolls; a page at a time stays quick with hundreds |
| A container's logs | A page of their own, the last 100 lines by default read again every few seconds, with toggles for timestamps and line wrapping, and Download | In an Info editor beside the list, followed as they're written, the last 512 KB or so kept, filtered by stream and searched | Info is JIG's place for what happened, read while the list stays in sight; following the stream reads nothing twice. The node reads them for a workflow or an agent |
| A container's console | A page of its own over a WebSocket to the exec, its command and user picked first (`/bin/bash`, `/bin/sh` or one typed) | A Terminal session, the shell found for itself (bash, else sh), kept while no area shows it, beside the shells in the session browser | The Terminal is JIG's place for a shell, and a session outlives the area and a reload |
| A command run to its end | None: a console or nothing | The sidebar's Run tab, its runs and their output listed, kept until the page reloads | A command whose output is read whole doesn't need a terminal, and it's what the node and an agent run |
| Closing a console | Closes the WebSocket; what runs in the container goes on | What still runs is ended, its children too, or said to be maybe still running | A program left running unseen keeps using the container |
| A container with no shell | The console fails with Docker's own error | Console off, saying so; Run runs a program directly | The error read as JIG failing |
| Undo | None | What can be put back is an undo step (start and stop, pause and resume, rename, connect, a network made) | Every change from the UI is a step in JIG where it can be one |
