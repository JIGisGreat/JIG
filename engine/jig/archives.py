"""Archives (docs/editors/file-browser/nodes.md#archives-and-encryption): files and folders
compressed into a .zip or a tar and an archive's contents extracted, for Compress and Extract.
Encrypting and decrypting are `encrypting.py`'s.

Writing goes to a temporary file renamed over the target, and extracting to a temporary folder
beside where it lands, so a failure leaves nothing half written. Nothing is extracted outside the
folder it's extracted into: a name that leads out of it (`../`, an absolute path, a link pointing
out) fails the archive before anything is written."""

import os
import posixpath
import shutil
import tarfile
import tempfile
import zipfile
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path, PurePosixPath
from typing import Literal

from . import files
from .messages import msg

# Compress's formats and their labels, which the File Browser gets from `/api/files/archives`.
# Each id is its extension without the dot.
FORMATS = [
    ("zip", msg("Zip (.zip)")),
    ("tar.gz", msg("Tar, gzip (.tar.gz)")),
    ("tar.xz", msg("Tar, xz (.tar.xz)")),
    ("tar", msg("Tar (.tar)")),
]
TAR_MODES: dict[str, Literal["w:gz", "w:xz", "w"]] = {
    "tar.gz": "w:gz",
    "tar.xz": "w:xz",
    "tar": "w",
}
# The system a zip's member says it was made on when its mode is Unix's.
UNIX = 3
# What extracting writes at most, as packages' reading has it (`sharing/zips.py`): all of it,
# and how many times its size in the archive a member (a tar's members together) may unpack to,
# past a first CHUNK. Deflate reaches about 1,000 on repeated bytes; real files stay far under.
MAX_SIZE = 64 * 2**30
MAX_RATIO = 200
CHUNK = 2**20
# What extracting recognizes in a name, longest first, so a folder named for the archive drops
# all of it.
EXTENSIONS = (".tar.gz", ".tar.xz", ".tar.bz2", ".tgz", ".txz", ".tbz2", ".zip", ".tar")


def stem(name: str) -> str:
    """An archive's name without its extension: `photos.tar.gz` → `photos`."""
    lower = name.lower()
    for ext in EXTENSIONS:
        if lower.endswith(ext) and len(name) > len(ext):
            return name[: -len(ext)]
    return Path(name).stem or name


def _walk_all(sources: list[Path], skip: set[Path]) -> Iterator[tuple[Path, str]]:
    """`_walk` over each, in the order given."""
    for one in sources:
        yield from _walk(one, skip)


def _walk(source: Path, skip: set[Path]) -> Iterator[tuple[Path, str]]:
    """Every file and folder in `source` with its name in the archive, folders before what's in
    them, the source's own name first. Links are kept as links, never followed."""
    stack = [(source, source.name)]
    while stack:
        path, name = stack.pop()
        if path in skip:
            continue
        yield path, name
        if path.is_dir() and not path.is_symlink():
            with os.scandir(path) as it:
                children = sorted(it, key=lambda e: e.name, reverse=True)
            stack.extend((Path(e.path), f"{name}/{e.name}") for e in children)


def outermost(sources: list[Path]) -> list[Path]:
    """Each source once, in the order given, leaving out any inside another: a folder carries
    what's in it already."""
    kept: list[Path] = []
    for one in sources:
        if one not in kept and not any(o != one and one.is_relative_to(o) for o in sources):
            kept.append(one)
    return kept


