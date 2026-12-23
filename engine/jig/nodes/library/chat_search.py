"""Search Chat History, through the same operation as the Chats editor's search
(docs/ai/context.md#search-by-meaning)."""

from typing import Any

from ...node import Input, Node, Output, node
from ..common import AGENT
from .chats import CHAT, chat_for


@node("chats.search", label="Search Chat History", category="Chats", cache=False)
class SearchChatHistory(Node):
    """Find what was said in a chat, an agent's chats or every chat, by its words, its meaning,
    or both, with the messages around each one found, so a reply comes with what it answered.
    Found is the messages, each with its chat and, for one found by meaning, its distance (0 the
    same, 2 the opposite), and the summaries kept, as the chat shows them, each by itself; Chats
    is the chats they're in, best first. Tool traffic isn't searched, nor an earlier version of
    a message, nor temporary chats unless it's the chat searched, nor any chat for an empty
    Chat. Leave Out's messages and summaries aren't found or brought along, nor, in a chat's
    turn, the message it answers."""

    query = Input(str, multiline=True, description="What to look for")
    by = Input(
        "enum",
        options=[("words", "Words"), ("meaning", "Meaning"), ("both", "Both")],
        description="Words finds messages with every word in them; Meaning finds those about "
        "the same thing, in other words too; Both puts what both find first",
    )
    scope = Input(
        "enum",
        options=[("chat", "Chat"), ("agent", "An Agent's Chats"), ("all", "All Chats")],
        default="chat",
        description="Where to look: one chat, every chat with an agent, or every chat",
    )
    chat = Input(
        str, default="this", suggest="chats", description=CHAT, usage_by_menu=("scope", "chat")
    )
    agent = Input(
        str,
        default="this",
        suggest="agents",
        description=f"{AGENT}, or “this” for the agent of the chat this turn is in",
        usage_by_menu=("scope", "agent"),
    )
    limit = Input(int, default=5, min=1, max=100, description="The most messages to find")
    around = Input(
        int,
        default=1,
        min=0,
        max=10,
        description="Messages to bring along before and after each one found",
    )
    leave_out = Input(
        "json",
        default=[],
        hide_value=True,
        name="Leave Out",
        description="Messages not to find, or their ids, such as the history a model is "
        "already sent",
    )
    found = Output("messages")
    chats = Output("json")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # What each chat found read from outside comes with its messages (untrusted-content.md).
        listed = (outputs or {}).get("chats") or []
        return [{"check": "chat", "chat": str(c.get("id"))} for c in listed if isinstance(c, dict)]

    async def run(
        self,
        query: str,
        by: str,
        scope: str,
        chat: str,
        agent: str,
        limit: int,
        around: int,
        leave_out: list[Any],
    ) -> dict:
        ops = self.ctx.ops
        given = leave_out if isinstance(leave_out, list) else []
        out = [str(m["id"] if isinstance(m, dict) else m) for m in given if _names_message(m)]
        turn = ops.turns.get(self.ctx.chat) if self.ctx.chat is not None else None
        if turn and turn["message"]:  # None while the turn is starting
            out.append(turn["message"])
        if scope == "chat":
            chat, agent = chat_for(self.ctx, chat or ""), ""
            if not chat:
                return {"found": [], "chats": []}
        elif scope == "agent":
            chat, agent = "", agent.strip()
            if agent == "this":
                agent = (await ops.get_chat(chat_for(self.ctx, "this"), messages=False))["agent"]
        else:
            chat = agent = ""
        got = await ops.search_chat_history(query, by, chat, agent, limit, around, leave_out=out)
        return {"found": got["found"], "chats": got["chats"]}


def _names_message(m: Any) -> bool:
    """Whether Leave Out's entry names a message: one with an id, or an id."""
    return bool(m.get("id")) if isinstance(m, dict) else isinstance(m, str) and bool(m)
