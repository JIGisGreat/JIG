"""Where JIG keeps its files (docs/architecture/deployment/running.md#files-and-storage).

JIG is an application, so each kind of file has one known location:

- ``config``: settings (``settings.json``). Small; back it up.
- ``data``: the user's work: ``workflows/``, and later installed node packs. Back it up.
- ``cache``: anything that can be rebuilt: ``tmp/`` scratch space (each engine process
  gets its own folder, removed on shutdown), later downloads and model caches. Safe to
  delete while the engine is stopped.
- ``files``: the default folder for relative paths in file nodes. Nodes can still read
  and write anywhere the user running the engine can.
- ``logs``: the activity and engine logs, rotated (docs/architecture/logging.md#log-files).

Each location is resolved, highest priority first, from its own variable (``JIG_CONFIG_DIR``,
``JIG_DATA_DIR``, ``JIG_CACHE_DIR``, ``JIG_FILES_DIR``, ``JIG_LOGS_DIR``), then from ``JIG_HOME``
(``$JIG_HOME/config``, ``/data``, ``/cache``, ``/files``, ``/logs``: one folder for Docker volumes
and portable installs), then from the platform's conventions.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import platformdirs

from .path_cache import CachePaths
from .path_data import LANGUAGE_MODELS as LANGUAGE_MODELS  # re-exported: path_setup.py
from .path_data import DataPaths

APP = "jig"
# Each kind of image model's folder in `models/`, as ComfyUI's
# (docs/ai/models/image-runtime.md#image-model-files)
IMAGE_MODEL_KINDS = ("diffusion_models", "text_encoders", "vae", "loras", "checkpoints")
IMAGE_MODEL_KINDS += ("upscale_models", "face_restorers", "face_detectors", "depth_models")
IMAGE_MODEL_KINDS += ("background_models", "segment_models", "speech_models", "controlnet")
IMAGE_MODEL_KINDS += ("music_models", "3d_models", "clip_vision")


@dataclass(frozen=True)
class Paths(DataPaths, CachePaths):
    """Each location, and each kind of file in it: the config folder's here, the data folder's
    in `DataPaths`, the cache's in `CachePaths`."""

    config: Path
    data: Path
    cache: Path
    files: Path
    logs: Path

    @property
    def app(self) -> Path:
        """Where JIG keeps itself, as one folder for the File Browser's App place: the folder
        holding config, data, cache and logs when they share one (``JIG_HOME``, Docker), else
        data, where the user's work is kept."""
        parents = {p.parent for p in (self.config, self.data, self.cache, self.logs)}
        return parents.pop() if len(parents) == 1 else self.data

    @property
    def settings(self) -> Path:
        return self.config / "settings.json"

    @property
    def account(self) -> Path:
        """The account: its password's hash, its authenticator and its keys
        (docs/architecture/sign-in/README.md)."""
        return self.config / "account.json"

    @property
    def sessions(self) -> Path:
        """The browsers signed in, each kept as its cookie's hash
        (docs/architecture/sign-in/sessions.md#sessions)."""
        return self.config / "sessions.json"

    @property
    def browsers(self) -> Path:
        """The browsers that have signed in before, each kept as its cookie's hash
        (docs/architecture/safeguards/automated-attacks.md#new-browsers)."""
        return self.config / "browsers.json"

    @property
    def ssh_keys(self) -> Path:
        """The SSH keys JIG keeps, sealed (docs/architecture/ssh-keys/README.md)."""
        return self.config / "ssh_keys.json"

    @property
    def known_hosts(self) -> Path:
        """The SSH hosts JIG trusts (docs/architecture/ssh-keys/hosts.md#known-hosts)."""
        return self.config / "known_hosts"

    @property
    def ssh_config(self) -> Path:
        """JIG's SSH config, its host nicknames
        (docs/architecture/ssh-keys/hosts.md#host-nicknames)."""
        return self.config / "ssh_config"

    @property
    def trusted_signers(self) -> Path:
        """The keys whose packages JIG trusts (docs/library/sharing/signing.md#trusted-signers)."""
        return self.config / "trusted_signers"

    @property
    def own_signers(self) -> Path:
        """The SSH keys the user has signed a package with, their own
        (docs/library/sharing/signing.md#your-own-keys)."""
        return self.config / "own_signers"

    @property
    def limits(self) -> Path:
        """The limits on what goes out, as Preferences raised or lowered them
        (docs/architecture/safeguards/what-goes-out.md#the-limits)."""
        return self.config / "limits.json"

    @property
    def layout(self) -> Path:
        """The window layout: workspaces and areas (docs/editors/window/README.md)."""
        return self.config / "layout.json"

    @property
    def backgrounds(self) -> Path:
        """Pictures shown behind editors, set in Preferences or an area's Editor Settings
        (docs/editors/window/backgrounds.md); named by content, as the layout names them."""
        return self.config / "backgrounds"

    @property
    def files_trash(self) -> Path:
        """The trash for what's deleted on the files folder's disk when it isn't the data
        folder's (Docker's volumes), hidden at its top (docs/editors/file-browser/trash.md)."""
        return self.files / ".jig-trash"

    def describe(self) -> dict[str, str]:
        return {
            "config": str(self.config),
            "data": str(self.data),
            "workflows": str(self.workflows),
            "cache": str(self.cache),
            "files": str(self.files),
            "logs": str(self.logs),
            # Folders inside them that are large or kept apart (Preferences › System › Locations).
            "models": str(self.models),
            "runtimes": str(self.runtimes),
            "database": str(self.database),
        }

    def prepare(self) -> None:
        """Create the folders the engine writes to and clear what a crashed process left
        (`path_setup.py`)."""
        from .path_setup import prepare

        prepare(self)

    @classmethod
    def under(cls, home: Path) -> Paths:
        """Everything in one folder (Docker, portable installs, tests)."""
        return cls(home / "config", home / "data", home / "cache", home / "files", home / "logs")


def _platform() -> Paths:
    # Linux: ~/.config/jig, ~/.local/share/jig, ~/.cache/jig (XDG variables
    # respected). macOS: ~/Library/Application Support/jig and ~/Library/Caches/jig.
    # Windows: %LOCALAPPDATA%\jig (cache under it).
    return Paths(
        config=Path(platformdirs.user_config_dir(APP, appauthor=False)),
        data=Path(platformdirs.user_data_dir(APP, appauthor=False)),
        cache=Path(platformdirs.user_cache_dir(APP, appauthor=False)),
        files=Path.home() / "JIG",
        # Linux: ~/.local/state/jig/logs (XDG_STATE_HOME respected).
        logs=Path(platformdirs.user_state_dir(APP, appauthor=False)) / "logs",
    )


def resolve_paths(env: Mapping[str, str] | None = None) -> Paths:
    env = os.environ if env is None else env
    base = Paths.under(Path(env["JIG_HOME"]).expanduser()) if env.get("JIG_HOME") else _platform()

    def pick(name: str, fallback: Path) -> Path:
        value = env.get(f"JIG_{name}_DIR")
        return Path(value).expanduser() if value else fallback

    return Paths(
        config=pick("CONFIG", base.config),
        data=pick("DATA", base.data),
        cache=pick("CACHE", base.cache),
        files=pick("FILES", base.files),
        logs=pick("LOGS", base.logs),
    )
