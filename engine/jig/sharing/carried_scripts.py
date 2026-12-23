"""Python Scripts' files carried in a package (docs/library/sharing/packages.md#scripts-carried): a
File mode Python Script's `.py` file and the local modules it imports, found by reading their
imports with `ast` (nothing is run), go under `scripts/<folder>/` as they're laid out beside it; the
node's Script names that place in the files folder, where an import puts them.

    scripts/<folder>/<script>.py     scripts/<folder>/<module>.py, scripts/<folder>/<pkg>/…

Only files in the script's own folder and the folders under it go, never one a link leads out
of; the standard library and installed packages are left to the Python that runs it."""

from __future__ import annotations

import ast
import copy
import re
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

from .packages import same_file
from .zips import sound

SCRIPTS = "scripts/"
SCRIPT_NODE = "system.python_script"
# A module larger than this goes, but isn't read for what it imports.
MOST = 16 * 2**20
# What an export couldn't carry, in its manifest, as Inspect shows it (`secret_inputs`' too).
NOT_CARRIED = "scripts_not_carried"
SHOWN, LONGEST = 200, 300


def script_nodes(doc: Any) -> Iterator[tuple[dict[str, Any], str | None]]:
    """A workflow's Python Scripts that may run a file, at every group, each with its Script as
    typed, or None when links give it. One whose Mode is Code is left out; one whose Mode comes
    from links isn't, as it may be File."""
    groups = doc.get("groups") if isinstance(doc, dict) else None
    for group in (groups or {}).values():
        if not isinstance(group, dict):
            continue
        links = group.get("links") or []
        linked = {tuple(x.get("to") or ()) for x in links if isinstance(x, dict)}
        for n in group.get("nodes") or []:
            if not isinstance(n, dict) or n.get("type") != SCRIPT_NODE:
                continue
            values = n.get("values") or {}
            if (n.get("id"), "mode") not in linked and values.get("mode") == "code":
                continue
            given = None if (n.get("id"), "script") in linked else values.get("script")
            yield n, None if given is None else str(given)


# ── Finding the modules ──────────────────────────────────────────────────────


def _inside(path: Path, real: Path, folder: bool = False) -> bool:
    """Whether `path` is a file (or a folder) that is in `real` once its links are followed."""
    try:
        if not (path.is_dir() if folder else path.is_file()):
            return False
        return path.resolve().is_relative_to(real)
    except (OSError, RuntimeError):  # a loop of links
        return False


def _found(root: Path, real: Path, names: list[str]) -> list[tuple[str, ...]]:
    """The files under `root` that importing the dotted `names` reads, as Python's path finder
    looks: each package's `__init__.py`, then the module; a folder without one is a namespace
    package. Empty when the first name isn't here (the standard library, an installed one)."""
    out: list[tuple[str, ...]] = []
    for i, name in enumerate(names):
        if not name.isidentifier():
            break
        head = tuple(names[:i])
        if _inside(root.joinpath(*head, name, "__init__.py"), real):
            out.append((*head, name, "__init__.py"))
        elif _inside(root.joinpath(*head, f"{name}.py"), real):
            out.append((*head, f"{name}.py"))
            break  # What follows is something in the module, not a module.
        elif not _inside(root.joinpath(*head, name), real, folder=True):
            break
    return out


def _imported(tree: ast.AST, package: tuple[str, ...]) -> Iterator[list[str]]:
    """The dotted names a module's imports may read, from the root of its script's folder:
    `import a.b`, `from a import b` (b may be a module), relative imports from `package`, and
    `importlib.import_module` or `__import__` given a constant name."""
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if node.level - 1 > len(package):
                    continue  # Above the script's folder.
                base = list(package[: len(package) - (node.level - 1)])
            else:
                base = []
            names = base + (node.module.split(".") if node.module else [])
            if names:
                yield names
            for alias in node.names:
                if alias.name != "*":
                    yield [*names, alias.name]
        elif isinstance(node, ast.Call) and node.args:
            f, first = node.func, node.args[0]
            called = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", None)
            if (
                called in ("import_module", "__import__")
                and isinstance(first, ast.Constant)
                and isinstance(first.value, str)
                and not first.value.startswith(".")
            ):
                yield first.value.split(".")


