"""JIG's `ssh-agent` and what uses it (docs/architecture/ssh-keys/agent.md#the-agent): the keys lent
once the secrets are unlocked, kept in step as keys are made, imported and deleted, and stopped
with the engine; `SSH_AUTH_SOCK` for the programs JIG starts (`_program_env`, the Terminal), and
Git's SSH options for a remote's host, its keys and JIG's known hosts."""

from __future__ import annotations

import asyncio
import functools
from collections.abc import Mapping
from typing import Any

from .. import git, ssh
from ..messages import Listed, Message, said_of
from ..ssh import lending
from ..ssh.agent import Agent, AgentFailed, sweep
from .base import Invalid, OperationsBase
from .errors import Unavailable
from .known_hosts import WHERE

# How long an unknown host is scanned for, to name its fingerprints in the error.
SCAN_WAIT = 5.0


class SshAgentOps(OperationsBase):
    @functools.cached_property
    def ssh_agent(self) -> Agent:
        return Agent()

    @functools.cached_property
    def _ssh_state(self) -> dict[str, Any]:
        """Whether the agent is due to be brought in step, the engine's loop once it runs, the
        lock per loop, the task bringing it in step, and the last failure said in the log."""
        return {"due": True, "loop": None, "lock": None, "task": None, "said": None}

    def _ssh_agent_due(self) -> None:
        """Keys made, imported, deleted or unlocked: the agent is brought in step now, on the
        engine's loop (from any thread), or before the next program that needs it."""
        state = self._ssh_state
        state["due"] = True
        loop = state["loop"]
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._ssh_agent_soon)

    def _ssh_agent_soon(self) -> None:
        task = self._ssh_state["task"]
        if task is None or task.done():
            self._ssh_state["task"] = asyncio.ensure_future(self.ssh_agent_settled())

    async def start_ssh_agent(self) -> None:
        """At start-up, after the key file may have unlocked the secrets: the keys lent, or
        with none, nothing started."""
        self._ssh_state["loop"] = asyncio.get_running_loop()
        for folder in await asyncio.to_thread(sweep):
            self.log.info(f"Removed {folder}, left by an engine stopped outright", source="jig")
        await self.ssh_agent_settled()

    async def stop_ssh_agent(self) -> None:
        self._ssh_state["loop"] = None
        await self.ssh_agent.stop()

    async def ssh_agent_settled(self) -> None:
        """The agent in step with the keys: what a program that may use it waits for first."""
        state, agent = self._ssh_state, self.ssh_agent
        if agent.lent and not agent.running():
            state["due"] = True  # stopped from outside: started again
        loop = asyncio.get_running_loop()
        if state["lock"] is None or state["lock"][0] is not loop:
            state["lock"] = (loop, asyncio.Lock())
        while state["due"]:
            async with state["lock"][1]:
                if not state["due"]:
                    break
                state["due"] = False
                if not await self._sync_ssh_agent():
                    # Failed: due again, so the next program that needs it tries once more, but
                    # not this caller, which would try for ever.
                    state["due"] = True
                    break

    async def _sync_ssh_agent(self) -> bool:
        """The agent given the keys that can be lent now; False when it failed, said in the
        log and its status, the agent stopped."""
        # A key Rotate replaced is lent too until it's removed, after the active ones, so the
        # old key keeps working while the new one is installed where it's trusted. The halves
        # are read under the store's lock, changing nothing.
        lendable = self.ssh_keys.lendable()
        wanted = {k.id: (ssh.line(k.public, k.comment), private) for k, private in lendable}
        with self.scoped(None):
            env = self.environ()
        failed: AgentFailed | None = None
        try:
            await self.ssh_agent.sync(wanted, env)
        except AgentFailed as e:
            failed = e
        except Exception as e:  # noqa: BLE001 — anything at all, or nothing tries again
            failed = AgentFailed.of(e)
        if failed is not None:
            self.ssh_agent.why = failed.message
            await self.ssh_agent.stop()
        why = self.ssh_agent.why if wanted else None
        if why is not None and str(why) != self._ssh_state["said"]:
            self.log.warning(str(why), source="jig")
        self._ssh_state["said"] = str(why) if why is not None else None
        return failed is None

    def ssh_agent_env(self) -> dict[str, str]:
        """`SSH_AUTH_SOCK` for the programs JIG starts while its agent lends keys, in place of the
        engine's own; nothing otherwise, so the engine's own is kept."""
        return self.ssh_agent.environ()

    def ssh_agent_status(self) -> dict[str, Any]:
        """Whether keys are lent, which, and why not when they can't be (Windows, OpenSSH
        missing), for Preferences › Connections › SSH Keys."""
        agent = self.ssh_agent
        return {
            "running": agent.running(),
            "lent": sorted(agent.lent),
            "why": str(agent.why) if agent.why else None,
            "why_said": said_of(agent.why),
        }

    # ── Git ──────────────────────────────────────────────────────────────────

    def _git_ssh_for(self, env: Mapping[str, str]) -> git.SshFor:
        async def options(url: str) -> Mapping[str, str]:
            return await self._git_ssh(url, env)

        return options

    async def _git_ssh(self, url: str, env: Mapping[str, str]) -> dict[str, str]:
        """`GIT_SSH_COMMAND` for `url`: JIG's known hosts with the user's own, checked strictly,
        never asking, with JIG's SSH config while there are host nicknames; for a remote over
        SSH, only the keys for its host. A user's own GIT_SSH_COMMAND or GIT_SSH (in Preferences
        or the project) is left as it is."""
        if env.get("GIT_SSH_COMMAND") or env.get("GIT_SSH"):
            await self.ssh_agent_settled()
            return self.ssh_agent_env()
        known = lending.known_files(self.paths.known_hosts, env)
        config = self.ssh_config_file()
        target = lending.remote(url)
        if target is None:
            return {"GIT_SSH_COMMAND": lending.command(known, None, config)}
        # A host nickname's keys are its host's.
        target = self.nicknamed(*target)
        await self.ssh_agent_settled()
        needed = lending.for_host(self.ssh_keys.items(), *target)
        locked_ids = self.ssh_keys.locked_ids()
        locked = [k for k in needed if k.id in locked_ids]
        if locked:
            raise Invalid(
                "The secrets are locked until someone signs in, so the SSH key {name} can't be "
                "used yet",
                name=Listed([f"“{k.name}”" for k in locked]),
            )
        agent = self.ssh_agent
        if needed and not agent.running():
            raise Unavailable(
                agent.why or Message("JIG's ssh-agent isn't running, so SSH keys can't be lent")
            )
        identities = None
        # Only those keys, in that order, when they aren't every key lent, or a replaced one is
        # among them: the active key is offered first.
        replaced = any(k.state != "active" for k in needed)
        if agent.running() and ({k.id for k in needed} != set(agent.lent) or replaced):
            identities = [f for k in needed if (f := agent.public_file(k.id)) is not None]
        # The socket again: `env` was built before the agent settled, which may have started it.
        return {
            "GIT_SSH_COMMAND": lending.command(known, identities, config),
            **agent.environ(),
        }

    async def _git_refused(self, e: git.SshRefused) -> Unavailable:
        """ssh's refusal in words; an unknown host's fingerprints named, scanned for a moment."""
        found = e.refusal
        if found.kind != "unknown":
            return Unavailable(Message.taken(str(e), e.said()))
        try:
            keys = await ssh.scan(found.host, found.port, self._program_env(), WHERE, SCAN_WAIT)
        except (ssh.ScanFailed, ssh.InvalidHost):
            return Unavailable(Message.taken(str(e), e.said()))
        return Unavailable(
            "JIG doesn't know the SSH host {host}, which offers {fingerprints}, so Git didn't "
            "connect to it: check them with whoever runs it, then add it to the known hosts in "
            "Preferences › Connections › SSH Keys, or with Add Known Host",
            host=ssh.named(found.host, found.port),
            fingerprints=Listed([f"{k.type} {k.fingerprint}" for k in keys]),
        )
