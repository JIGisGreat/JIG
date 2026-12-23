"""New places ask (docs/architecture/safeguards/untrusted-content.md#new-places-ask): an email
address or web host an agent hasn't sent to is asked about before a send, whatever the tool's
setting. Where a call sends is worked out before its own question when the node can say
(`Node.sends`: Send Mail's recipients, HTTP Request's host), so that question names them; what
only shows as it runs is asked about then (`ask_new_places`)."""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any

from .. import agents, web
from ..accounts import MailError
from ..context import CALLING, RUNNING
from ..mail import compose
from ..mail.compose import Draft
from .base import Failed, Invalid, NotFound, OperationsBase, Unavailable

if TYPE_CHECKING:
    from ..context import NodeContext
    from ..node import NodeSpec


# A node's `sends`.
Sends = Callable[..., Awaitable[Any]]


class PlaceRefused(Failed):
    """The user didn't allow a send to a new place, or nobody answered: nothing was sent, and
    nothing read (`UntrustedOps.run_noted` doesn't count it)."""


class UntrustedPlaceOps(OperationsBase):
    async def call_places(
        self, spec: NodeSpec | None, values: dict[str, Any], ctx: NodeContext
    ) -> list[dict[str, str]]:
        """Before a model's call of a node, for its question: the places it sends to that its
        agent hasn't, nor the user written in the chat (`Node.sends`). None worked out, none
        named; the node asks about them as it sends."""
        said: Sends | None = getattr(spec.cls, "sends", None) if spec is not None else None
        if said is None:
            return []
        try:
            places = await said(values, self)
        except (Invalid, NotFound, Unavailable, MailError, web.WebError, ValueError):
            return []  # the node says what's wrong as it runs
        if not places:
            return []
        chat, agent, root = self._turn_context(ctx.run.get("id"), ctx)
        return await self._unknown(self._sender(agent, root, ctx), chat, places)

    async def ask_new_places(
        self, places: list[dict[str, str]], ctx: NodeContext | None = None, many: bool = False
    ) -> None:
        """Before a send to email addresses or web hosts (`agents.address_place`, `host_place`):
        in a model's call, or a run of a widget an agent made, those the agent hasn't sent to,
        nor the user written in the chat, are asked about, whatever the tool's setting, and
        refused unless the user allows them (`PlaceRefused`). Those the call's own question
        named were used as it was answered. With `many`, a message to more recipients than the
        limit asks too, known or not (docs/architecture/safeguards/what-goes-out.md#mail).
        Nothing is asked in the user's own runs."""
        calling: agents.Calling | None = CALLING.get()
        ctx = ctx or (calling.ctx if calling else None) or RUNNING.get()
        if ctx is None or not places:
            return
        run_id = ctx.run.get("id")
        chat, agent, root = self._turn_context(run_id, ctx)
        if calling is not None:
            tool, args, who = calling.tool, calling.arguments, self._sender(agent, root, ctx)
        elif (ruled := self._ruled(run_id)) is not None:
            tool, args, who = ruled
        else:
            return
        new = await self._unknown(who, chat, places)
        count = len({agents.place_key(p) for p in places})
        limit = {"kind": "recipients", "count": str(count)}
        limit = limit if many and count > self.limits().recipients else None
        if not new and not limit:
            return
        named = ", ".join(p.get(p.get("kind", ""), "") for p in new)
        named = named or f"{count} recipients"
        if tool is None:
            raise PlaceRefused("the user didn't allow sending to {places}", places=named)
        allowed, how = await self.approve(
            tool, args, ctx, ctx.nested_id(), sends=new, places_only=True, sender=who, limit=limit
        )
        if how == "timeout":
            raise PlaceRefused(
                "nobody answered in time, so nothing was sent to {places}", places=named
            )
        if not allowed:
            raise PlaceRefused("the user didn't allow sending to {places}", places=named)

    async def ask_new_addresses(self, addresses: list[str]) -> None:
        """Before mail goes to these addresses (Send Mail's recipients): `ask_new_places`, many
        of them asked about too."""
        await self.ask_new_places([agents.address_place(a) for a in addresses], many=True)

    async def _unknown(
        self, who: str, chat: str | None, places: list[dict[str, str]]
    ) -> list[dict[str, str]]:
        """Those of `places` that `who` hasn't sent to; one the user wrote in the chat is used
        from now on."""
        new = self.untrusted.new_places(who, places)
        wrote = [p for p in new if await self._user_wrote(chat, p)]
        if wrote:
            self.untrusted.use(who, wrote)
        return [p for p in new if p not in wrote]

    def _ruled(self, run_id: str | None) -> tuple[agents.Tool | None, dict[str, Any], str] | None:
        """A run of a widget's data source that an agent made (`ruled` in its source,
        `run_chat_widget_source`): the tool its workflow or node is, the inputs, and the
        agent whose places they are. None for any other run."""
        for r in self.runs.ancestry(run_id) if self.runs else []:
            ruled = (r.source or {}).get("ruled")
            if isinstance(ruled, dict) and ruled.get("agent"):
                kind = "node" if ruled.get("node") else "workflow"
                entry = {"kind": kind, "ref": ruled.get(kind) or ""}
                found = self.resolve_tools(agents.entries([entry]))
                return (found[0] if found else None), dict(r.inputs or {}), str(ruled["agent"])
        return None

    def _sender(self, agent: dict[str, Any] | None, root: dict[str, Any], ctx: Any) -> str:
        """Whose places they are: the agent's, an MCP client's, or for an Agent node no agent
        runs, its workflow's."""
        if agent and agent.get("key"):
            return str(agent["key"])
        if root.get("kind") == "mcp":
            return f"mcp:{root.get('token') or root.get('client') or ''}"
        workflow = ctx.run.get("workflow") or {}
        return f"workflow:{workflow.get('id') or ''}"

    async def _user_wrote(self, chat: str | None, place: dict[str, str]) -> bool:
        """Whether the user typed an address or host in one of the chat's messages: only those
        sent from the composer (`typed`), never a summary, a message a run or an agent added,
        or a widget's answer."""
        value = place.get(place.get("kind", ""), "")
        if not chat or not value:
            return False
        try:
            with self._db():
                messages = await self.chats.messages(chat, 5000)
        except Exception:  # noqa: BLE001  (no database, no chat: nothing the user wrote)
            return False
        word = re.compile(rf"(?<![\w.@-]){re.escape(value)}(?![\w-])(?!\.\w)", re.IGNORECASE)
        for m in messages:
            text = m.get("content")
            if m.get("typed") and isinstance(text, str) and word.search(text):
                return True
        return False

    # ── Send Mail's recipients, before it's sent ─────────────────────────────

    async def mail_recipients(
        self,
        account: str = "",
        to: Any = None,
        cc: Any = None,
        bcc: Any = None,
        subject: str = "",
        text: str = "",
        html: str = "",
        attachments: Any = None,
        reply_to: str = "",
        reply_all: bool = False,
        forward: str = "",
        draft: str = "",
        drop_attachments: Any = None,
        **_: Any,
    ) -> list[str]:
        """Everyone Send Mail would send to, as `send_mail` works it out: To, Cc and Bcc with
        contacts' names resolved; a reply's sender (its Reply-To) when To is empty, and its other
        recipients with Reply All; a draft sent as it is, its own."""
        replied = await self._message_row(reply_to) if reply_to.strip() else None
        forwarded = await self._message_row(forward) if forward.strip() else None
        drafted = await self._message_row(draft) if draft.strip() else None
        a = self._sending_account(account, drafted or replied or forwarded)
        given = [await self._recipients(v) for v in (to, cc, bcc)]
        more = any(str(x or "").strip() for x in (subject, text, html))
        more = more or bool(attachments) or bool(drop_attachments)
        if drafted is not None and not (any(given) or more) and not (replied or forwarded):
            m = compose.resent(await self._raw_body(drafted))
            return [p["address"] for p in compose.recipients(m)]
        d = Draft(sender=compose.sender_of(a.email), to=given[0], cc=given[1], bcc=given[2])
        if replied is not None:
            self._reply_to(d, await self._original(replied), a.email, reply_all)
        return [p["address"] for p in [*d.to, *d.cc, *d.bcc] if p.get("address")]