def _parsed(path: Path) -> ast.AST | None:
    try:
        if path.stat().st_size > MOST:
            return None
        return ast.parse(path.read_bytes(), str(path))
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):
        return None  # It goes as it is; Python says what's wrong when it runs.


def local_modules(script: Path) -> list[str]:
    """The script's name and the paths, from its folder, of the local modules it imports and
    what they import in turn, as Python would find them with the folder first on `sys.path`.
    A worklist with what's been read, so modules that import each other are read once."""
    root = script.parent
    real = root.resolve()
    seen: set[tuple[str, ...]] = {(script.name,)}
    todo: list[tuple[Path, tuple[str, ...]]] = [(script, ())]
    while todo:
        path, package = todo.pop()
        tree = _parsed(path)
        if tree is None:
            continue
        for names in _imported(tree, package):
            for parts in _found(root, real, names):
                if parts not in seen:
                    seen.add(parts)
                    todo.append((root.joinpath(*parts), parts[:-1]))
    rest = sorted("/".join(p) for p in seen if p != (script.name,))
    return [script.name, *rest]


# ── Exporting ────────────────────────────────────────────────────────────────


def _folder_name(folder: Path, script: Path) -> str:
    name = re.sub(r"[^\w .()+,=@-]", "_", folder.name).strip(" .")
    return name or re.sub(r"[^\w-]", "_", script.stem) or "script"


def carry(
    workflows: Mapping[str, Any], resolve: Callable[[str], Path]
) -> tuple[dict[str, Any], dict[str, Path], list[str]]:
    """The workflows with each File mode Python Script's Script made the place its files go,
    `scripts/<folder>/<script>.py` (folders named after the script's own, `.001` after another
    folder of that name), the files by their path in the package, and what can't go, in words:
    a Script given by links, which isn't known until it runs, or one that isn't there."""
    scripts: dict[Path, list[str]] = {}  # each script's folder, as its files are found
    places: list[tuple[str, str, Path]] = []  # each workflow's Scripts as typed
    not_carried: list[str] = []
    for pid, doc in workflows.items():
        for n, given in script_nodes(doc):
            where = f"“{doc.get('name') or pid}”: {n.get('label') or 'Python Script'} › Script"
            if given is None:
                not_carried.append(f"{where}, from links")
                continue
            if not given.strip():
                continue
            try:
                path = resolve(given)
            except ValueError:
                path = None
            if path is None or not path.is_file() or not sound(path.name):
                not_carried.append(f"{where}, not found")
                continue
            got = scripts.setdefault(path.parent, [])
            got += [m for m in local_modules(path) if m not in got]
            places.append((pid, given, path))
    names: dict[Path, str] = {}
    taken: set[str] = set()
    for folder in sorted(scripts, key=str):  # by path, so the same each time
        first = next(p.name for _, _, p in places if p.parent == folder)
        base = name = _folder_name(folder, Path(first))
        number = 0
        while name in taken:
            number += 1
            name = f"{base}.{number:03d}"
        taken.add(name)
        names[folder] = name
    out = dict(workflows)
    found: dict[str, Path] = {}
    for folder, modules in scripts.items():
        for m in modules:
            if sound(m):
                found[f"{SCRIPTS}{names[folder]}/{m}"] = folder / m
    for pid, doc in workflows.items():
        given_places = {g: p for q, g, p in places if q == pid}
        if not given_places:
            continue
        out[pid] = doc = copy.deepcopy(doc)
        for n, given in script_nodes(doc):
            if given in given_places:
                path = given_places[given]
                n["values"]["script"] = f"{SCRIPTS}{names[path.parent]}/{path.name}"
    return out, dict(sorted(found.items())), not_carried


