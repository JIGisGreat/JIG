"""The stand-in Docker's exec API (`docker_api.py`): `POST /containers/{id}/exec`, then
`POST /exec/{id}/start` answered 101 with the stream as httpcore gives a hijacked connection
(`Wire`: `read`, `write`, `aclose`), `POST /exec/{id}/resize` and `GET /exec/{id}/json`. With a
TTY the process is a small shell (it echoes what's typed, runs `echo`, `stty size` and `exit N`,
and `tail -f`, which runs on when its input closes); without one, `run_exec` says what a
command writes and how it exits, multiplexed as Docker sends it. A container stopping ends what
runs in it, as 137. `ending.SCRIPT` signals the execs marked with its token (`stubborn` ignores
TERM, `unkillable` KILL too) that the user it runs as can see: its own processes, and root every
one unless `root_blind` (no CAP_SYS_PTRACE); each script's user is kept in `scripts`, and a user
in `no_user` can't start. And `HEAD …/archive?path=/bin/sh` answers 404 for a container in
`no_shell`, whose `/bin/sh` fails to start as runc says it."""

from __future__ import annotations

import asyncio
import re
from collections.abc import Callable
from typing import Any

import httpx2

from jig.containers import ending, execs

# What a command run without a TTY writes, as (stream, bytes) pieces, and its exit code; None
# for one that never ends (`sleep`).
Ran = tuple[list[tuple[str, bytes]], int] | None

# What runc writes when the program isn't in the image, as Docker passes it on.
NO_SH = (
    b'OCI runtime exec failed: exec failed: unable to start container process: exec: "/bin/sh": '
    b"stat /bin/sh: no such file or directory: unknown\r\n"
)
# Commands that never end and what they ignore: `sleep` nothing, `stubborn` TERM, `unkillable`
# KILL too (as a process stuck in the kernel).
IGNORES = {"sleep": (), "tail": (), "stubborn": ("TERM",), "unkillable": ("TERM", "KILL")}


def frame(stream: str, data: bytes) -> bytes:
    kind = 2 if stream == "stderr" else 1
    return bytes([kind, 0, 0, 0]) + len(data).to_bytes(4, "big") + data


def ran(argv: list[str]) -> Ran:
    """The commands the stand-in knows: echo, a shell line (`sh -c`), fail, sleep and flood."""
    if argv[:2] == ["/bin/sh", "-c"]:
        return [("stdout", f"sh ran: {argv[2]} with {argv[4:]}\n".encode())], 0
    name, rest = argv[0], argv[1:]
    if name == "echo":
        return [("stdout", (" ".join(rest) + "\n").encode())], 0
    if name == "fail":
        return [("stdout", b"partly\n"), ("stderr", b"it broke\n")], 3
    if name == "flood":  # more than Run in Container keeps of each
        return [("stdout", b"x" * (6 * 1024 * 1024)), ("stdout", b"y" * (6 * 1024 * 1024))], 0
    if name in IGNORES:
        return None
    return [("stderr", f"exec: {name}: not found\n".encode())], 127


class Wire:
    """The connection after the 101, from the client's side: what the process writes is read,
    what's written goes to its input. Closing it closes the input."""

    def __init__(self, on_input: Callable[[bytes], None], on_close: Callable[[], None]):
        self.out: asyncio.Queue[bytes | None] = asyncio.Queue()
        self.on_input = on_input
        self.on_close = on_close
        self.closed = False

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        chunk = await self.out.get()
        return b"" if chunk is None else chunk

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:
        if self.closed:
            raise OSError("closed")
        self.on_input(buffer)

    async def aclose(self) -> None:
        if not self.closed:
            self.closed = True
            self.on_close()

    def get_extra_info(self, info: str) -> Any:
        return None


class Exec:
    """One exec: what was asked for, its stream once started, and how it ended."""

    def __init__(self, id: str, container: str, body: dict[str, Any]):
        self.id = id
        self.container = container
        self.body = body
        self.tty = bool(body.get("Tty"))
        self.running = False
        self.exit_code: int | None = None
        self.sizes: list[tuple[int, int]] = []
        self.start_body: dict[str, Any] = {}
        self.wire: Wire | None = None
        self.line = b""
        self.pid = int(id, 16)
        env = body.get("Env") or []
        self.mark = next((v for v in env if v.startswith(f"{execs.MARK}=")), "")
        # The user its process runs as, which a test may change, as `su` would.
        self.runs_as = str(body.get("User") or "")
        # Running something that doesn't read its input, and the signals it ignores.
        self.busy = False
        self.ignores: tuple[str, ...] = ()
        if not self.tty and (cmd := body.get("Cmd") or []):
            self.ignores = IGNORES.get(cmd[0], ())

    def signal(self, sig: str) -> None:
        if self.running and sig in ("TERM", "KILL") and sig not in self.ignores:
            self.end(143 if sig == "TERM" else 137)

    def closed(self) -> None:
        """Its input closed: a shell at its prompt ends, what's busy runs on."""
        if not self.busy:
            self.end(0)

    def send(self, data: bytes) -> None:
        assert self.wire is not None
        self.wire.out.put_nowait(data)

    def end(self, code: int) -> None:
        if self.running:
            self.running = False
            self.exit_code = code
        if self.wire is not None:
            self.wire.out.put_nowait(None)

    def typed(self, data: bytes) -> None:
        """A TTY's shell: what's typed echoed, each line run when it ends."""
        self.send(data.replace(b"\r", b"\r\n"))
        self.line += data
        while b"\r" in self.line:
            line, _, self.line = self.line.partition(b"\r")
            self.run_line(line.decode().strip())

    def run_line(self, line: str) -> None:
        if m := re.fullmatch(r"exit(?: (\d+))?", line):
            self.end(int(m[1] or 0))
            return
        if (word := line.split(" ")[0]) in IGNORES:
            self.busy, self.ignores = True, IGNORES[word]
            return
        if line.startswith("echo "):
            self.send(line[5:].encode() + b"\r\n")
        elif line == "stty size":
            rows, cols = self.sizes[-1] if self.sizes else (24, 80)
            self.send(f"{rows} {cols}\r\n".encode())
        elif line:
            self.send(f"sh: {line.split()[0]}: not found\r\n".encode())
        self.send(b"$ ")


