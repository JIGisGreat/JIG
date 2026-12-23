"""An exclusive lock on a file, between processes: the database folder's, held while JIG's own
server has it open (`database/`), and the account's, held while `account.json` is read and
written (`account/`), so `jig reset-password` and a running engine never write over each other.
Released by the OS if the process dies, so a crash never leaves one held."""

from __future__ import annotations

import contextlib
import os
from collections.abc import Iterator
from pathlib import Path

# The byte Windows locks: past what's written, as a locked byte can't be read by another process,
# which then couldn't read the holder's process id.
LOCKED_BYTE = 1 << 30


class FileLock:
    def __init__(self, path: Path):
        self.path = path
        self.fd: int | None = None

    def acquire(self, wait: bool = False) -> bool:
        """Held, or False if another process holds it; `wait` waits for it instead. The holder's
        process id is written in it, for `holder`."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            if os.name == "nt":
                import msvcrt

                # Windows locks bytes from where the file is read. LK_LOCK tries again each
                # second for ten, then gives up.
                os.lseek(fd, LOCKED_BYTE, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_LOCK if wait else msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        os.ftruncate(fd, 0)
        os.lseek(fd, 0, os.SEEK_SET)
        os.write(fd, str(os.getpid()).encode())
        self.fd = fd
        return True

    def holder(self) -> str:
        try:
            return self.path.read_text().strip()
        except OSError:
            return ""

    def release(self) -> None:
        if self.fd is None:
            return
        with contextlib.suppress(OSError):
            if os.name == "nt":
                import msvcrt

                os.lseek(self.fd, LOCKED_BYTE, os.SEEK_SET)
                msvcrt.locking(self.fd, msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.fd, fcntl.LOCK_UN)
        os.close(self.fd)
        self.fd = None


@contextlib.contextmanager
def held(path: Path) -> Iterator[None]:
    """`path` locked for the block, waiting while another process holds it."""
    lock = FileLock(path)
    if not lock.acquire(wait=True):
        raise OSError(f"Couldn't lock {path}")
    try:
        yield
    finally:
        lock.release()