def not_carried(meta: Mapping[str, Any]) -> list[str]:
    """What a package's manifest says it couldn't carry, as Inspect shows it."""
    listed = meta.get(NOT_CARRIED)
    if not isinstance(listed, list):
        return []
    return [x[:LONGEST] for x in listed if isinstance(x, str)][:SHOWN]


# ── Importing ────────────────────────────────────────────────────────────────


def folders_in(found: Mapping[str, Any]) -> dict[str, list[str]]:
    """A package's carried scripts by folder name, each folder's files by their path in it."""
    out: dict[str, list[str]] = {}
    for p in found:
        parts = p.split("/")
        if p.startswith(SCRIPTS) and len(parts) >= 3:
            out.setdefault(parts[1], []).append("/".join(parts[2:]))
    return out


def _takes(target: Path, found: Mapping[str, Any], name: str, files: list[str]) -> bool:
    """Whether a package's folder of scripts can go at `target`: nothing's there, or the same
    files are, as an import of it before left them."""
    if not (target.exists() or target.is_symlink()):
        return True
    return target.is_dir() and all(
        (target / f).is_file() and same_file(found, f"{SCRIPTS}{name}/{f}", target / f)
        for f in files
    )


def placed(
    workflows: Mapping[str, Any], found: Mapping[str, Any], here: Path
) -> tuple[dict[str, Any], dict[str, str]]:
    """Where a package's scripts go in `here` (the files folder's `scripts/`): each folder under
    its own name, unless something else is there; then the first of `.001`, `.002`… that's free
    or holds the same files, as an import before left them. Nothing here is ever written over.
    Returns the workflows with their Scripts following, and each folder's place by its name in
    the package."""
    moved: dict[str, str] = {}
    taken: set[str] = set()
    for name, files in sorted(folders_in(found).items()):
        base, number, place = name, 0, name
        while place in taken or not _takes(here / place, found, name, files):
            number += 1
            place = f"{base}.{number:03d}"
        taken.add(place)
        moved[name] = place
    return _rewritten(workflows, moved), moved


def _rewritten(workflows: Mapping[str, Any], moved: Mapping[str, str]) -> dict[str, Any]:
    """The workflows with each Script under a moved folder following it."""
    out = dict(workflows)
    for pid, doc in workflows.items():
        changed = None
        for n, given in script_nodes(doc):
            parts = (given or "").split("/")
            if len(parts) < 3 or f"{parts[0]}/" != SCRIPTS:
                continue
            new = moved.get(parts[1], parts[1])
            if new == parts[1]:
                continue
            if changed is None:
                changed = copy.deepcopy(doc)
            for m, typed in script_nodes(changed):
                if m.get("id") == n.get("id") and typed == given:
                    m["values"]["script"] = "/".join([parts[0], new, *parts[2:]])
        if changed is not None:
            out[pid] = changed
    return out


def carried_in(file: str | None, paths: list[str], moved: Mapping[str, str]) -> list[str]:
    """The files a Python Script's package carries with it, by their path beside it: those of
    the folder its Script names (`moved` gives a folder's place by its name in the package)."""
    parts = (file or "").split("/")
    if len(parts) < 3 or f"{parts[0]}/" != SCRIPTS:
        return []
    was = next((k for k, v in moved.items() if v == parts[1]), parts[1])
    own = f"{SCRIPTS}{was}/"
    return sorted(p.removeprefix(own) for p in paths if p.startswith(own))


def used(workflows: Mapping[str, Any]) -> set[str]:
    """The folders under `scripts/` that these workflows' Scripts name."""
    out = set()
    for doc in workflows.values():
        for _, given in script_nodes(doc):
            parts = (given or "").split("/")
            if len(parts) >= 3 and f"{parts[0]}/" == SCRIPTS:
                out.add(parts[1])
    return out
