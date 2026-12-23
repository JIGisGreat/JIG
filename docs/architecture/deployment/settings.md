# Settings

> Status: Implemented.

JIG's settings are environment variables. This page covers how they're read and saved, Preferences › Environment and what it can and can't set, every variable JIG reads, and passing the GPU through to Docker.

## Settings

Settings come from **environment variables**. They're read when they're needed (each run, each suggestion request), so changes apply without a restart.

**Preferences › Environment** shows the engine's environment and edits it.

- The engine starts with the environment the OS (or the container) gave it. Variables added, changed or removed in Preferences are saved in `settings.json` and applied on top of it, both at startup and immediately when changed.
- They make up **JIG's environment**: settings such as `OLLAMA_HOST` read it, nodes read it, and every program a node starts is given it ([below](#jigs-environment)).
- Nothing outside JIG changes: other programs and the user's shell don't see them. That also makes this work the same on every OS and in Docker.
- The page lists JIG's own changes, the ones it adds, changes or removes. **Show All** lists the system's too. The page says what a change reaches: this engine and what it starts, never the system.
- Each variable shows where it comes from (System, Added, Changed, Removed). A changed or removed one can go back to the system's value. Values of names that look secret (`KEY`, `TOKEN`, `PASSWORD`, …) are hidden until shown.

