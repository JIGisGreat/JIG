# Running JIG

> Status: Implemented (`engine/jig/version.py`, `engine/jig/process/helpers.py`).

This page covers how JIG is installed and run, how it runs while developing, its version and build, the helper programs the engine runs beside it, and where it keeps each kind of file.

## Deployment

JIG is **self-hosted and single-user**. A user installs it on their own machine or a server they own, and uses it from a browser. Everyone who reaches it **signs in**, with a password and an authenticator's code, on this machine too ([sign-in/README.md](../sign-in/README.md)). JIG also checks that requests come from its own pages ([Access](access.md#access)). `JIG_AUTHENTICATION=0` turns sign-in off, for a proxy that does its own.

- **In production**, the engine serves the built editor (a static SPA, `adapter-static`) as static files next to `/api`. So JIG runs as **one process on one port**.
- **While developing**, the editor comes from the Vite dev server (`npm run dev`, port 5173), which passes `/api` on to the engine. `npm run dev:all` starts both in one terminal.
  - An engine started with `--reload` (`npm run dev:engine`) serves no build. A page opened on its port is redirected to the dev server (`JIG_DEV_EDITOR`, `http://localhost:5173` by default), so a build from before the latest change is never what's shown.
  - It also sets `JIG_PROTECT_HOME`, as scratch engines and the engine's tests do: nothing removes the developer's home folder or a folder above it (`files.protected`, docs/editors/file-browser/nodes.md).
