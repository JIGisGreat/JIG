"""Delete Everything (docs/library/sharing/defaults.md#delete-everything)."""

from __future__ import annotations

import asyncio
import contextlib
import shutil
from pathlib import Path
from typing import Any

from .. import (
    database,
    revisions,
)
from ..files import protected
from .base import Cause, Invalid, OperationsBase, describe, user


class ResetOps(OperationsBase):
    # ── Delete Everything (docs/library/sharing/defaults.md#delete-everything) ────────

    # What the user types to confirm it, so no stray request can do it.
    DELETE_EVERYTHING = "delete everything"

    async def delete_everything(
        self,
        confirm: str,
        variables: bool = False,
        files: bool = False,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Start over: every run stops and the queue forgets them, and everything JIG keeps goes:
        workflows, catalogues, agents, skills, prompts, dashboards, layouts, automations, tasks,
        calendars, address books, projects, chats and events and every table in the database, saved
        workspaces, the window's layout and the Preferences saved with it, the AI connections, the
        accounts, the SSH keys, known hosts and host nicknames, the MCP servers, the result cache
        and files dropped to import; JIG's runtime and its models stay.
        Then the defaults come back, as on a first start. With `variables`, the environment
        variables set in Preferences go back to the system's; with `files`, the files folder is
        emptied too. The log is kept, and says it happened. Only the user does this: it has no
        node."""
        if confirm.strip().lower() != self.DELETE_EVERYTHING:
            raise Invalid(
                "type “{delete_everything}” to confirm", delete_everything=self.DELETE_EVERYTHING
            )
        # A folder it would empty that holds the user's home (a files folder set to `~`) stops
        # it before anything goes.
        for folder in (self.paths.data, self.paths.backgrounds, *([self.paths.files] * files)):
            if protected(folder):
                raise Invalid(
                    "{folder} is your home folder or a folder it's in, so Delete Everything won't "
                    "empty it: choose another folder for it first",
                    folder=folder,
                )
        if self.runs is not None:
            for r in self.runs.summaries():
                if r["status"] in ("queued", "running"):
                    self.runs.cancel(r["id"])
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.runs.idle(), 10)
            # The queue's finished runs went with the workflows they ran.
            self.runs.clear_finished()
        await self.automations.stop()
        self.turns.clear()
        self.approvals.clear()
        self.allowed.clear()
        self.allowed_read.clear()
        self.likeness_given.clear()

        # The database: every table, the user's and JIG's own (chats).
        database_note = None
        try:
            for which, role in ((database.USER, "writer"), (database.SYSTEM, "root")):
                for t in await self.database.tables(which):
                    await self.database.one(role, f"REMOVE TABLE {database.quoted(t['name'])}")
            self.chats.forget_tables()
            self.events.forget_tables()
            self.contacts.forget_tables()
            self.mail.forget_tables()
            self.doc_chunks.forget_tables()
            self.zone_state.forget_tables()
            self.look_at_docs()
        except database.DatabaseError as e:
            database_note = str(e)

        def empty(folder: Path, keep: tuple[Path, ...] = ()) -> None:
            if not folder.is_dir():
                return
            for child in folder.iterdir():
                if child in keep:
                    continue
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink(missing_ok=True)

        # The database's folder stays: its server has it open, and it's now empty. So does its
        # root password, which the server's root user was made with. JIG's runtimes (SurrealDB
        # among them) and the models it runs stay too, programs and downloads rather than the
        # user's work; its workers stop.
        await self.runtime.workers.stop_all()
        kept = (
            self.paths.database,
            self.paths.database_lock,
            self.paths.database_password,
            self.paths.runtimes,
            self.paths.models,
            # The first-start notice was read by the person, as the account is theirs.
            self.paths.notice,
        )
        # What goes is JIG's own change, not news for the watcher.
        self.watching.made(self.paths.data)
        empty(self.paths.data, keep=kept)
        self.untrusted.clear()
        self.counts.clear()
        self.limit_store.reset()
        with revisions.held:  # not between a save's check and its write
            self.paths.layout.unlink(missing_ok=True)
        empty(self.paths.backgrounds)
        self.connections.reset()
        self.model_profiles.reset()
        self.accounts.reset()
        self.ssh_keys.reset()
        self._ssh_agent_due()
        self.known_hosts.reset()
        self.host_nicknames.reset()
        self.trusted_signers.reset()
        self._own_signers.reset()
        self._shelves.reset()  # the asset libraries the user added, and their cached copies
        await self.mcp_sessions.close_all()
        self.mcp_servers.reset()
        self.mcp_asking.clear()
        self.mcp_sign_ins.clear()
        self.mcp_offer.reset()
        self._access.clear()
        self.sign_ins.pending.clear()
        if variables:
            for name in list(self.environment.saved):
                self.environment.reset(name)
        if files:
            empty(self.paths.files)
        if self.cache is not None:
            self.cache.clear()
        self.mail_bodies.clear()
        self.sweep_uploads(0)  # files dropped to import
        self.paths.prepare()

        # What's kept in memory follows the files, then the defaults come back: an automation
        # still in memory would be taken for one there, and its default not brought back.
        self.library.forget()
        self.tasks.load()
        self.calendars.load()
        self.address_books.load()
        await self.sweep_deleted_kept(0)
        self.automations.load()
        self.seed_defaults(first_start=True)
        self.automations.start()

        self._done(
            "Deleted everything and brought back the defaults"
            + (", with the environment variables" if variables else "")
            + (", and emptied the files folder" if files else ""),
            cause,
        )
        self._changed("reset", by=describe(cause or user()))
        self._changed("*")
        return {"variables": variables, "files": files, "database": database_note}
