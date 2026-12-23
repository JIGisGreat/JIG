"""A process run in a container through Docker's exec API
(docs/editors/containers/logs-and-console.md#the-console), never a local `docker exec`: made with
`POST /containers/{id}/exec`, started with `POST /exec/{id}/start` on a connection Docker takes over
(`Api.hijack`: 101, then the socket is the process's input and output), resized with `POST
/exec/{id}/resize`, and its exit code read with `GET /exec/{id}/json`. With a TTY the stream is raw,
both ways; without one its output is multiplexed as a container's logs are (`logs.Frames`). Each is
marked in its environment (`MARK`), so what's left of it can be found in the container and ended
(`ending.py`), Docker having no call that ends one. Whether a container has a shell is asked of its
files (`has_shell`), with no process run, and a start Docker's runtime refuses said plainly
(`not_started`)."""

from __future__ import annotations

import asyncio
import codecs
import contextlib
import re
import secrets
from collections.abc import AsyncIterator, Callable, Iterable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from ..messages import Message, msg
from .client import Api, checked
from .errors import Missing, Refused, Unreachable
from .logs import STDERR, STDOUT, Frames

# The variable each process is started with, its value a token of its own: what's left of it,
# its children too, is found by it (`ending.py`).
MARK = "JIG_EXEC"
# What runs a line, and what a console's shell starts from.
SH = "/bin/sh"
# The shell a console runs when it's given no command: bash where the image has it, else sh.
SHELL = ["/bin/sh", "-c", "command -v bash >/dev/null 2>&1 && exec bash || exec sh"]
# Each of standard output and standard error kept by Run in Container, as Run Command keeps.
MAX_OUTPUT = 10 * 1024 * 1024
# How long the exit code is waited for once the stream ends, Docker marking it a moment after.
EXIT_WAIT = 2.0

NOT_RUNNING = msg("Container {container} isn't running: start it first")
EXEC_FAILED = msg("{container} couldn't run it: {why}")
NOT_A_FOLDER = msg(
    "A working folder in a container is a path from its root, such as /app: “{folder}” isn't"
)
NOT_A_NAME = msg("“{name}” isn't an environment variable's name")
NO_SHELL = msg(
    "{container} has no shell ({sh} isn't in its image): use Run, which runs a program directly"
)
NO_SHELL_LINE = msg(
    "{container} has no shell ({sh} isn't in its image): turn Shell off to run the program "
    "directly, without pipes or wildcards"
)
NOT_THERE = msg("{container} has no {program}: it isn't in its image")
NOT_A_USER = msg("“{user}” isn't a user: give a name or an id, as user or user:group")

_VARIABLE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_USER = re.compile(r"^[A-Za-z0-9_.-]+(:[A-Za-z0-9_.-]+)?$")
# What Docker writes on the stream when its runtime can't start the program (runc's words), the
# program named.
_NOT_STARTED = re.compile(
    r'OCI runtime exec failed:[^\n]*?exec: "([^"]+)": '
    r"(?:stat [^:\n]+: no such file or directory|executable file not found in \$PATH)"
)


@dataclass(frozen=True)
class Made:
    """An exec made: its id, the container's id and name, the token in its `MARK`, and the user
    it runs as (empty for the image's own)."""

    id: str
    container: str
    name: str
    mark: str
    user: str = ""


def new_mark() -> str:
    return secrets.token_hex(12)


def folder_of(folder: str) -> str:
    """A working folder as Docker takes it: empty for the image's own, else absolute."""
    folder = folder.strip()
    if folder and (not folder.startswith("/") or "\0" in folder):
        raise Refused(Message(NOT_A_FOLDER, folder=folder))
    return folder


def user_of(user: str) -> str:
    user = user.strip()
    if user and not _USER.match(user):
        raise Refused(Message(NOT_A_USER, user=user))
    return user


def environment_of(variables: Mapping[str, Any] | None) -> list[str]:
    """Variables as Docker takes them, `NAME=value`, each name checked."""
    out = []
    for name, value in (variables or {}).items():
        if not _VARIABLE.match(name) or "\0" in str(value):
            raise Refused(Message(NOT_A_NAME, name=name))
        out.append(f"{name}={value}")
    return out


async def create(
    api: Api,
    found: Mapping[str, Any],
    argv: list[str],
    *,
    tty: bool,
    user: str = "",
    folder: str = "",
    env: list[str] | None = None,
    mark: str = "",
) -> Made:
    """An exec made in the container (`found` as `logs.about` gives it), not yet started. With
    `tty`, its input attached and `TERM` set for a terminal; with `mark`, `MARK` set to it."""
    name = found["name"]
    body: dict[str, Any] = {
        "AttachStdin": tty,
        "AttachStdout": True,
        "AttachStderr": True,
        "Tty": tty,
        "Cmd": argv,
        "Env": [
            *(["TERM=xterm-256color"] if tty else []),
            *([f"{MARK}={mark}"] if mark else []),
            *(env or []),
        ],
    }
    if user:
        body["User"] = user
    if folder:
        body["WorkingDir"] = folder
    _, doc = await api.send(
        "POST",
        f"/containers/{checked(found['id'], 'container')}/exec",
        body=body,
        what="container",
        name=name,
        conflict=Message(NOT_RUNNING, container=name),
    )
    if not isinstance(doc, dict) or not doc.get("Id"):
        raise Refused(Message(EXEC_FAILED, container=name, why="no exec id"))
    return Made(str(doc["Id"]), str(found["id"]), name, mark, user)