class Execs:
    containers: dict[str, dict[str, Any]]

    def __init__(self) -> None:
        self.execs: dict[str, Exec] = {}
        self.run_exec: Callable[[list[str]], Ran] = ran
        # Containers whose image has no /bin/sh, and each signal the script sent, as (pid, sig).
        self.no_shell: set[str] = set()
        self.signals: list[tuple[int, str]] = []
        # The user each `ending.SCRIPT` ran as, whether root can't read other users' processes,
        # and users whose execs fail to start (not in the image).
        self.scripts: list[str] = []
        self.root_blind = False
        self.no_user: set[str] = set()

    def find(self, name: str) -> dict[str, Any] | None:
        raise NotImplementedError

    def end_execs(self, cid: str) -> None:
        """What runs in a container ends as it stops."""
        for e in self.execs.values():
            if e.container == cid and e.running:
                e.end(137)

    def exec_request(self, method: str, path: str, query: dict, body: Any) -> Any:
        """The exec API's answer, or None for a path that isn't its."""
        if method == "HEAD" and (m := re.fullmatch(r"/containers/([^/]+)/archive", path)):
            c = self.find(m[1])
            if c is None or (c["Id"] in self.no_shell and query.get("path") == execs.SH):
                return httpx2.Response(404)
            return httpx2.Response(200)
        if m := re.fullmatch(r"/containers/([^/]+)/exec", path):
            c = self.find(m[1])
            if c is None:
                return httpx2.Response(404, json={"message": f"No such container: {m[1]}"})
            if c["State"] != "running":
                why = f"Container {c['Id']} is not running"
                return httpx2.Response(409, json={"message": why})
            eid = f"{len(self.execs) + 1:064x}"
            self.execs[eid] = Exec(eid, c["Id"], body)
            return httpx2.Response(201, json={"Id": eid})
        m = re.fullmatch(r"/exec/([^/]+)/(start|resize|json)", path)
        if m is None:
            return None
        e = self.execs.get(m[1])
        if e is None:
            return httpx2.Response(404, json={"message": f"No such exec instance: {m[1]}"})
        if m[2] == "json":
            return httpx2.Response(
                200, json={"ID": e.id, "Running": e.running, "ExitCode": e.exit_code}
            )
        if m[2] == "resize":
            if not e.running:
                return httpx2.Response(409, json={"message": "exec is not running"})
            e.sizes.append((int(query["h"]), int(query["w"])))
            return httpx2.Response(200)
        return self._start(e, body or {})

    def ending(self, argv: list[str], user: str) -> Ran:
        """`ending.SCRIPT` run as `user`: the execs marked with its token that it can see
        signalled, `found` said if there were any, and those left listed."""
        self.scripts.append(user)
        sig, mark = argv[4], argv[5]
        sees_all = user == "0" and not self.root_blind
        found = [
            e
            for e in self.execs.values()
            if e.mark == mark and e.running and (sees_all or e.runs_as == user)
        ]
        for e in found:
            self.signals.append((e.pid, sig))
            e.signal(sig)
        left = ("found\n" if found else "") + "".join(f"{e.pid}\n" for e in found if e.running)
        return [("stdout", left.encode())], 0

    def _start(self, e: Exec, body: dict[str, Any]) -> httpx2.Response:
        e.start_body = body
        if e.runs_as in self.no_user:
            del self.execs[e.id]
            why = f"unable to find user {e.runs_as}: no matching entries in passwd file"
            return httpx2.Response(500, json={"message": why})
        e.running = True
        cmd = e.body.get("Cmd") or []
        if cmd[:1] == [execs.SH] and e.container in self.no_shell:
            # Docker upgrades, then its runtime fails: the error on the stream, the exec gone.
            e.wire = Wire(lambda data: None, lambda: None)
            e.send(NO_SH if e.tty else frame("stdout", NO_SH))
            e.running = False
            e.wire.out.put_nowait(None)
            del self.execs[e.id]
            return httpx2.Response(101, extensions={"network_stream": e.wire})
        if e.tty:
            if size := body.get("ConsoleSize"):
                e.sizes.append((size[0], size[1]))
            e.wire = Wire(e.typed, e.closed)
            e.send(b"$ ")
        else:
            e.wire = Wire(lambda data: None, lambda: None)
            script = cmd[2:3] == [ending.SCRIPT]
            got = self.ending(cmd, e.runs_as) if script else self.run_exec(cmd)
            if got is not None:
                pieces, code = got
                for stream, data in pieces:
                    whole = frame(stream, data)
                    # Split across chunks, as a socket splits them.
                    for at in range(0, len(whole), 1 << 20):
                        e.send(whole[at : at + (1 << 20)])
                e.end(code)
        return httpx2.Response(101, extensions={"network_stream": e.wire})
