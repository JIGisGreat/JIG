# Terminal

> Status: **Implemented**. A shell on the engine's computer, in an area, and the Run Command node, sharing one engine package (`process/`); and a container's console, a session of another kind ([below](#a-containers-console)).

## Layout

- **Header:**
  - the **Terminal** menu (New, Close, Copy, Paste, Select All, Clear) and **View** (Area);
  - the [selector](window/area-header.md#the-data-block-selector): the session browser, the session's name, New and Close. The browser ([window/area-header.md](window/area-header.md#browsers)) has New Terminal, Recent (the last started), and every session with its shell (or *ended*) and its working folder, which follows `cd`, or a console's container;
  - Clear, on the right.

  The folder is in the prompt rather than the header.
- **Body:** a terminal (xterm.js) connected to a pseudo-terminal in the engine over a WebSocket (`/api/terminals/<id>`). Its colours come from the theme: text, cursor and selection from the text and primary tokens, and the ANSI colours from the feedback and palette tokens. So coloured output reads on light and dark themes, and follows a palette change.
- **Right-click** in the terminal offers the Terminal menu.
- **Links:** a link a program prints as a hyperlink (OSC 8, as `ls --hyperlink` and many tools do) opens in a new browser tab when clicked, after JIG's own dialog asks, showing the address. Only web addresses (`http`, `https`) open; any other kind is passed over.
- **When the shell exits,** a bar says so, with its exit code, and offers **Restart** (a new shell in the same folder, in its place) and **Close**.

## Sessions

Sessions live in the engine, so they keep running when the area closes or the page reloads.

- **Connecting.** An area connecting to a session gets its recent output (the last 512 KB), and then what follows. The recent output is drawn without answering the queries in it (where the cursor is, the colours), which programs asked long before: answered again, they'd be typed into whatever runs now at every reload. The engine marks where it ends (`replayed`), and only what comes after is answered, as it comes.
- **Several areas** can show the same session. The last one resized sets its size.
- **An engine restart** ends the sessions with it, and areas reconnect when it's back.
- **Opening a Terminal starts no session.** An area with none shows **New Terminal**. One that opens beside sessions already running shows the first. Closing the last session leaves the area empty, with a New button.
- **Names.** Sessions are named *Terminal*, *Terminal.001*, …

**What a session starts with:**

- **Its folder:** the `files` folder ([deployment/running.md](../architecture/deployment/running.md#files-and-storage)).
- **Its environment:** the engine's, Preferences' variables included ([deployment/settings.md](../architecture/deployment/settings.md#settings)).
- **Its shell:** the user's shell (`$SHELL`, or their login shell). When neither names one, as for a uid with no account, bash before sh.
- **SSH keys.** While JIG's `ssh-agent` lends the SSH keys JIG keeps, a session opened gets its socket as `SSH_AUTH_SOCK`. So `ssh` and `git` there sign with them, with the user's own `ssh` settings ([ssh-keys/agent.md](../architecture/ssh-keys/agent.md#what-uses-them)).
- **Its prompt.** The prompt shows the working folder: bash, zsh and sh are given one that does (`PS1`), unless the environment already sets `PS1`. A shell with no prompt of its own (bash, zsh, sh and dash) gets `user@jig:folder`, the name green and the folder blue. A prompt set in the environment, or in the shell's own startup files, wins.

A **File Browser**'s right-click menu has **Open Terminal Here**, on a folder, or on empty space for the folder shown. It starts a session there, in the Terminal of this workspace used last.

Opening and closing a session is recorded in the log, with who did it ([logging.md](../architecture/logging.md)).

### A container's console

A session's process can run in a container instead, through Docker's exec API ([Containers](containers/logs-and-console.md#the-console)). **Console**, on a running container's row and in its sidebar and menu in the Containers editor, opens one in the Terminal of this workspace used last.

- **Named after the container:** *web (container)*, *web (container).001*, with the container's icon in the session browser.
- **The same to an area as a shell:** the same `/api/terminals/<id>` WebSocket and messages, its recent output kept, resized as the area is, outliving the area and a reload, and shown by several areas. The engine's `process/sessions.py` is what both kinds share, and `containers/console.py` is the console.
- **What runs:** a shell, bash where the image has it, else sh.
- **When it ends.** When the process exits, or the container stops, the bar says which, with its exit code. **Restart** opens another console in the same container. **New** beside a console starts a shell on the engine's computer, in the files folder.
- **Closing a console** closes its stream, which ends a shell at its prompt. A program still running a moment later is ended in the container, its children too. In a container with no shell to end it with, it's said to be maybe still running ([Containers](containers/logs-and-console.md#ending-what-runs)).
- **A container with no shell** has no console: Console is off there, saying to use the Containers sidebar's Run tab ([Containers](containers/logs-and-console.md#no-shell)).

### Keys

Typing goes to the shell while the terminal has focus; click it first. Blender's hover rule decides which area's shortcuts run, but doesn't move focus, as with the Text Editor. So Ctrl+C interrupts, Ctrl+Z suspends, and the window's undo doesn't run.

| Key | Does |
|---|---|
| Ctrl+Shift+C | Copy the selection |
| Ctrl+C with text selected | Copy it (without a selection, Ctrl+C goes to the shell) |
| Ctrl+Shift+V, Shift+Insert | Paste |
| Ctrl+Space, Ctrl+PageUp / PageDown | Left to the window: maximize the area, change workspace |

## Nodes

Commands run through `process/`, used by the Terminal and by the node, through `Operations.run_command` ([architecture/operations/README.md](../architecture/operations/README.md)):

| Node | Does |
|---|---|
| Run Command | Runs a program to the end, and outputs its standard output, standard error and exit code, and the folder it ran in, to link to the next step's. Output streams onto the node as it arrives. Cancelling the run stops the program, and so does the timeout. It's a side-effect node ("Runs a program"), so it isn't cached, and runs only when linked toward the Group Output. |

Run Command's inputs:

- **Command:** a program and its arguments, split as a shell would (quotes work). With **Shell** on, it's a line for the system's shell instead (`sh -c` on Linux and macOS, `cmd /c` on Windows), so pipes, `&&` and wildcards work.
- **Arguments:** a list from a link, added to the command as they are, so values need no quoting. Agents and workflows should prefer this to building a shell line. With Shell, they're `$1`, `$2`…
- **Folder:** where it runs, picked as a folder. Relative paths start in the files folder; empty is the files folder.
- **Environment:** an item list (N panel) of variables to add or change, by name. Their values are secret: they stay out of the activity log ([logging.md](../architecture/logging.md#values)).
- **Standard Input:** text sent to the program. Empty sends nothing.
- **Timeout:** seconds before the program, and what it started, is stopped, which fails the node. It's asked first, and made to after three seconds ([helpers](../architecture/deployment/running.md#helpers)). 0 waits as long as it takes. 60 by default, since runs execute one at a time.
- **Sudo** and **Password Variable:** [below](#sudo).
- **Fail on Error:** fail the node when the exit code isn't 0, as a shell's `set -e` does. Off, the exit code is just an output. It's on by default, as HTTP Request's is. It was off until workflow version 8, which keeps it off in Run Command nodes saved before.

Its [panels](../graph/nodes/menus-and-panels.md#panels) are folded until opened:

- **Sudo**, its header the Sudo switch, holds Password Variable, greyed while Sudo is off.
- **Advanced** holds Timeout, Fail on Error and the Environment list, its items and Add button.

Each run is recorded in the log as "Ran “program” in folder, which exited with N", with the run and node that ran it. The command line itself is in the node's activity record. File Browsers showing the folder it ran in refresh.

An agent runs commands through Run Command given to it as a node tool, or through a workflow built on it and marked as an asset ([ai/tools/nodes-as-tools.md](../ai/tools/nodes-as-tools.md)).

### Sudo

**Sudo** runs the command as root through `sudo` (Linux and macOS). **Password Variable** names the environment variable holding the password, such as `SUDO_PASSWORD`, which the user adds in Preferences › Environment. The field suggests the variables that are set, by name only. The password itself never passes through the graph, the node's inputs or the log.

- **An askpass helper.** The password reaches sudo through an askpass helper (`sudo -A`), a small script in a private temporary folder that prints it. It never goes through the command's standard input, so a command that needs no password can't read it.
- **One try.** The helper answers **once**. If sudo asks again, the password was wrong, and it gives up. So a wrong password costs one failed attempt rather than three: systems that lock accounts after failures, such as `pam_faillock`, count them.
- **The variable isn't passed on.** The command doesn't get the variable that holds the password, with or without Sudo.
- **No Password Variable:** sudo runs with `-n`, and fails at once if it needs a password, rather than waiting for one no one can type.
- **A Password Variable that isn't set** fails the node, saying so. With Sudo off, the variable isn't read.

## Security

A terminal gives a shell, as the user running JIG, to anyone who can reach its port. Everyone signs in first ([sign-in/README.md](../architecture/sign-in/README.md)), but sign-in can be turned off, and the rule below stays whether it's on or not:

- **Loopback only, by default.** The Terminal is available when the engine listens on a loopback address (`127.0.0.1`, the default, `localhost` or `::1`): the address it bound at start. Preferences can't save `JIG_HOST`, so no saved value stands in for it. When it listens anywhere else, the Terminal is off unless `JIG_TERMINAL=1` turns it on, and the engine's startup warning says which. The area explains why it's off.
- **Other websites can't reach it.** The engine answers only to names it knows, and takes WebSockets only from its own pages, as for every request ([deployment/access.md](../architecture/deployment/access.md#access)). Behind a domain name in `JIG_ALLOWED_HOSTS`, the Terminal works as it does on `localhost`, while the engine itself listens on this machine.
- **Containers** follow the same rule with `JIG_CONTAINERS=1`, since the Docker socket is root on the host ([Containers](containers/access.md#access)). **A container's console** is a shell, as root in most containers, so it needs both: the Terminal's rule and the containers'. A console into JIG's own container is allowed, since a shell there is JIG's own user, as the Terminal's is.
- **Windows.** The Terminal needs a Unix pseudo-terminal, so it's off on Windows. Run Command works there, without Sudo.
- **Run Command** follows the same rule as other nodes: nodes are not sandboxed, and a workflow can already write files anywhere the user can. A password variable is no more exposed than other variables: Get Environment Variable can read it, as it can an API key.
- **JIG's SSH keys** are lent to sessions and Run Command through its agent's socket, never handed over. A command can sign with a key while it runs, but can't read or copy the key ([ssh-keys/agent.md](../architecture/ssh-keys/agent.md#the-agent)).
- **Agents** use Run Command through a tool workflow, which has side effects, so it gets the standard approval settings with no special case: *Always ask*, *Ask once per chat* or *Never ask*, per tool, with *Always ask* the default ([ai/tools/approving.md](../ai/tools/approving.md)).

## Departures from Blender

Blender has no terminal; its Python Console, an interactive prompt in an area, is the nearest editor. Where Blender is silent, the terminal follows **VS Code's** integrated terminal, which is xterm.js too and what most users know ([window/editor-types.md](window/editor-types.md)).

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Sessions | The Python Console's session belongs to the area | Sessions belong to the engine and areas pick one, like texts in the Text Editor | A shell runs programs that should outlive an area or a page reload |
| Copy and paste | Ctrl+C / Ctrl+V | Ctrl+Shift+C / Ctrl+Shift+V, and Ctrl+C with a selection | Ctrl+C has to reach the shell as an interrupt |

## Departures from VS Code

| Behaviour | VS Code | JIG | Why |
|---|---|---|---|
| Sessions | Each terminal is a tab in one panel | Sessions belong to the engine, and any area can show any of them, as texts in the Text Editor | Two areas can show the same shell, and it outlives a page reload |

## Open questions

- None for now. From another machine, the Terminal is reached through a reverse proxy at a name in `JIG_ALLOWED_HOSTS`, signed in, while the engine listens on this machine ([above](#security)). An engine listening on the network keeps it off unless `JIG_TERMINAL=1`, since sign-in can be turned off.
