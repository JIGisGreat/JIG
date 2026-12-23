"""JIG's version, the build it was made from, and what it runs on
(docs/architecture/deployment/running.md#version).

`VERSION` is the package's, the one `pyproject.toml` and `package.json` share. `BUILD` names the
exact build: the image is given `git describe`'s name when it's built (`JIG_BUILD`), the package
has it in a file beside this one (`BUILD`, written as it's built), and a source tree asks Git once
at start. Empty when none knows. `SOURCE` is where JIG's source is, the package's Source
address (`[project.urls]` in `pyproject.toml`), which About JIG and a site's Source Code Link
offer (docs/architecture/deployment/releases.md#source-code).

The package also carries the built editor (`editor/`), served when there's no `build/` beside
the engine (docs/architecture/deployment/releases.md#the-package).
"""

from __future__ import annotations

import os
import platform
import subprocess
import sys
from collections.abc import Mapping
from importlib.metadata import PackageNotFoundError, metadata
from importlib.metadata import version as package_version
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .paths import Paths

# The repository, when the engine runs from one (engine/jig/version.py → ../..).
REPO = Path(__file__).resolve().parents[2]
# What the package has beside its code: the build's name and the built editor.
PACKAGED = Path(__file__).resolve().parent

try:
    VERSION = package_version("jig")
except PackageNotFoundError:  # running from a source tree without installing
    VERSION = "0.0.0"


def source(package: str = "jig") -> str:
    """The package's Source address, from its `Project-URL`s, or "" when it has none."""
    try:
        urls = metadata(package).get_all("Project-URL") or []
    except PackageNotFoundError:
        return ""
    for line in urls:
        label, _, url = line.partition(",")
        if label.strip().casefold() == "source":
            return url.strip()
    return ""


SOURCE = source()


def git(repo: Path, *args: str) -> str:
    """Git's answer in `repo`, or "" when it fails. Without optional locks, so a dev engine
    reloading never holds `.git/index.lock` while the developer commits."""
    try:
        done = subprocess.run(
            ["git", *args],
            cwd=repo,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip()


def describe(repo: Path = REPO) -> str:
    """`git describe`'s name for the checkout at `repo` (`v0.1-test.1-4-g622071a`, with `-dirty`
    for uncommitted changes), or "" when it isn't one or Git isn't there. `-dirty` is added from
    `git status`, since `describe --dirty` writes the index."""
    if not (repo / ".git").exists():
        return ""
    name = git(repo, "describe", "--tags", "--always")
    if name and git(repo, "status", "--porcelain", "--untracked-files=no"):
        name += "-dirty"
    return name


def packaged(name: str, package: Path = PACKAGED) -> str:
    """What the package was given in the file `name` as it was built, or "" outside one."""
    try:
        return (package / name).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def build(
    environ: Mapping[str, str] = os.environ, repo: Path = REPO, package: Path = PACKAGED
) -> str:
    """The image's `JIG_BUILD`, else the package's, else the source tree's name."""
    return environ.get("JIG_BUILD", "").strip() or packaged("BUILD", package) or describe(repo)


def editor(
    environ: Mapping[str, str] = os.environ, repo: Path = REPO, package: Path = PACKAGED
) -> Path:
    """Where the built editor is: `JIG_STATIC_DIR`, else the repository's `build/` (`npm run
    build`), else the package's. With none, the engine serves only `/api`."""
    if environ.get("JIG_STATIC_DIR"):
        return Path(environ["JIG_STATIC_DIR"])
    built = repo / "build"
    return built if (built / "index.html").is_file() else package / "editor"


BUILD = build()


def about() -> dict[str, str]:
    return {"version": VERSION, "build": BUILD, "source": SOURCE}


def system(paths: Paths) -> dict:
    """Which JIG this is and what it runs on, as About JIG shows it."""
    return {
        **about(),
        "python": sys.version.split()[0],
        "platform": platform.platform(terse=True),
        "pid": os.getpid(),
        "paths": paths.describe(),
    }