def compress(
    source: Path | Sequence[Path], target: Path, format: str, overwrite: bool = False
) -> Path:
    """A file or folder, or several, compressed into an archive at `target`: each at the top, a
    folder with itself, as the system's own Compress has it. Several can't share a name, in any
    case; one inside another is left to it."""
    if format not in dict(FORMATS):
        raise ValueError(f"Unknown format {format!r}: use one of {', '.join(dict(FORMATS))}")
    sources = [source] if isinstance(source, Path) else list(source)
    if not sources:
        raise ValueError("Nothing to compress")
    for one in sources:
        if not one.exists() and not one.is_symlink():
            raise FileNotFoundError(f"Nothing at {one}")
    sources = outermost(sources)
    # Told apart without case, as on Windows and macOS, where both couldn't be extracted.
    names = [one.name.casefold() for one in sources]
    if len(set(names)) < len(names):
        twice = next(one.name for one in sources if names.count(one.name.casefold()) > 1)
        raise ValueError(f"Two of them are named {twice!r}: an archive's top can't hold both")
    files.check_target(target, overwrite)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".jig-tmp", dir=target.parent)
    tmp = Path(name)
    # Neither the archive being written nor the one it replaces goes inside itself.
    skip = {tmp, target}
    try:
        with os.fdopen(fd, "wb") as f:
            if format == "zip":
                with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED, strict_timestamps=False) as z:
                    for path, arcname in _walk_all(sources, skip):
                        if path.is_symlink():  # as zip and unzip keep one: its target as text
                            info = zipfile.ZipInfo(arcname)
                            info.external_attr = 0o120777 << 16
                            z.writestr(info, os.readlink(path))
                        elif path.is_dir() or path.is_file():  # not a pipe or a device
                            z.write(path, arcname)
            else:
                with tarfile.open(fileobj=f, mode=TAR_MODES[format]) as t:
                    for path, arcname in _walk_all(sources, skip):
                        t.add(path, arcname, recursive=False)
        files.publish(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def inside(name: str) -> PurePosixPath:
    """A member's name as a path inside the folder, or the error saying why it isn't."""
    path = PurePosixPath(name.replace("\\", "/"))
    if path.is_absolute() or ".." in path.parts or (path.parts and ":" in path.parts[0]):
        raise ValueError(f"The archive has {name!r}, which would land outside the folder")
    return path


def unpack(archive: Path, into: Path, links: bool = True, modes: bool = False) -> None:
    """Every member of a .zip or a tar into the folder `into`, by tar's `data` rules, which a
    zip's are made to match: nothing outside it, and no link pointing out of it. Without `links`,
    a zip's link is refused too, as on Windows only a privilege makes one. With `modes`, a zip's
    programs made on Unix stay runnable, as a tar's do (a program JIG installs). A ValueError
    says why it can't be; a damaged archive raises tarfile's, zipfile's or EOFError."""
    with _open(archive) as a:
        if isinstance(a, zipfile.ZipFile):
            _sized_zip(a)
            _extract_zip(a, into, links, modes)
            return
        _sized_tar(a, archive.stat().st_size)
        try:
            a.extractall(into, filter="data")
        except tarfile.FilterError as e:
            raise ValueError(f"The archive can't be extracted safely: {e}") from None


def _too_big(total: int) -> ValueError:
    return ValueError(
        f"The archive would unpack to more than {MAX_SIZE // 2**30} GB, more than JIG extracts"
    )


def _sized_zip(z: zipfile.ZipFile) -> None:
    """Refuse a zip that says it unpacks to more than MAX_SIZE, or a member to far more than it
    takes in the zip (a zip bomb). Its sizes are what it says, and reading a member stops there."""
    total = 0
    for info in z.infolist():
        if info.file_size > max(CHUNK, MAX_RATIO * info.compress_size):
            raise ValueError(
                f"The archive has {info.filename!r}, which would unpack to far more than it "
                "takes in the archive"
            )
        total += info.file_size
        if total > MAX_SIZE:
            raise _too_big(total)


def _sized_tar(t: tarfile.TarFile, size: int) -> None:
    """Refuse a tar whose members come to more than MAX_SIZE, or, compressed, to far more than
    the archive takes. Its headers are read in turn, stopping at the first past either; read to
    the end, tarfile keeps them for extracting."""
    most = min(MAX_SIZE, max(CHUNK, MAX_RATIO * size))
    total = 0
    for member in t:
        total += member.size
        if total > most:
            if most == MAX_SIZE:
                raise _too_big(total)
            raise ValueError(
                "The archive would unpack to far more than it takes, "
                f"{MAX_RATIO} times its size at most"
            )


def _extract_zip(z: zipfile.ZipFile, into: Path, links: bool, modes: bool = False) -> None:
    """A zip's members written into `into`, each where it lands once the links made so far are
    followed, which must be inside the folder: so a chain of links that each look inside (`d/l`
    to `..`, then `d/l/l2` to `..`) can't carry a write out. A link is made only where nothing
    is, and once all are made, each must still lead inside, as a later one can change where an
    earlier one goes."""
    into.mkdir(parents=True, exist_ok=True)
    root = os.path.realpath(into)
    made: list[str] = []

    def landing(path: str, name: str) -> str:
        real = os.path.realpath(path)
        if os.path.commonpath([root, real]) != root:
            raise ValueError(f"The archive has {name!r}, which would land outside the folder")
        return real

    for info in z.infolist():
        rel = inside(info.filename)
        if not rel.parts:
            continue
        dest = os.path.join(root, *rel.parts)
        parent = landing(os.path.dirname(dest), info.filename)
        if (info.external_attr >> 16) & 0o170000 == 0o120000:  # a link, stored as its target
            if not links:
                raise ValueError(f"{info.filename} is a link")
            link = z.read(info).decode()
            inside(posixpath.normpath(posixpath.join(*rel.parts[:-1], link)))
            landing(os.path.join(parent, link), info.filename)
            os.makedirs(parent, exist_ok=True)
            here = os.path.join(parent, rel.parts[-1])
            os.symlink(link, here)
            made.append(here)
        elif info.is_dir():
            os.makedirs(landing(dest, info.filename), exist_ok=True)
        else:
            os.makedirs(parent, exist_ok=True)
            with z.open(info) as src, open(landing(dest, info.filename), "wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)
            if modes and info.create_system == UNIX and (info.external_attr >> 16) & 0o111:
                os.chmod(dest, 0o777 & ~files.UMASK)
    for here in made:
        landing(here, os.path.relpath(here, root))


def _open(archive: Path) -> zipfile.ZipFile | tarfile.TarFile:
    if zipfile.is_zipfile(archive):
        return zipfile.ZipFile(archive)
    try:
        return tarfile.open(archive, "r:*")
    except tarfile.TarError:
        raise ValueError(
            f"{archive.name} isn't an archive JIG can extract: .zip, .tar, .tar.gz, .tar.xz "
            "or .tar.bz2"
        ) from None


def _existing(path: Path) -> Path:
    """The nearest folder that's there, from `path` up: where a temporary folder can go without
    making folders that a failure would leave behind."""
    while not path.is_dir() and path != path.parent:
        path = path.parent
    return path


def _conflicts(src: Path, dest: Path) -> Iterator[Path]:
    """What extracting `src`'s contents into `dest` would replace: files, and a file where a
    folder goes or the other way round. Folders are merged."""
    stack = [(src, dest)]
    while stack:
        a, b = stack.pop()
        with os.scandir(a) as it:
            for e in it:
                there = b / e.name
                if not there.exists() and not there.is_symlink():
                    continue
                if e.is_dir(follow_symlinks=False) and there.is_dir() and not there.is_symlink():
                    stack.append((Path(e.path), there))
                else:
                    yield there


def merge(src: Path, dest: Path) -> None:
    """`src`'s contents moved into `dest`, folders merged and anything else replaced."""
    stack = [(src, dest)]
    while stack:
        a, b = stack.pop()
        b.mkdir(parents=True, exist_ok=True)
        with os.scandir(a) as it:
            for e in it:
                there = b / e.name
                if e.is_dir(follow_symlinks=False) and there.is_dir() and not there.is_symlink():
                    stack.append((Path(e.path), there))
                    continue
                if there.exists() or there.is_symlink():
                    files.remove(there)
                os.replace(e.path, there)


def extract(
    archive: Path,
    folder: Path | None,
    overwrite: bool = False,
    check: Callable[[Path], None] | None = None,
) -> tuple[Path, list[Path]]:
    """An archive's contents extracted into `folder`, made if it isn't there. Without a folder,
    beside the archive: what's at its top as it is when that's one file or folder, otherwise in
    a folder named for the archive. Returns where they went (the folder, or beside the archive the
    one thing at its top) and what's at the top. Without
    `overwrite`, anything already there with a name the archive has is an error, before anything
    is written; with it, files are replaced and folders merged. `check` is given each path at
    the top before anything is written, to refuse it."""
    if archive.is_dir():
        raise IsADirectoryError(f"{archive} is a folder")
    if not archive.is_file():
        raise FileNotFoundError(f"No file at {archive}")
    parent = folder or archive.parent
    tmp = Path(
        tempfile.mkdtemp(prefix=f".{archive.name}.", suffix=".jig-tmp", dir=_existing(parent))
    )
    try:
        unpack(archive, tmp)
        top = sorted(os.listdir(tmp))
        into = parent
        if folder is None and len(top) != 1:
            into = parent / stem(archive.name)
            if into.exists() and not into.is_dir():
                raise FileExistsError(f"{into} is a file")
        if check:
            for name in top:
                check(into / name)
        if into.exists():
            clash = next(_conflicts(tmp, into), None)
            if clash and not overwrite:
                raise files.Taken(clash)
        merge(tmp, into)
        contents = [into / name for name in top]
        return (contents[0] if folder is None and len(top) == 1 else into), contents
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
