"""JIG's ssh-agent kept in step (docs/architecture/ssh-keys/agent.md#the-agent), with ssh-agent and
ssh-add stood in for, so it runs anywhere: keys added in order, all again after a rotate, taken out
by their public line; a failed sync said and tried again; and the start-up sweep's idea of a dead
socket."""

from __future__ import annotations

import asyncio
import errno
from pathlib import Path

from test_ssh_agent import make_ops

from jig.ssh import agent as agent_module


class Recorded:
    """An agent whose ssh-agent and ssh-add are stood in for: each ssh-add's arguments and
    standard input recorded, in order."""

    def __init__(self, tmp_path: Path, monkeypatch):
        bin = tmp_path / "fake-bin"
        bin.mkdir()
        for name in ("ssh-agent", "ssh-add"):
            (bin / name).write_text("#!/bin/sh\nexit 0\n")
            (bin / name).chmod(0o755)
        self.env = {"PATH": str(bin)}
        self.calls: list[tuple[list[str], str]] = []
        self.fail: BaseException | None = None
        agent = agent_module.Agent()
        folder = tmp_path / "agent"

        async def start(_agent, _env):
            folder.mkdir(exist_ok=True)
            agent.folder = folder

        async def ssh_add(_adder, args, _env, stdin=""):
            if self.fail is not None:
                raise self.fail
            self.calls.append((list(args), stdin))

        monkeypatch.setattr(agent, "_start", start)
        monkeypatch.setattr(agent, "_ssh_add", ssh_add)
        monkeypatch.setattr(agent, "running", lambda: agent.folder is not None)
        self.agent = agent

    def added(self) -> list[str]:
        return [stdin.split()[1] for args, stdin in self.calls if args == ["-"]]


def test_keys_lent_in_order_and_again_after_a_rotate(tmp_path, monkeypatch):
    rec = Recorded(tmp_path, monkeypatch)
    agent = rec.agent

    def wanted(*ids: str) -> dict[str, tuple[str, str]]:
        return {i: (f"ssh-ed25519 {i}-public", f"x {i}-private") for i in ids}

    async def go():
        await agent.sync(wanted("b", "a"), rec.env)
        assert rec.added() == ["b-private", "a-private"] and list(agent.lent) == ["b", "a"]
        # A new key after them is only added.
        rec.calls.clear()
        await agent.sync(wanted("b", "a", "c"), rec.env)
        assert rec.calls == [(["-"], "x c-private\n")]
        # Rotated: the replacement first now, so every key is taken out and added again.
        rec.calls.clear()
        await agent.sync(wanted("n", "b", "a", "c"), rec.env)
        assert rec.calls[0] == (["-D"], "")
        assert rec.added() == ["n-private", "b-private", "a-private", "c-private"]
        # A key going is taken out by its public line, even with its file gone.
        rec.calls.clear()
        file = agent.public_file("b")
        assert file is not None and file.exists()
        file.unlink()
        await agent.sync(wanted("n", "a", "c"), rec.env)
        assert rec.calls == [(["-d", "-"], "ssh-ed25519 b-public\n")]
        assert list(agent.lent) == ["n", "a", "c"]

    asyncio.run(go())


def test_a_failed_sync_is_said_and_tried_again(tmp_path, monkeypatch):
    rec = Recorded(tmp_path, monkeypatch)
    ops = make_ops(tmp_path / "engine", rec.env["PATH"])
    monkeypatch.setattr(ops, "ssh_agent", rec.agent)
    ops.create_ssh_key("One")

    async def go():
        rec.fail = TimeoutError("ssh-add took too long")
        await ops.ssh_agent_settled()
        status = ops.ssh_agent_status()
        assert not status["running"] and "ssh-add took too long" in status["why"]
        assert ops._ssh_state["due"] is True
        rec.fail = None
        await ops.ssh_agent_settled()
        status = ops.ssh_agent_status()
        assert status["running"] and status["why"] is None and len(status["lent"]) == 1
        assert ops._ssh_state["due"] is False

    asyncio.run(go())


def test_only_a_refused_or_missing_socket_counts_as_dead(tmp_path):
    sock = tmp_path / "agent.sock"
    sock.write_text("")

    def answers(error: OSError | None) -> bool:
        class Socket:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def settimeout(self, _):
                pass

            def connect(self, _):
                if error is not None:
                    raise error

        class Sockets:
            AF_UNIX = SOCK_STREAM = 0

            @staticmethod
            def socket(*_):
                return Socket()

        return agent_module._answers(sock, Sockets)

    assert answers(None)
    assert not answers(ConnectionRefusedError(errno.ECONNREFUSED, "refused"))
    assert not answers(FileNotFoundError(errno.ENOENT, "gone"))
    assert answers(PermissionError(errno.EACCES, "not yours"))
    assert answers(TimeoutError(errno.ETIMEDOUT, "busy"))
