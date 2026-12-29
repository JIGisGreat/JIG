"""Scheduled posts (docs/library/sites/posts.md#a-post-is-a-record): published at their time by
`watch_posts`, those missed while JIG was stopped at its start."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import UTC, datetime

from .. import database
from ..sites import posts
from .base import Cause
from .posts import MAX_POSTS, PostOps

# How often scheduled posts are looked for, in seconds.
POST_TICK = 30.0
# Who publishes a scheduled post.
JIG: Cause = {"kind": "jig"}


class PostWatchOps(PostOps):
    async def publish_due_posts(self, now: datetime | None = None) -> list[str]:
        """Every site's scheduled posts whose time has come, published; the ids published.
        One that fails is logged and stays scheduled, tried again next time."""
        now = now or datetime.now(UTC)
        done: list[str] = []
        for s in self.sites.list():
            found = []
            for t in s.types():
                if t.table:
                    got, _ = await self.database.list(
                        t.table, where={"status": posts.SCHEDULED}, limit=MAX_POSTS
                    )
                    found += got
            for r in found:
                r = self._record(r)
                due = posts.when(r.get("date"))
                if due is None or due > now:
                    continue
                try:
                    await self.publish_post(s.key, r["id"], JIG)
                    done.append(r["id"])
                except Exception as e:
                    self.log.error(
                        f"Couldn't publish the scheduled post {r['id']} in “{s.name}”: {e}",
                        source="jig",
                    )
        return done

    async def watch_posts(self) -> None:
        """Publish scheduled posts as their time comes, those missed while JIG was stopped
        first, for as long as the engine runs."""
        self.__dict__["_spread_loop"] = asyncio.get_running_loop()
        while True:
            with contextlib.suppress(database.DatabaseError):  # gone a moment: next time
                await self.publish_due_posts()
            await asyncio.sleep(POST_TICK)