**Saving.** They're saved in `settings.json`: the secret ones sealed with a key the user's password unlocks, and the rest as plain text ([sign-in/secrets.md](../sign-in/secrets.md#secrets)). Values aren't written to the log.

**Start-up variables.** Some variables are read only at startup: `JIG_TERMINAL`, `JIG_CONTAINERS`, `JIG_PUBLIC_PORT`, `JIG_WATCH_POLLING`, the log limits, and the storage locations. They're marked *start-up*. Once one's value isn't the one the engine started with, it's marked *Restart*, and a line over the list names it. The line says the change takes effect when the engine restarts, and that JIG can't restart it yet, so it's restarted however it was started (`restart` in the API and List Environment Variables). Putting the value back clears that.

**System-only variables.** `JIG_AUTHENTICATION`, `JIG_KEY_FILE`, `JIG_DATABASE_PASSWORD`, `JIG_HOST`, `JIG_PORT`, `JIG_ALLOWED_HOSTS` and `JIG_TRUSTED_PROXIES` are marked *system only*. Preferences shows them but refuses to set or remove them (`system_only` in the API), so they come from compose or the OS alone. One found in `settings.json` is ignored and dropped from it. Where the engine listens is chosen before `settings.json` is read, so a saved address would never apply; it would only mislead the Terminal and the access checks. The names JIG answers to and the proxies it believes are the access checks' own, so a session that could save them couldn't widen what reaches JIG, or name itself a proxy to get round sign-in's waits.

**JIG's other variables**, every `JIG_*` name, are the user's. Preferences edits them, but Set, Remove and Reset Environment Variable refuse them. So a workflow or an agent can't open JIG up, or point it elsewhere, for the next start. Nor can they change the variables that load code or redirect connections ([below](#from-a-workflow)).

**A project** sets variables of its own over these, which its runs read and the engine's environment never holds ([library/projects.md](../../library/projects.md#settings)).

### JIG's environment

JIG's environment is the OS's, with Preferences' changes over it, and a project's over those for its runs. It's kept apart from the engine's own process environment.

- **Read by settings and nodes.** Every setting below is read from it, never from the process (`Environment.environ`, `ops.environ()`): Ollama's address, the search provider's key, a connection's key variable (`OPENAI_API_KEY`), `HF_TOKEN`, `DOCKER_HOST`.
- **Given to the programs nodes run:** Run Command, Python Script, Git, FFmpeg, llama.cpp, the image runtime, SSH and the Terminal. So a variable set in Preferences reaches each of them as before.
- **Not loaded into the engine.** The engine's process, and the helpers it starts with the process's environment (its database server, Chromium, the public server), get only what the engine itself reads there: JIG's own `JIG_*` variables, `TZ`, the proxies (`HTTPS_PROXY`, `NO_PROXY` and the rest, in any case) and `SSL_CERT_FILE` and `SSL_CERT_DIR`, which its own connections take. Set in Preferences, these apply to the engine at once, as before. Anything else, such as `LD_PRELOAD` or `PYTHONPATH`, never reaches the engine itself, whoever sets it.

### From a workflow

Set, Remove and Reset Environment Variable, from a run or an agent, refuse what would let a workflow load code into the programs JIG runs, or read what they send, without being allowed to run a program. The user still sets these in Preferences. Names are compared in any case:

- **What loads code:** `LD_*`, `DYLD_*`, `PYTHON*`, `PERL5*`, `RUBY*`, `NODE_*`, `OPENSSL_*`, `GCONV_PATH`, `JAVA_TOOL_OPTIONS`, `_JAVA_OPTIONS`, and the shells' start-up files (`BASH_ENV`, `ENV`, `ZDOTDIR`, `PROMPT_COMMAND`).
- **Where programs and their settings are found:** `PATH`, `PATHEXT`, `COMSPEC`, `HOME`, `USERPROFILE`, `XDG_CONFIG_HOME`, Git's (`GIT_*`) and SSH's (`SSH_*`).
- **Where connections go and whom they trust:** `*_PROXY` (a Web node's requests too, which are checked by the address as written when a proxy sends them, [nodes/web.md](../../nodes/web.md#this-machine-and-the-local-network)), `SSL_CERT_*`, `REQUESTS_CA_BUNDLE`, `CURL_CA_BUNDLE`, `SSLKEYLOGFILE`, and `OLLAMA_HOST`, where every chat with Ollama goes.
- **Where packages and models come from:** `PIP_*`, `UV_*`, `HF_ENDPOINT`.

The same holds in a project: a run's change goes to its project, and these are refused there too. A backup carries no project's variables ([library/sharing/importing.md](../../library/sharing/importing.md#what-only-a-backup-carries)).

**Other pages of Preferences** keep their settings in `settings.json` too:

- **Preferences › AI** keeps the connections to models' services, their keys as variables ([ai/models/connections.md](../../ai/models/connections.md)). An Ollama connection's address, until one is set, is `OLLAMA_HOST`.
- **Preferences › Connections › Accounts** keeps the accounts on other services, with their refresh tokens sealed ([communication/accounts.md](../../communication/accounts.md)).
- **Preferences › Database** keeps the database settings, with the database's status.

The variables JIG reads:

| Variable | Default | Use |
|---|---|---|
| `OLLAMA_HOST` | `http://127.0.0.1:11434` | Ollama server, for those who use one: an Ollama connection's address when its own is empty, and set on a first start, an Ollama connection is made ([ai/models/connections.md](../../ai/models/connections.md)). Same variable and format as Ollama itself (`host`, `host:port` or a URL) |
| `TZ` | the system's | The time zone, an IANA name such as `America/Toronto`: the time Current Time gives and schedules' default zone ([automation/triggers.md](../../automation/triggers.md)). The Docker image has the zone data, and `compose.yaml` passes `TZ` (UTC unless it's set there or in a `.env` file beside it) |
| `JIG_HOST`, `JIG_PORT` | `127.0.0.1`, `8730` | Where the engine listens (or `--host`, `--port`); only from the system's environment |
| `JIG_ALLOWED_HOSTS` | | Names JIG is reached by besides `localhost` and the address it listens on, such as a domain in front of it ([Access](access.md#access)) |
| `JIG_TRUSTED_PROXIES` | `127.0.0.1, ::1` | Reverse proxies whose `X-Forwarded-For` and `X-Forwarded-Proto` are believed, by address or network, so sign-in's waits and the browsers' list see each client's address ([sign-in/signing-in.md](../sign-in/signing-in.md#signing-in)) |
| `JIG_PUBLIC_PORT`, `JIG_PUBLIC_HOST` | off, where the engine listens | The public server's port, which turns it on, and the address it listens on (`0.0.0.0` for every interface, or one interface's address), never the site's name, which is the site's Address: sites served to people outside JIG by a process of their own ([library/sites/public-server.md](../../library/sites/public-server.md)) |
| `JIG_DEFAULTS_DIR` | the shipped ones | Where the default content is seeded from, for tests: the browser suite's and perf's engines use `e2e/defaults/` ([library/sharing/defaults.md](../../library/sharing/defaults.md)) |
| `JIG_AUTHENTICATION` | on | `0` turns sign-in off, for a proxy that does its own or a lockout; only from the system's environment ([sign-in/account.md](../sign-in/account.md#turning-it-off)) |
| `JIG_KEY_FILE` | | A file holding the recovery key, to unlock the secrets at start; only from the system's environment ([sign-in/secrets.md](../sign-in/secrets.md#secrets)) |
| `JIG_TERMINAL` | off | `1` turns the Terminal on while the engine listens beyond this machine, where it's otherwise off ([editors/terminal.md](../../editors/terminal.md#security)) |
| `JIG_CONTAINERS` | off | `1` turns containers on while the engine listens beyond this machine, where they're otherwise off: the Docker socket is root on the host; `0` turns them off anywhere, as scratch engines do ([editors/containers/access.md](../../editors/containers/access.md#access)) |
| `JIG_CONTAINER_RUN_MOST` | `86400` | The longest timeout, in seconds, the Containers editor's Run tab takes, a day by default; `0` for no cap ([editors/containers/logs-and-console.md](../../editors/containers/logs-and-console.md#the-run-tab)). Preferences › System › Containers |
| `DOCKER_HOST` | | A `unix://` socket for containers, tried before Docker's and Podman's own places ([editors/containers/access.md](../../editors/containers/access.md#finding-the-socket)) |
| `JIG_WATCH_POLLING` | off | `1` looks at watched files and folders every second rather than being told of their changes, for where notifications don't reach ([file-watching.md](../file-watching.md#how)) |
| `JIG_RUN_MAX_WAIT` | `300` | Seconds a background run waits before it goes ahead of interactive ones, and a slow run stops being passed ([graph/execution/run-queue.md](../../graph/execution/run-queue.md#run-priority)). Preferences › System › Runs |
| `JIG_RUN_PASS_LIMIT` | `3` | Times quick runs may go before a slow one |
| `JIG_LIGHT_RUNS` | `1` | Light runs allowed beside a slow one; `0` runs everything one at a time |
| `JIG_DATABASE_URL` | | A SurrealDB server (`ws://`, `wss://`; `http://` and `https://` mean the same server) instead of JIG's own ([database/server.md](../database/server.md#a-server-of-the-users)). Changing it reconnects |
| `JIG_DATABASE_USER`, `JIG_DATABASE_PASSWORD` | | The server's user, which must be able to define users, and its password (secret, only from the system's environment, [sign-in/secrets.md](../sign-in/secrets.md#secrets)) |
| `JIG_CHROMIUM` | | A Chrome or Chromium of the machine's own for Render Layout to draw with, instead of the one Preferences installs ([editors/layout-editor/running-and-rendering.md](../../editors/layout-editor/running-and-rendering.md#rendering)). Read when its browser starts |
| `JIG_SURREALDB_DIR` | `data/runtimes/surrealdb` | Where JIG's own database server is installed ([database/server.md](../database/server.md#jigs-own-server)): the image's, `/opt/surrealdb`, installed as it's built. Read at startup |
| `JIG_TOOL_APPROVAL` | `ask` | Whether to ask before an agent's tool changes things, for tools set to Default: `ask`, `once` (per chat) or `never` ([ai/tools/approving.md](../../ai/tools/approving.md)). Preferences › AI's Runs on This Machine sets it per connection |
| `JIG_APPROVAL_TIMEOUT` | `3600` | Seconds a question about a tool call waits before it counts as denied |
| `JIG_OLLAMA_LOCAL` | on when `OLLAMA_HOST` is this machine | For an Ollama connection at `OLLAMA_HOST` that doesn't say: `1` when Ollama runs on the engine's machine, so the Agents editor reads that machine's GPU memory to estimate what fits; `0` hides the estimate ([editors/agents.md](../../editors/agents.md#sidebar-n)). In Docker, the container needs the GPU passed through to read it ([below](#the-gpu-in-docker)). Preferences › AI's Runs on This Machine sets it per connection |
| `JIG_SEARCH_PROVIDER` | the one set up | Web Search's provider: `searxng`, `tavily` or `duckduckgo` (its results page, chosen only); empty for SearXNG when its server is set, else Tavily when its key is, else none, an error saying how to set one up ([nodes/web.md](../../nodes/web.md#search-providers)). Preferences › AI › Agents › Web Search |
| `JIG_SEARXNG_URL` | | The SearXNG server Web Search uses, such as `http://searxng.lan:8080` (its search page with a query, as Open WebUI takes it, works too) ([nodes/web.md](../../nodes/web.md#search-providers)). Preferences › AI › Agents › Web Search |
| `JIG_TAVILY_API_KEY` | | A Tavily API key of the user's own, for Web Search (secret, [sign-in/secrets.md](../sign-in/secrets.md#secrets)). Preferences › AI › Agents › Web Search |
| `JIG_KEEP_LOADED` | `300` | Seconds a model on this machine stays loaded once unused; `0` keeps it until another needs the room ([ai/models/runtime.md](../../ai/models/runtime.md#loading-by-demand)). Preferences › AI › Loading |
| `JIG_DEFAULT_CONTEXT` | `0` | The context a model on this machine loads with when no Context Length is set: `0` for the most that fits beside it, up to its trained context; a number caps it, leaving room for others ([ai/context.md](../../ai/context.md#the-context-window)). Preferences › AI › Loading |
| `JIG_KEEP_BRANCHES` | `30` | Days a chat's old version, a branch no longer shown, is kept before Clear Old Branches deletes it; `0` keeps it until the chat is deleted ([ai/context.md](../../ai/context.md#branches)). Preferences › AI › Agents |
| `JIG_ASSET_AUTHOR`, `JIG_ASSET_LICENCE`, `JIG_ASSET_COPYRIGHT` | | What something marked as an asset gets for its author, licence and copyright, if nothing gives it its own ([library/assets.md](../../library/assets.md#defaults)). Preferences › Save & Load |
| `JIG_HOME`, `JIG_*_DIR` | | Storage locations |
| `JIG_BUILD` | the repository's `git describe` | The build's name, set when the image is built ([Version](running.md#version)) |

### The GPU in Docker

Two things use the GPU from inside the container, and both need it passed through.

- **Reading its memory.** With a connection's **Runs on This Machine** on (`JIG_OLLAMA_LOCAL` for the one at `OLLAMA_HOST`), the Agents editor reads the GPU's memory to estimate how much context fits ([editors/agents.md](../../editors/agents.md#sidebar-n)).
  - For NVIDIA, install the NVIDIA Container Toolkit and uncomment the `deploy` block in `compose.yaml`. It reserves the GPU with the `utility` capability, which is enough for `nvidia-smi` but not for running models.
  - AMD cards are read from `/sys/class/drm`, which containers can usually read already.
  - Without it, the estimate says the GPU can't be read.
- **Encoding video.** Save Media's Hardware Auto uses a GPU's encoder when one works ([nodes/media/README.md](../../nodes/media/README.md)).
  - For NVIDIA's NVENC, use the same `deploy` block with the `video` capability too, as its comment says.
  - For VA-API (AMD, and Intel with its own driver in the image), uncomment the `devices` line that passes `/dev/dri` through. The container's user must be able to open it, which `group_add` with the host's `render` group's number gives.
  - Without them, Auto encodes on the CPU.