async def has_shell(api: Api, container_id: str) -> bool:
    """Whether the container has `/bin/sh`, asked of its files (`HEAD …/archive`, 200 or 404),
    so no shell is needed to find out. A link counts, as busybox's is: Docker doesn't follow
    the last part of the path. An answer that says neither is taken as a yes, and the exec
    says what's wrong."""
    url = f"/containers/{checked(container_id, 'container')}/archive"
    return await api.head(url, {"path": SH}) != 404


class Shells:
    """Which containers have a shell, asked once while each runs (`has_shell`): what's listed
    and inspected says so, and a console or a shell line is refused plainly without one."""

    def __init__(self) -> None:
        self.known: dict[str, bool] = {}

    async def of(self, api: Api, container_id: str) -> bool:
        if (got := self.known.get(container_id)) is None:
            got = self.known[container_id] = await has_shell(api, container_id)
        return got

    def keep(self, ids: Iterable[str]) -> None:
        """Forget every container but those `ids`, a whole listing's: one removed since it was
        asked is never asked of again."""
        listed = set(ids)
        for gone in [i for i in self.known if i not in listed]:
            del self.known[gone]

    async def fill(self, api: Api, items: list[dict[str, Any]]) -> None:
        """Each running container's `shell`, None for the rest, which are forgotten: a container
        started again may have been made from another image."""
        for item in items:
            if item.get("state") != "running":
                self.known.pop(str(item.get("id")), None)
        asked = asyncio.Semaphore(8)

        async def one(item: dict[str, Any]) -> None:
            item["shell"] = None
            if item.get("state") == "running":
                async with asked:
                    with contextlib.suppress(Missing, Unreachable):
                        item["shell"] = await self.of(api, str(item["id"]))

        await asyncio.gather(*(one(item) for item in items))


def not_started(text: str, container: str) -> Message | None:
    """What Docker wrote, when it's its runtime refusing to start the program, said plainly."""
    m = _NOT_STARTED.search(text[:4096])
    if m is None:
        return None
    if m[1] == SH:
        return Message(NO_SHELL, container=container, sh=SH)
    return Message(NOT_THERE, container=container, program=m[1])


@asynccontextmanager
async def attach(
    api: Api, exec_id: str, name: str, tty: bool, cols: int = 0, rows: int = 0
) -> AsyncIterator[Any]:
    """The exec started, and the stream to it for the block: closing it closes the process's
    input. A TTY starts at `cols` × `rows` where the API takes a size at start (1.42)."""
    body: dict[str, Any] = {"Detach": False, "Tty": tty}
    if tty and cols and api.version >= (1, 42):
        body["ConsoleSize"] = [rows, cols]
    failed = Message(EXEC_FAILED, container=name)
    async with api.hijack(f"/exec/{checked(exec_id, 'exec')}/start", body, failed) as stream:
        yield stream


async def read(stream: Any) -> bytes:
    """What the stream has next; empty once it has ended, however it ended."""
    try:
        return await stream.read(65536)
    except Exception:  # httpcore's ReadError, a reset: the stream is over either way
        return b""


async def resize(api: Api, exec_id: str, cols: int, rows: int) -> None:
    await api.send("POST", f"/exec/{checked(exec_id, 'exec')}/resize", {"h": rows, "w": cols})


async def running(api: Api, exec_id: str) -> bool:
    """Whether the exec's process still runs, as Docker says; not once it's gone."""
    try:
        doc = await api.get(f"/exec/{checked(exec_id, 'exec')}/json", what="exec", name=exec_id)
    except Missing:
        return False
    return isinstance(doc, dict) and bool(doc.get("Running"))


async def exit_code(api: Api, exec_id: str) -> int | None:
    """The exec's exit code once Docker marks it ended, waiting a moment for that; None when
    Docker can't say (the container was removed, or it still runs)."""
    url = f"/exec/{checked(exec_id, 'exec')}/json"
    loop = asyncio.get_running_loop()
    until = loop.time() + EXIT_WAIT
    while True:
        try:
            doc = await api.get(url, what="exec", name=exec_id)
        except Missing:
            return None
        if isinstance(doc, dict) and not doc.get("Running"):
            code = doc.get("ExitCode")
            return int(code) if isinstance(code, int) else None
        if loop.time() >= until:
            return None
        await asyncio.sleep(0.05)


class Output:
    """A process's standard output and standard error, each kept to `MAX_OUTPUT` (`cut` names
    those that were longer), and given to `heard` as text as it comes."""

    def __init__(self, heard: Callable[[str, str], None] | None = None) -> None:
        self.heard = heard
        self.kept = {STDOUT: bytearray(), STDERR: bytearray()}
        self.cut: list[str] = []
        self._decoders = {
            s: codecs.getincrementaldecoder("utf-8")(errors="replace") for s in self.kept
        }

    def add(self, stream: str, data: bytes) -> None:
        room = MAX_OUTPUT - len(self.kept[stream])
        if room < len(data) and stream not in self.cut:
            self.cut.append(stream)
        data = data[: max(0, room)]
        self.kept[stream] += data
        if data and self.heard and (text := self._decoders[stream].decode(data)):
            self.heard(text, stream)

    def text(self, stream: str) -> str:
        return self.kept[stream].decode("utf-8", errors="replace")


async def run(api: Api, made: Made, output: Output) -> int | None:
    """Run what's made to its end without a TTY, its output into `output`: its exit code, None
    when Docker can't say. Cancelled, the stream is closed; what still runs is `ending.py`'s."""
    frames = Frames(tty=False)
    async with attach(api, made.id, made.name, tty=False) as stream:
        while chunk := await read(stream):
            for name, data in frames.feed(chunk):
                output.add(name, data)
    return await exit_code(api, made.id)
