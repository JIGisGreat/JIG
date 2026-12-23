# Installing JIG

JIG is a local workbench for you and your agents: workflows built in a node editor and run by hand, by automations, from dashboards, or by agents as tools ([What JIG is](../docs/what-jig-is.md)). It runs on your computer or a server of your own, and you use it from a web browser.

This guide installs it with **Docker Compose**, on Linux, macOS or Windows. To install it without Docker instead, as a program of its own (the only way a Mac's GPU can be used), see [Installing JIG without Docker](native.md). Once it's running, [Getting started](../docs/getting-started/README.md) walks through your first hour, and [the map](../docs/README.md) lists every page of the docs, which JIG also shows inside itself under **Help › Docs**.

## Prerequisites

- **Docker** with Compose: Docker Engine on Linux, or Docker Desktop on macOS and Windows. The commands here are for a Linux or macOS terminal; on Windows, run them in WSL, or make the folders and files in Explorer and a text editor.
- **An authenticator app** on your phone or computer, for the six-digit code JIG asks for each time you sign in: any app for time-based codes, such as Aegis, 2FAS, Google Authenticator, Microsoft Authenticator or a password manager's.

Nothing else is needed for models: JIG runs them itself ([Models](#models)). If you already use Ollama, JIG can use it too ([below](#ollama-if-you-use-it)).

## Set Up

Create a folder for JIG wherever you keep your containers, along with the two folders it keeps its files in, and move into it. Create the two folders yourself: if Docker makes them, they belong to root and JIG can't write to them.

```bash
mkdir -p jig/jig-data jig/files
cd jig
```

- `jig-data` holds your settings, workflows and everything else JIG keeps ([Where your data lives](#where-your-data-lives)). Back it up.
- `files` is your folder for working with files in JIG: put anything here you want JIG to use, and its results can be saved here too. In JIG it's `/files`, the **Home** place of the File Browser, and where file nodes read and write when given a relative path. Other folders can be added as well ([More folders](#more-folders)).

## Docker Compose

### .env

Create a file named `.env` in the folder, in any text editor (`nano .env`).

```bash
PUID=1000
PGID=1000
PORT=8730
ADDRESS=127.0.0.1
JIG_ALLOWED_HOSTS=
JIG_TRUSTED_PROXIES=
TZ=America/Toronto
OLLAMA_HOST=
```

| Setting | What to put |
|---|---|
| `PUID`, `PGID` | Your user and group ids, so the files JIG writes are yours: `id -u` and `id -g` give them. Leave them on Docker Desktop. |
| `PORT` | The port to open JIG on, if 8730 is taken. |
| `ADDRESS`, `JIG_ALLOWED_HOSTS`, `JIG_TRUSTED_PROXIES` | Leave them for JIG on this machine only. To reach it from other machines, see [From another machine](#from-another-machine). |
| `TZ` | Your time zone ([the list](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones)), for times and schedules. |
| `OLLAMA_HOST` | Leave it empty unless you use Ollama. Then where it is: `http://host.docker.internal:11434` for this machine, [as seen from the container](#ollama-if-you-use-it), or its address on another machine, such as `http://192.168.1.20:11434`. Set before the first start, it adds an Ollama connection; later, add one in **Preferences › AI › Model Providers**. |

### compose.yaml

Create `compose.yaml` beside it.

```yaml
services:
  jig:
    image: jigisgreat/jig:latest
    container_name: jig
    restart: unless-stopped
    user: "${PUID}:${PGID}"
    ports:
      - "${ADDRESS:-127.0.0.1}:${PORT}:8730"
    environment:
      - TZ=${TZ}
      - OLLAMA_HOST=${OLLAMA_HOST}
      - JIG_ALLOWED_HOSTS=${JIG_ALLOWED_HOSTS:-}
      - JIG_TRUSTED_PROXIES=${JIG_TRUSTED_PROXIES:-}
    volumes:
      - ./jig-data:/jig
      - ./files:/files
    extra_hosts:
      - "host.docker.internal:host-gateway"
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8730/api/health')"]
      interval: 30s
      timeout: 5s
      start_period: 30s
      retries: 3
```

The image is [`jigisgreat/jig`](https://hub.docker.com/r/jigisgreat/jig) on Docker Hub, for amd64 and arm64, and needs no sign-in. The port is opened on this machine only (`127.0.0.1`). To use it from another machine, see [From another machine](#from-another-machine). The image's `latest` tag is the newest release ([Updates](#updates)).

### More folders

`files` is the one folder JIG has to start with. For it to reach others, such as your documents or a media library, add them under `volumes`, each as `<folder on this machine>:<where JIG sees it>`:

```yaml
    volumes:
      - ./jig-data:/jig
      - ./files:/files
      - ~/Documents:/documents
```

Then `docker compose up -d` again, and the File Browser and file nodes find it at `/documents`. JIG can change and delete what's in a folder given this way; add `:ro` at the end (`~/Documents:/documents:ro`) for one it should only read.

## Start Up

```bash
docker compose up -d
```

Open [http://localhost:8730](http://localhost:8730), or your `PORT`. In a minute or so, `docker compose ps` should show it as `healthy`. The first time, JIG opens on setup ([Your account](#your-account)).

To see what it's doing, or why it won't start:

```bash
docker compose logs -f jig
```

### Your account

Everyone who opens JIG signs in, on this machine too, with a username, a password and a code from your authenticator app. You make the account the first time you open JIG ([sign-in/account.md](../docs/architecture/sign-in/account.md#setup)).

1. **The setup code.** JIG asks for a code it wrote to its log, ten letters and digits in two groups of five, so only someone who can read this machine's log can set it up. It writes a new one at each start until the account is made, so use the last one this shows:

   ```bash
   docker compose logs jig | grep "setup code" | tail -n 1
   ```

2. **A username and password.** The password also locks the secrets JIG keeps, such as API keys for online models, so choose one you'll remember.
3. **Your authenticator.** Scan the QR code with the app, or type its key in, then enter the code it shows.
4. **Your recovery codes and recovery key**, shown once. Download them, or copy them somewhere safe off this machine, then tick that you've saved them. A recovery code signs you in without the app; the recovery key keeps your secrets if you forget the password.

From then on, sign in with the username, password and code. **Preferences › Account** changes the password or the authenticator, makes new recovery codes, lists the browsers signed in and makes tokens for scripts.

**After JIG restarts**, its secrets stay locked until you sign in (a bar at the top unlocks them if you were still signed in). Until then, anything that needs one, such as an online model's key, says they're locked. To have them unlocked at start, see [The key file](#the-key-file).

**Locked out?** After a few wrong tries JIG makes you wait, and after ten in a day it refuses for six hours; `docker compose restart jig` lifts that. A lost authenticator: sign in with a recovery code, then set up a new one in Preferences › Account. A forgotten password, with your recovery key to keep the secrets (without it they're removed, and it names them for you to enter again):

```bash
docker compose exec jig jig reset-password
```

Lost both? `jig reset-password --authenticator` also removes the authenticator, and you set up a new one at the next sign-in, with a new code from the log.

### The key file

JIG can unlock its secrets as it starts, from a file holding your recovery key, so automations that need them run before you sign in. The trade: anyone who can read that file can read your secrets. Keep it beside the compose file, out of `jig-data` and its backups, readable by you alone:

```bash
nano jig-key.txt        # paste the recovery key
chmod 600 jig-key.txt
```

Then give it to JIG as a Docker secret, adding these to `compose.yaml`, the first two lines under `jig:` and the rest at the end, with nothing in front:

```yaml
    secrets:
      - jig_key
```

```yaml
secrets:
  jig_key:
    file: ./jig-key.txt
```

and this under `environment`:

```yaml
      - JIG_KEY_FILE=/run/secrets/jig_key
```

After `docker compose up -d`, the log says *The secrets were unlocked with the key file*, or why not. A new recovery key (Preferences › Account) goes in the file too.

### Models

JIG runs language models itself, with llama.cpp. Install it once from **Edit › Preferences… › System › Runtimes**, then add a model in **Preferences › AI › Add Model**, from a Hugging Face repository such as `unsloth/Qwen3-8B-GGUF`, and make it the default chat model in **Default Models**. [A chat with an agent](../docs/getting-started/chat-with-files.md#a-model) walks through it. Agents' memory uses an embedding model that ships with JIG, downloaded the first time it's needed. Online services (OpenAI, Anthropic, Google) are added in **Model Providers**, with your own key ([connections](../docs/ai/models/connections.md)).

### Ollama, if you use it

Set `OLLAMA_HOST` in `.env` before the first start, or add an Ollama connection in **Preferences › AI › Model Providers** later. On **Docker Desktop**, `host.docker.internal` reaches Ollama on this machine as it is.

On **Linux**, Ollama listens only on `127.0.0.1` unless told otherwise, which the container can't reach. Tell it to listen on every address:

```bash
sudo systemctl edit ollama
```

```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0"
```

```bash
sudo systemctl restart ollama
```

That also opens Ollama to your network, so let your firewall decide who can reach port 11434. If Ollama runs in Docker with its port published, it's reachable already.

Check from JIG in **Edit › Preferences… › AI › Model Providers**: **Test Connection** says whether it reached Ollama and how many models it has.

## From another machine

To run JIG on a server, such as a Proxmox container or VM on your home server, and use it from another machine's browser.

> **Whoever signs in can do anything you can**: read, change and delete the files in its folders, and run workflows, which can run programs in the container. Sign-in keeps others out, but open it only on a network you trust, never forward its port from the internet, and prefer a [reverse proxy](#behind-a-reverse-proxy) with HTTPS, so your password doesn't cross the network as plain text.

**On your network.** In `.env`, set `ADDRESS` to `0.0.0.0`, so the port opens on every address of the server, and `JIG_ALLOWED_HOSTS` to the names and addresses you'll type in the browser, separated by commas, such as `JIG_ALLOWED_HOSTS=192.168.1.50,jig.home.lan`. Then `docker compose up -d` again, and open `http://192.168.1.50:8730`.

JIG answers only to names it knows, so a browser using any other (even the server's address) gets *JIG doesn't answer to the name …*: add that name to `JIG_ALLOWED_HOSTS`. This keeps other websites from reaching JIG through your browser; it doesn't keep anyone out.

Over plain HTTP, browsers hold back a few features from any site that isn't `localhost`: JIG works, but can't read the clipboard from a menu (Ctrl+V still pastes). A reverse proxy with HTTPS gives them back.

**In Proxmox**, Docker in an LXC container needs **Options › Features › Nesting** on (and **keyctl**, for an unprivileged one); a VM needs nothing. Use the container's or VM's address above.

### Behind a reverse proxy

The better way: a reverse proxy such as nginx, or Nginx Proxy Manager, in front of JIG, giving it HTTPS. Add the name it answers on to `JIG_ALLOWED_HOSTS`, such as `JIG_ALLOWED_HOSTS=jig.home.lan`. With the proxy on the same machine, leave `ADDRESS` on `127.0.0.1`, so only the proxy reaches JIG. On another machine, set it to `0.0.0.0` and let your firewall allow only the proxy to reach the port.

**Tell JIG which address is the proxy's.** JIG slows down and then blocks an address after wrong sign-ins, so it must see each browser's address rather than the proxy's, or a few wrong tries from anywhere would block you too. Sign in once through the proxy, then look for the address JIG saw:

```bash
docker compose logs jig | grep "Signed in, from"
```

That's the proxy's. Put it in `JIG_TRUSTED_PROXIES` in `.env`, such as `JIG_TRUSTED_PROXIES=192.168.1.10`, and `docker compose up -d` again: JIG then takes the browser's address from the proxy's `X-Forwarded-For`. Name only proxies: anyone JIG trusts could tell it any address.

**A proxy on the same machine** reaches JIG from Docker's gateway, such as `172.18.0.1`, the address you'll see above. Name the gateway alone: `JIG_TRUSTED_PROXIES=172.18.0.1`, so nothing else on Docker's networks is believed. Your network's gateway is the `Gateway` that `docker network inspect <the project's network>` shows (`docker network ls` lists them). If it changes between starts, Docker's own networks, `JIG_TRUSTED_PROXIES=172.16.0.0/12`, are the fallback, trusting every container on them. Until you do, every browser counts as that one address, so a few wrong sign-ins from anyone would block you too; Preferences › Account warns of it.

The proxy must pass WebSockets through: JIG's runs, chat and live updates use them. In nginx:

```nginx
server {
    listen 443 ssl;
    server_name jig.home.lan;
    ssl_certificate     /etc/nginx/certs/jig.crt;
    ssl_certificate_key /etc/nginx/certs/jig.key;

    client_max_body_size 0;

    location / {
        proxy_pass http://127.0.0.1:8730;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 1h;
    }
}
```

In Nginx Proxy Manager, turn on **Websockets Support** in the proxy host; it sends `X-Forwarded-For` already. A password in front of JIG (nginx's `auth_basic`, or an **Access List**) is fine too, as a second door.

## A GPU

JIG doesn't need a GPU: its own runtime runs language models on the processor, more slowly. Passing one through lets JIG do three more things: run models on it (Preferences › System › Runtimes, NVIDIA's only for now), estimate how much of a model fits in the GPU's memory, and encode video on it in the Save Media node. Add the lines for yours under `jig:` in `compose.yaml`.

*NVIDIA*, with the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) installed, and a driver of version 570 or later for JIG's runtime to use it (`nvidia-smi` says). When Ollama runs on this machine, also add `- JIG_OLLAMA_LOCAL=1` under `environment`, so JIG reads the GPU's memory.

```yaml
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              capabilities: [compute, utility, video]
```

*AMD or Intel*, for video, with the number of your machine's `render` group (`getent group render`):

```yaml
    devices:
      - /dev/dri:/dev/dri
    group_add:
      - "105"
```

AMD cards' memory is read without anything added.

## Updates

Your `compose.yaml` names the `latest` tag, which is always the newest release, so updating is one command, which downloads the new release and restarts JIG on it. Your workflows and settings stay in `jig-data`.

```bash
docker compose up -d --pull always
```

The version you're running is in the status bar and in **About JIG** (the JIG logo at the top left), and What's New opens on what it brought once you've updated.

The image has other tags ([releases.md](../docs/architecture/deployment/releases.md#the-image)):

| Tag | Is |
|---|---|
| `latest` | The newest release |
| `v0.8` | The newest release of one line, its fixes included |
| `v0.8.0` | One release, which never moves |
| `dev` | The newest build, test builds before a release included |

To stay on one release, put its tag in place of `latest` in `compose.yaml`, and put `latest` back to follow the new ones again.

## Where your data lives

Everything JIG keeps is in `jig-data`, which the container sees as `/jig` ([Files and storage](../docs/architecture/deployment/running.md#files-and-storage)):

| Folder | Holds | Back up? |
|---|---|---|
| `config/` | Settings, the account, SSH keys and the secrets, sealed with your password | Yes |
| `data/` | Your work: workflows, agents, chats, tasks, dashboards and the rest, the database, and the runtimes and models downloaded | Yes (`runtimes/` and `models/` can be downloaded again) |
| `cache/` | Scratch space and the pictures runs make, swept as nothing uses them | No |
| `logs/` | The activity log and `jig.log`, rotated | If wanted |

`files` beside it is yours, and so are any [more folders](#more-folders) you give JIG. To move JIG to another machine, stop it and copy the whole folder. **File › Export Backup…** writes everything you've made into one file, which **File › Import…** brings back ([library/sharing/exporting.md](../docs/library/sharing/exporting.md)).

## Stopping and uninstalling

```bash
docker compose down
```

stops JIG and removes the container, keeping `jig-data` and `files`; `docker compose up -d` starts it again as it was. To remove JIG entirely, delete the folder, and remove the image to free its space:

```bash
docker image rm jigisgreat/jig:latest
```
