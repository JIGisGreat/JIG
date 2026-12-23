"""Copying, moving and deleting, which never reach the home folder or above while developing
(`protected`, docs/architecture/deployment/access.md#access)."""

from __future__ import annotations

import contextlib
import os
import shutil
from pathlib import Path

from .refused import Taken


def _check_move(source: Path, target: Path, overwrite: bool) -> None:
    if not source.exists() and not source.is_symlink():
        raise FileNotFoundError(f"Nothing at {source}")
    if target == source:
        raise FileExistsError(f"{source.name} is already there")
    if source.is_dir() and target.resolve().is_relative_to(source.resolve()):
        raise ValueError(f"{source.name} can't go inside itself")
    if target.exists() and not _same(source, target):
        if not overwrite:
            raise Taken(target)
        if target.is_dir() != source.is_dir():
            raise FileExistsError(
                f"{target} is a {'folder' if target.is_dir() else 'file'}, so it can't be replaced "
                f"by a {'folder' if source.is_dir() else 'file'}"
            )


def _same(a: Path, b: Path) -> bool:
    """The same file under two names: a change of case on a filesystem that ignores case."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _homes() -> set[Path]:
    """The user's home folder, as `HOME` gives it and as the system's account says, each as
    written and with links followed: a scratch engine's `HOME` is its own, and the real one
    must stay out of reach too."""
    homes = [Path.home()]
    if os.name != "nt":
        import pwd

        with contextlib.suppress(KeyError):
            homes.append(Path(pwd.getpwuid(os.getuid()).pw_dir))
    return {p for h in homes for p in (Path(os.path.abspath(h)), h.resolve())}


def protecting_home() -> bool:
    """Whether `protected` applies: while developing JIG (`jig --reload`, scratch engines and the
    engine's tests set `JIG_PROTECT_HOME`), where one wrong path in code being written mustn't
    cost the developer their home. A user's own JIG deletes what they ask, as Blender does."""
    return os.environ.get("JIG_PROTECT_HOME", "") not in ("", "0")


def protected(path: Path) -> bool:
    """While developing (`protecting_home`), the home folder and every folder above it, the
    filesystem's root among them: never deleted, emptied, moved or replaced, whatever asks (a
    node, the File Browser, Delete Everything)."""
    if not protecting_home():
        return False
    homes = _homes()
    # A link to one is only the link: removing it leaves what it points to.
    forms = {Path(os.path.abspath(path))} | (set() if path.is_symlink() else {path.resolve()})
    if any(p == p.parent or any(p == h or p in h.parents for h in homes) for p in forms):
        return True
    # The same folder by another name: macOS's and Windows' disks ignore case (`/users/me`).
    return not path.is_symlink() and any(
        _same(path, folder) for h in homes for folder in (h, *h.parents)
    )


def guard(path: Path) -> None:
    """Refuse a protected folder (`protected`)."""
    if protected(path):
        raise PermissionError(
            f"{path} is your home folder or a folder it's in, which JIG doesn't delete, "
            "empty, move or replace while JIG_PROTECT_HOME is set"
        )


def remove(path: Path) -> None:
    """Delete a file, a link or a folder with everything in it, unless it's protected."""
    guard(path)
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink()


def copy(source: Path, target: Path, overwrite: bool = False) -> Path:
    """Copy a file or a folder with everything in it."""
    _check_move(source, target, overwrite)
    if target.exists() and _same(source, target):
        raise FileExistsError(f"{source.name} can't be copied onto itself")
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.is_dir() and not source.is_symlink():
        if target.exists():
            remove(target)
        shutil.copytree(source, target, symlinks=True)
    else:
        shutil.copy2(source, target, follow_symlinks=False)
    return target


def move(source: Path, target: Path, overwrite: bool = False) -> Path:
    """Move or rename a file or folder."""
    guard(source)
    _check_move(source, target, overwrite)
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not _same(source, target):
        remove(target)
    shutil.move(source, target)
    return target


def delete(path: Path, contents: bool = False) -> Path:
    """Delete a file, or a folder: an empty one, or with `contents` everything in it. Deleted
    things don't go to the system's trash, as in Blender's File Browser. Never the home folder
    or one it's in (`guard`)."""
    guard(path)
    if not path.exists() and not path.is_symlink():
        raise FileNotFoundError(f"Nothing at {path}")
    if path.is_dir() and not path.is_symlink():
        if any(path.iterdir()) and not contents:
            raise OSError(f"{path.name} isn't empty. Turn on Folder Contents to delete it all")
        shutil.rmtree(path)
    else:
        path.unlink()
    return path


def make_folder(path: Path) -> Path:
    """Make a folder and its parents. One that's already there is fine."""
    if path.exists() and not path.is_dir():
        raise FileExistsError(f"{path} is a file")
    path.mkdir(parents=True, exist_ok=True)
    return path


def count(path: Path) -> int:
    """How many files and folders are inside a folder, all the way down (for asking first)."""
    n = 0
    stack = [path]
    while stack:
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    n += 1
                    if e.is_dir(follow_symlinks=False):
                        stack.append(Path(e.path))
        except OSError:
            continue
    return n
