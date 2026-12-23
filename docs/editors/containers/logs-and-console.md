# Logs and the console

> Status: Implemented.

This page covers reading what a container writes, both by a node and followed live in Info, and running things in a container: a console in the Terminal, the Run in Container node, and the sidebar's Run tab. It also covers how JIG ends what it ran, and containers with no shell.

## Logs

A container's output is `GET /containers/{id}/logs` with `timestamps=1`, read as Docker streams it (`containers/logs.py`).

- **Multiplexed:** each frame is an 8-byte header (stream 1 stdout, 2 stderr, then its length, big-endian) and its bytes, put back together however the chunks split them.
- **Raw,** all stdout, for a container with a TTY (its inspect's `Config.Tty`).
- **Cut into lines,** each `[stream, time, text]`. The time is UTC to the nanosecond and always as wide, so times compare as text. A line past 16 KB is cut, as Docker's own log driver splits them.

**Read Container Logs** (`read_container_logs`) gives the last `tail` lines (100, 0 for all, at most 10,000), `since` a time or 30s, 10m, 2h or 1d ago, stdout's, stderr's or both. It keeps at most about 512 KB, letting the oldest go (`truncated`). It isn't a side effect, so an agent can read what a service says. The endpoint gives each line as written, colour codes (ANSI escapes) and all, for Info to draw. With `plain`, as the node always gives it, every escape and control character but tab is dropped (`logs.plain`), so an agent reads text.

**Followed in Info** ([info.md](../info.md#a-containers-output)):

- A window says which containers its Info editors show on its events socket (`"logs": [...]` beside `stats`).
- The engine follows each with `follow=1`, once however many windows show it, at most 16, and closes it once none does (`operations/container_logs.py`).
- Its lines are announced as `containers` changing with `logs` (`id`, `lines`, `skipped`), in batches at most five times a second, of about 128 KB. Past that, the oldest are let go and counted.
- Its `state` is announced as it changes: `running`, `stopped`, `gone`, `lost`.

**Nothing missed, nothing twice.** A stream starts five seconds back, so nothing between the editor's first read and it is missed. When it ends, the container has stopped. Docker's event stream, followed meanwhile, says when it starts again. Then it's followed from two seconds before the last line's time, for a line the other stream stamped earlier that hadn't come. What's read again is passed over: only the same time, stream and text, remembered for a few seconds behind the latest. A line only stamped earlier is never passed over, as Docker stamps stdout and stderr apart and sends them as they come. Gone, it says so.

None of it is written to JIG's log or its files, and the loopback rule holds as for everything else.

## The console

**Console**, on a running container's row, in its sidebar and in the Container menu, opens a process in the container in the workspace's Terminal used last, as a File Browser's Open Terminal Here opens a shell ([terminal.md](../terminal.md#a-containers-console)). It's a Terminal session of its own kind, named after the container (*web (container)*). It's listed with the shells in the session browser, with its container, kept while no area shows it and after a reload, and shown by any number of areas.

**How it runs.** It goes through Docker's exec API, never a local `docker exec` (`containers/execs.py`, `containers/console.py`):

1. `POST /containers/{id}/exec` with a TTY, its input, output and error attached, and `TERM=xterm-256color`.
2. `POST /exec/{id}/start`, asking to upgrade the connection (`Connection: Upgrade`, `Upgrade: tcp`). Docker answers 101, and the socket becomes the process's raw stream both ways, which httpx2 hands over as its network stream (`Api.hijack`). A TTY's stream isn't multiplexed.
3. The area's size goes with the start (API 1.42 and newer), and each change after with `POST /exec/{id}/resize`.
4. When the stream ends, `GET /exec/{id}/json` gives the exit code, and the session shows *ended*: with its code, or that the container stopped under it.

- **What runs:** a shell, bash where the image has it, else sh (`sh -c 'command -v bash … && exec bash || exec sh'`), as the image's user, in its working folder. The endpoint takes a `command`, a `user` and a `folder` (from the container's root) for another.
- **Closing it** closes the stream, which ends a shell at its prompt. What still runs half a second later, a program that doesn't read its input (`tail -f`, `top`, a build), is ended, its children too ([Ending what runs](#ending-what-runs)). The log says how ("Closed web (container), ending what still ran in it").
- **A container with no shell** has no console, only a program's ([No shell](#no-shell)).
- **Kept to this machine twice:** a console is a shell, as root in most containers, so it needs both the Terminal's rule (`JIG_TERMINAL`) and the containers' (`JIG_CONTAINERS`) ([terminal.md](../terminal.md#security)). It's off on Windows.
- **JIG's own container** has a console too. A shell there is JIG's own user, as the Terminal's shell is, so the Terminal's rule is enough.

### Run in Container

**Run in Container** (`run_in_container`) is the node for a workflow or an agent: a program run to its end in a running container, as Run Command runs one on the engine's computer ([terminal.md](../terminal.md#nodes)).

- **Inputs:**
  - **Command:** a program and its arguments, split as a shell would. **Arguments** are added as they are. With **Shell**, Command is a line for the container's `sh` instead.
  - **Working Folder** (absolute; empty for the image's own), **User** and **Environment** (secret, kept out of the log), as `docker exec` takes them.
  - **Timeout** (60 seconds; 0 waits as long as it takes) fails the node when it passes.
  - **Fail on Error:** while on, an exit code that isn't 0 fails the node.
- **Outputs:** **Standard Output** and **Standard Error**, each kept to 10 MB as Run Command keeps them, and **Exit Code**. Its output streams onto the node.
- **No TTY.** It runs without a TTY, its output multiplexed as a container's logs are.
- **Ending it.** When the timeout passes, what it ran is ended, its children too, as it is when the run is cancelled ([Ending what runs](#ending-what-runs)). The error says so, or that it may still be running when it couldn't be ended.
- **No shell.** **Shell** in a container with no shell fails, saying so ([No shell](#no-shell)).
- **Its rules.** It's a side effect and slow. It follows the containers' rule alone, as Run Command follows no rule but the nodes'.
- **Logged.** Each run is logged as "Ran “program” in container web, which exited with N".

### Ending what runs

Docker has no call that ends an exec'd process. The `Pid` its exec inspect gives is the host's, in the host's PID namespace: JIG can't signal it from a container of its own, nor from the host without rights over the container's processes, and inside the container it names nothing. So every process JIG runs in a container is started with `JIG_EXEC` set to a token of its own, which its children inherit.

**To end one** (`containers/ending.py`), JIG runs a small `sh` script in the container:

1. It finds each process whose `/proc/<pid>/environ` holds the token, and each child of one by its `PPid`. So a child that dropped the variable is found too; one whose `PPid` can't be read matches nothing.
2. It sends them TERM.
3. What's left after two seconds is sent KILL.
4. After one more, what's still there is said to be left.

`GET /exec/{id}/json`'s `Running` confirms the process itself has gone. The script needs only `sh` and `cat`, as busybox has them.

**As whom.** The script runs as the process's own user (the image's when none was given): root without `CAP_SYS_PTRACE`, which Docker and Podman don't grant, can't read another user's environments. Only when that finds nothing or fails to start is it run again as root (`User: 0`), for a process that changed user. What neither can see is said to be left, never ended.

**No shell.** A container with no shell can't run the script. What runs there may go on until it ends or the container stops, and JIG says so rather than claiming it stopped.

### No shell

Some images have no shell at all (Portainer's, distroless ones). Docker's runtime then refuses `/bin/sh` with *OCI runtime exec failed … stat /bin/sh: no such file or directory*.

**Asking first.** JIG asks first, without running anything: `HEAD /containers/{id}/archive?path=/bin/sh` answers 200 or 404. A link counts, as busybox's is, since Docker doesn't follow the path's last part. It's asked once while a container runs, for the running containers on a page and the one inspected, and each says `shell` (null when it isn't running).

- **Console** is off for such a container, its tooltip saying *This container has no shell; use Run*, and the endpoint refuses a shell there. A `command` of the image's own still runs.
- **Run in Container**'s Shell is refused there, saying to turn it off. Without it, the program runs directly.
- **If the start is refused anyway** (the image changed since it was asked), the runtime's words are said plainly: in the console, in place of Docker's, and from the node as its error.

### The Run tab

The sidebar's **Run** tab, beside a selected container's own (and the Container menu's Run Command…), is Run in Container for a person. It's the same operation, started in the background as a pull is (`operations/container_runs.py`):

- `POST /api/containers/containers/{id}/runs`, with the editor's own `id` for it, `command`, `shell`, `folder`, `user` and `timeout`;
- `POST /api/containers/runs/{id}/stop`.

Its output is announced on the events socket as `containers` changing with `container_run`, in batches at most five times a second, then how it ended.

- **The form:**
  - the command, with Ctrl+Enter or Send to run it;
  - **Shell**, on where the container has one, so pipes, wildcards, `&&` and variables work. Where it doesn't, it's off and disabled, saying the command runs directly;
  - **More**, folded, for the working folder, the user and the timeout (60 seconds; 0 for none). The timeout is at most Preferences › System › Containers' **Longest Run Timeout** (`JIG_CONTAINER_RUN_MOST`, a day by default, 0 for no cap). The engine refuses one past it, and says where it's set.
- **The runs**, newest first, as a chat's tool calls are shown in its sidebar (a `Timeline`). Each shows how it ended, when it was sent and how long it took, the command, and its output in a box of its own.
  - The output is coloured as the program wrote it, with stderr's lines marked quietly with *err*, as Info marks them. It follows its end while it's scrolled there, and only the lines in view are drawn.
  - A run going streams its output, and has Stop, which ends what it runs ([Ending what runs](#ending-what-runs)).
  - One that ended has Copy Output, its plain text.
- **Kept** for each container in the page until it reloads, never saved. Each stream is kept to 10 MB, as the node keeps it.
- **Not interactive:** nothing reaches its input. A run that hits its timeout says so, and that anything that asks for input or redraws the screen needs the Console.
