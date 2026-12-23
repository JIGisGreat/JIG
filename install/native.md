# Installing JIG without Docker

JIG also installs as a program of its own, on macOS, Windows or Linux, without Docker. On a Mac it's the only way JIG's own runtimes can use the GPU, which a container can't reach. It's the same JIG as the image, with two differences: it runs as you, so it can reach every folder you can, and it keeps its files in your system's usual folders rather than `jig-data`.

This page covers what's different from [the Docker guide](README.md); everything else there, your account, models and reaching JIG from another machine, holds here too. A JIG in Docker and one installed this way keep separate files, so they can sit side by side, on different ports.

## Prerequisites

- **uv**, which installs JIG and the Python it runs on ([docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/)). On macOS and Linux, in a terminal: `curl -LsSf https://astral.sh/uv/install.sh | sh`. On Windows, in PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`. Then open a new terminal.
- **Git and FFmpeg**, for the Git nodes and the Media nodes. On macOS with [Homebrew](https://brew.sh/): `brew install git ffmpeg`. On Windows: `winget install Git.Git Gyan.FFmpeg`. On Linux, your package manager's `git` and `ffmpeg`.
- **An authenticator app**, as in the [Docker guide](README.md#prerequisites).
- **For pictures on a Mac**, Apple's chip (M1 or later), macOS 14 or later, and a Python made for Apple's chips: the one uv downloads is, unless uv itself runs under Rosetta. An Intel Mac runs JIG, and language models on its processor.

## Install

Install JIG, the same command on every system:

```bash
uv tool install --python 3.12 --index https://docs.jigisgreat.ca/simple/ jig
```

The package is attached to each [release on GitHub](https://github.com/JIGisGreat/JIG/releases), and the index on JIG's docs site lists them, so uv finds the newest. `jig` asks for the newest release, and `--python 3.12` is the Python JIG is tested on, which uv downloads if it's missing. To follow test builds as well, ask for one by its development version instead, such as `"jig>=0.8.0.dev0"` ([versions](../docs/architecture/deployment/releases.md#the-package)). If your terminal then says it doesn't know `jig`, run `uv tool update-shell` and open a new one.

## Start Up

```bash
jig
```

Open [http://localhost:8730](http://localhost:8730). JIG runs while the terminal stays open, its log shown there, and `Ctrl+C` stops it. On another port: `jig --port 8740`. The first start downloads JIG's database server, about 25 MB, so it needs the internet once.

The first time, JIG opens on setup, as in [Your account](README.md#your-account), with the setup code from the terminal, in the line *JIG's setup code is …*, ten letters and digits. A forgotten password is `jig reset-password`, in another terminal.

**Where it keeps things:** `jig paths` lists the folders. `config` and `data` hold your settings and work, so back them up. `files` is `~/JIG` (in your home folder, on Windows too), the **Home** place of the File Browser and where file nodes read and write when given a relative path. Any other folder is reached by its own path, with nothing to add.

## Settings

The settings Docker's `.env` holds are set otherwise:

- **Models** are JIG's own, as in the [Docker guide](README.md#models). If you use Ollama, add an Ollama connection in **Preferences › AI › Model Providers**: empty, its address is `localhost:11434`, or give another, such as `http://192.168.1.20:11434`. And the time zone is your system's.
- **From another machine**, start JIG listening on every address, with the names you'll use, as [From another machine](README.md#from-another-machine) explains. On macOS and Linux: `JIG_ALLOWED_HOSTS=192.168.1.50 jig --host 0.0.0.0`. In PowerShell: `$env:JIG_ALLOWED_HOSTS = "192.168.1.50"; jig --host 0.0.0.0`. Behind a reverse proxy, leave the host as it is.
- **The key file** ([what it trades](README.md#the-key-file)) is named the same way, a file only you can read, outside JIG's folders: `JIG_KEY_FILE=~/jig-key.txt jig`, after `chmod 600 ~/jig-key.txt`; in PowerShell, `$env:JIG_KEY_FILE = "$HOME\jig-key.txt"; jig`.

## A GPU

Nothing is passed through: JIG finds the GPU itself. Install its runtimes in **Preferences › System › Runtimes**, which offers the build for your machine.

- **A Mac with Apple's chip:** llama.cpp's Metal build for language models and PyTorch's for pictures, using the memory the GPU shares with the system.
- **Windows or Linux with NVIDIA:** a driver of version 580 or later for the newest builds; older drivers get a CUDA 12 build, and Preferences says which yours takes.
- **Video** is encoded with what your FFmpeg supports.

## Updates

```bash
uv tool upgrade jig
```

Then stop JIG and start it again. The version you're running is in the status bar and in **About JIG**.

To stay on one version, install it by its number, the install command above with `"jig==0.8.0"`; a test build's is its development version (`v0.8-test.2` is `0.8.0.dev2`). The command as it's written above follows the new releases again.

## Uninstalling

```bash
uv tool uninstall jig
```

removes the program, keeping your settings and work. To remove those too, delete the folders `jig paths` lists, before uninstalling.
