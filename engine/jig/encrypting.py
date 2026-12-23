"""Encryption (docs/editors/file-browser/nodes.md#archives-and-encryption): a file or folder
encrypted with a passphrase in age's format (`age.py`) and decrypted, for Encrypt and Decrypt. A
folder goes as a tar of it, walked as Compress walks one (`archives.py`).

Writing goes to a temporary file renamed over the target, and decrypting to a temporary folder
beside where it lands, so a failure leaves nothing half written."""

import os
import shutil
import tarfile
import tempfile
from pathlib import Path

from . import age, files
from .archives import _existing, _walk


def encrypted_name(source: Path) -> str:
    """What Encrypt names a file by default: `notes.txt.age`, and a folder `photos.tar.age`."""
    return source.name + (".tar.age" if source.is_dir() and not source.is_symlink() else ".age")


def decrypted_name(source: Path) -> str:
    """What Decrypt names what it gives back: the name without `.age` (and a folder's `.tar`)."""
    name = source.name.removesuffix(".age") if source.name.lower().endswith(".age") else ""
    if not name:
        raise ValueError(f"{source.name} doesn't end in .age, so give what it decrypts to a Name")
    return name.removesuffix(".tar") if name.lower().endswith(".tar") else name


def encrypt(source: Path, target: Path, passphrase: str, overwrite: bool = False) -> Path:
    """A file encrypted with a passphrase in age's format at `target`; a folder as a tar of it,
    itself at the top, which Decrypt gives back as the folder."""
    if not passphrase:
        raise ValueError("Passphrase is empty")
    if not source.exists():
        raise FileNotFoundError(f"Nothing at {source}")
    if target == source:
        raise FileExistsError(f"{source.name} can't be encrypted over itself")
    files.check_target(target, overwrite)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".jig-tmp", dir=target.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as out:
            if source.is_dir():
                with tempfile.TemporaryFile(dir=target.parent) as packed:
                    with tarfile.open(fileobj=packed, mode="w") as t:
                        for path, arcname in _walk(source, {tmp, target}):
                            t.add(path, arcname, recursive=False)
                    packed.seek(0)
                    age.encrypt(packed, out, passphrase)
            else:
                with open(source, "rb") as src:
                    age.encrypt(src, out, passphrase)
        files.publish(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def decrypt(source: Path, target: Path, passphrase: str, overwrite: bool = False) -> Path:
    """A file encrypted with a passphrase decrypted to `target`. One named `.tar.age` is a
    folder, as Encrypt makes one, given back as the folder at `target`. Nothing is written when
    the passphrase is wrong or the file was changed."""
    if not passphrase:
        raise ValueError("Passphrase is empty")
    if source.is_dir():
        raise IsADirectoryError(f"{source} is a folder")
    if not source.is_file():
        raise FileNotFoundError(f"No file at {source}")
    if target == source:
        raise FileExistsError(f"{source.name} can't be decrypted over itself")
    folder = source.name.lower().endswith(".tar.age")
    if target.exists() or target.is_symlink():
        if not overwrite:
            raise files.Taken(target)
        if target.is_dir() != folder:
            raise FileExistsError(
                f"{target} is a {'folder' if target.is_dir() else 'file'}, so it can't be "
                f"replaced by a {'folder' if folder else 'file'}"
            )
    tmp = Path(
        tempfile.mkdtemp(prefix=f".{target.name}.", suffix=".jig-tmp", dir=_existing(target.parent))
    )
    try:
        plain = tmp / "decrypted"
        with open(source, "rb") as src, open(plain, "wb") as out:
            age.decrypt(src, out, passphrase)
        made = plain
        if folder:
            unpacked = tmp / "unpacked"
            with tarfile.open(plain) as t:
                try:
                    t.extractall(unpacked, filter="data")
                except tarfile.FilterError as e:
                    raise ValueError(f"The folder can't be extracted safely: {e}") from None
            top = list(unpacked.iterdir()) if unpacked.exists() else []
            # Encrypt puts the folder at the top; a tar made otherwise is the folder itself.
            made = top[0] if len(top) == 1 and top[0].is_dir() else unpacked
            made.mkdir(exist_ok=True)
        else:
            made.chmod(0o666 & ~files.UMASK)
        if target.exists() or target.is_symlink():
            files.remove(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(made, target)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return target