- **It installs** either **natively**, as a Python package on macOS, Windows or Linux ([The package](releases.md#the-package); `npm start` from the repository), or as a **Docker container** (`Dockerfile` and `compose.yaml` in the repo). A Mac's GPU can't be reached from a container.
  - The container runs as the host user's uid, so files it writes in mounted folders belong to that user.
  - That uid has no account in the image, so the image's entrypoint names it `jig`, with home `/jig`, through `nss_wrapper` (`engine/entrypoint.sh`). So the Terminal's prompt reads `jig@…`, and SSH, which the Git nodes use, starts.
- **Files** live in the locations [below](#files-and-storage). Workflows are JSON files, one per workflow (`<id>.json`), in `<data>/workflows/`. Writes are atomic.
- **The editor** reopens the last workflow on load, marks unsaved changes, and asks before discarding them.
- **The engine listens on `127.0.0.1`** by default. Listening on any other address must be an explicit setting. The engine then logs a warning saying so, and that anyone who reaches it can use it when sign-in is off. Features that reach the host directly make this more important. On any other address, the Terminal ([editors/terminal.md](../../editors/terminal.md#security)) is off unless `JIG_TERMINAL=1` turns it on, and containers ([editors/containers/access.md](../../editors/containers/access.md#access)) are off unless `JIG_CONTAINERS=1` does. The warning says which.

## Version

JIG has **one version**, shared by the engine and the editor, in `engine/pyproject.toml` and `package.json`.

- **Now** it's `0.8.0`, released.
- **Between releases** it's the next release's development version, set as a version's branch starts (the next version's when its branch does): Python's `0.8.0.dev0` before this release, and npm's spelling of it, `0.8.0-dev.0`.
- **A release** sets the version itself.
- A test checks the two files agree.

Between releases a version doesn't say which build is running. So JIG also names its **build**, as `git describe --tags --always --dirty` does: `v0.1-test.1` at a tag, `v0.1-test.1-4-g622071a` four commits after it, with `-dirty` for uncommitted changes. The image has no `.git` to ask, so it's given the name when it's built: the `JIG_BUILD` build argument, which also labels the image `org.opencontainers.image.version`. So is the package, with a `BUILD` file in it. An engine run from the repository asks Git once at start (`engine/jig/version.py`).

Both the version and the build are shown in `GET /api/health` (signed in; signed out it gives only `ok`) and `/api/system`, the status bar, Preferences › System, About JIG, and the log's start line. The About JIG node gives them to a workflow with the rest of `/api/system`: where the source is ([Source code](releases.md#source-code)), Python, the platform, the process and the folders. So a report, such as a tester's feedback, can say which build it came from. What's New names its entries by builds' tags for the same reason ([window/commands.md](../../editors/window/commands.md#whats-new)).

## Helpers

The engine runs five kinds of program beside it, its **helpers**:

- llama.cpp's workers ([ai/models/runtime.md](../../ai/models/runtime.md#workers));
- PyTorch's worker;
- the database's server ([database/server.md](../database/server.md#jigs-own-server));
- the headless Chromium that Render Layout and Publish Page draw with ([editors/layout-editor/running-and-rendering.md](../../editors/layout-editor/running-and-rendering.md#rendering));
- the public server that serves sites, when it's on ([library/sites/public-server.md](../../library/sites/public-server.md)).

Each stops with the engine, even when the engine is killed. So none is left holding GPU memory or the database's folder, and the next engine never starts a second server over it (`engine/jig/process/helpers.py`). How depends on the system:

- **Linux:** the kernel stops it when the engine ends (`PR_SET_PDEATHSIG`).
- **Windows:** it's put in a Job Object the engine holds, which kills what's in it when the engine ends, however it ends.
- **macOS**, which has neither: it has a pid file in `data/helpers/`, with when it and its engine started, removed as it stops. At start-up, before the database opens, the engine ends those whose engine is gone, and the log says which. A pid given to another process since isn't touched.

On macOS and Linux each helper is in a session of its own:

- Ctrl+C in the engine's terminal reaches the engine alone. The engine stops its helpers once it's done with them, the database's server last.
- A closed terminal's `SIGHUP` no longer reaches the helpers. It stops the engine as `SIGTERM` does, and them with it, unless it's ignored (`nohup`).

Stopping a helper asks first, with `SIGTERM` (on Windows, `CTRL_BREAK_EVENT` to a process group of its own), and makes it stop after three seconds. Run Command stops a command the same way. On Windows it also ends what the command started (`taskkill /T`), which outlives it there ([editors/terminal.md](../../editors/terminal.md#nodes)).

## Files and storage

JIG is an application, so each kind of file has one known location. That makes backups, moving to another machine and upgrades a matter of copying folders, and gives Docker users fixed paths to mount. `jig paths` prints them. `GET /api/health` returns them, with the folders in `data` that are large or kept apart (`models`, `runtimes` and `database`).

| Location | Holds | Linux default | Docker | Back up? |
|---|---|---|---|---|
| `config` | `settings.json` (preferences, environment variables set in Preferences, the asset libraries), `account.json` (the account, readable by its user alone, [sign-in/account.md](../sign-in/account.md#the-account)), `ssh_keys.json` (SSH keys, their private halves sealed, [ssh-keys/README.md](../ssh-keys/README.md)), `known_hosts` (the SSH hosts JIG trusts, in OpenSSH's format, [ssh-keys/hosts.md](../ssh-keys/hosts.md#known-hosts)), `ssh_config` (their nicknames, an SSH config of JIG's own, [ssh-keys/hosts.md](../ssh-keys/hosts.md#host-nicknames)), `trusted_signers` (the keys whose packages JIG trusts, in OpenSSH's allowed_signers format, [library/sharing/signing.md](../../library/sharing/signing.md#trusted-signers)), `own_signers` (the SSH keys the user has signed a package with, [library/sharing/signing.md](../../library/sharing/signing.md#your-own-keys)), `layout.json` (the window layout, with the File Browser's bookmarks and recent folders), `backgrounds/` (the pictures shown behind editors, [editors/window/backgrounds.md](../../editors/window/backgrounds.md)) | `~/.config/jig` | `/jig/config` | Yes |
| `data` | The user's work, a folder or file per kind: `workflows/` (also the asset library, [library/assets.md](../../library/assets.md)), `catalogues.json`, `workspaces/`, `defaults.json` ([library/sharing/defaults.md](../../library/sharing/defaults.md)), `automations/` and `automations-state.json` ([automation/automations.md](../../automation/automations.md#shape)), `tasks/`, `database/`, `database.lock` and `database.password` ([database/server.md](../database/server.md#jigs-own-server)), `agents/`, `skills/` and `prompts/` ([ai/agents/README.md](../../ai/agents/README.md)), `dashboards/`, `chats/` (pictures; the chats are in the database), `widgets/`, `projects/` ([library/projects.md](../../library/projects.md)), `sites/` and `public/`, what they publish ([library/sites/a-site.md](../../library/sites/a-site.md)), `previews/` (assets' pictures, [library/assets.md](../../library/assets.md#previews)), `trash/` ([editors/file-browser/trash.md](../../editors/file-browser/trash.md)); and JIG's own runtimes and the models they run, `runtimes/` (`llama.cpp/`, `pytorch/`, `chromium/`, which draws layouts, and `surrealdb/` and `surrealdb-2/`, the database's servers) and `models/`, a folder per kind of model, `llm/` and the image kinds' ([ai/models/runtime.md](../../ai/models/runtime.md)); later installed node packs | `~/.local/share/jig` | `/jig/data` | Yes |
| `cache` | `tmp/` scratch space, and `images/`, the images runs make and read, swept once nothing uses them ([graph/images/image-values.md](../../graph/images/image-values.md#kept-while-used)); `deleted/`, a deleted calendar's events and address book's contacts, to undo it after a restart, for a week ([communication/calendar/operations.md](../../communication/calendar/operations.md)); later downloads and model caches. Rebuildable | `~/.cache/jig` | `/jig/cache` | No |
| `logs` | `activity.jsonl` and `jig.log`, rotated ([logging.md](../logging.md#log-files)) | `~/.local/state/jig/logs` | `/jig/logs` | If wanted |
| `files` | Default folder for relative paths in file nodes, the File Browser and the Text Editor. Created when first used or browsed. A hidden `.jig-trash/` at its top is the trash for its disk when it isn't the data folder's, as in Docker ([editors/file-browser/trash.md](../../editors/file-browser/trash.md#where-its-kept)) | `~/JIG` | `/files` | User's call |

- **Resolution.** Each location is found from the first of these that's set:
  1. the location's own variable (`JIG_CONFIG_DIR`, `JIG_DATA_DIR`, `JIG_CACHE_DIR`, `JIG_FILES_DIR`, `JIG_LOGS_DIR`);
  2. `JIG_HOME`, which puts `config/`, `data/`, `cache/`, `files/` and `logs/` in one folder (Docker and portable installs);
  3. the platform's conventions, via `platformdirs`: XDG on Linux, `~/Library/Application Support` and `~/Library/Caches` on macOS, `%LOCALAPPDATA%` on Windows.

  Logs go in the platform's state folder (`XDG_STATE_HOME` on Linux; the application-support folder on macOS and Windows).
- **Docker** sets `JIG_HOME=/jig` and `JIG_FILES_DIR=/files`. One volume on `/jig` keeps everything JIG owns.
- **Scratch space.** Each engine process gets its own folder in `cache/tmp/`, removed on shutdown. At startup, entries older than a day (left by a crash) are removed. Other entries are left alone, because another engine may share the cache.
- **Programs.**
  - The Git nodes run `git`, which must be on the engine's `PATH`; the Docker image has it, with SSH ([nodes/git.md](../../nodes/git.md)). In Docker, Git's settings are the container's, so a commit gives its Author. A remote is reached with a token, or with the SSH keys JIG keeps, which its own `ssh-agent` lends to Git with nothing mounted ([ssh-keys/agent.md](../ssh-keys/agent.md#the-agent); the image has `openssh-client`).
  - The Media nodes run `ffmpeg` and `ffprobe` ([nodes/media/README.md](../../nodes/media/README.md)). The Docker image has them, with Mesa's VA-API drivers for AMD GPUs. Encoding on a GPU in Docker needs the GPU passed through ([The GPU in Docker](settings.md#the-gpu-in-docker)).
- **Filesystem access.** Nodes are not sandboxed. They read and write anywhere the user running the engine can, so users can work with any data on their system. In Docker that means the container's mounts: users mount the folders they want workflows to reach. Relative paths in file nodes resolve against `files`.
- **Installs from before the rename.** JIG was called Sunday until just before v0.1. v0.1's builds moved what Sunday left (its folders, `SUNDAY_*` variables, formats, fingerprints and database namespace) and respelled what was saved before ids were in Canadian English. Since v0.2 that's gone, so such an install runs v0.1 once before updating. **Docker:** rename the host folder `sunday-data` to `jig-data` (it's mounted on `/jig`), and run `docker compose up -d --remove-orphans` so the old `sunday` container goes.
- **New kinds of data** get a folder (or file) under `data/`, with one JSON document per item where items are edited separately, each with `format` and `version` fields ([PHILOSOPHY.md](../../PHILOSOPHY.md#modularity)). Default content shipped with JIG (`engine/jig/defaults/`, part of the installed package and the image) is copied into these same places on first start, when there's no data folder yet ([library/sharing/defaults.md](../../library/sharing/defaults.md)).
