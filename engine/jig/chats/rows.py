"""The tables' definitions, and chats, folders, messages and branches as JSON."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from ..database import NotFoundError, parse_id, plain

# A chat's pictures, files in its own folder.
PICTURES = ("background",)
# How its picture is shown, as an area's background is (docs/editors/window/backgrounds.md):
# each one's default and most.
DIM = (50, 100)
BLUR = (0, 40)

# Messages fetched when a chat is opened; earlier ones come in pages.
PAGE = 200
# Fields a message may have besides its chat, number and time.
MESSAGE_FIELDS = (
    "role",
    "content",
    "thinking",
    # What the turn's other nodes wrote, under their names
    # (docs/editors/chat/chat-editor.md#activity).
    "written",
    "tool_calls",
    "tool_name",
    # Its pictures, as image references
    # (docs/ai/models/replies-and-embeddings.md#images-in-messages).
    "images",
    # The files attached to it, as paths (docs/editors/chat/composer.md#files).
    "files",
    "run",
    "status",
    "error",
    # The error's message, translated where it's shown (docs/architecture/i18n/README.md).
    "error_said",
    "activity",
    # The behaviour's own outputs, on a reply (docs/ai/agents/behaviours.md).
    "outputs",
    # The widgets it shows, a saved one's key or a layout of its own
    # (docs/editors/chat/widgets.md), kept as JSON text: the database's client reads a
    # document's every value in Python, so 200 messages' widgets as values took 150 ms to read,
    # as text 44 (plain messages 20).
    "widgets",
    # On the user's answer to a widget: the message and widget it answers, the event that sent
    # it, and its controls' values as they were, by scope (docs/editors/chat/widgets.md#answering).
    "answer",
    # On a message the user sent from the composer, rather than one a run, an agent or a widget
    # added (docs/architecture/safeguards/untrusted-content.md#new-places-ask).
    "typed",
)
# Fields kept as JSON text.
AS_TEXT = ("widgets", "answer")

DEFINE = """
DEFINE TABLE IF NOT EXISTS chat SCHEMALESS;
DEFINE TABLE IF NOT EXISTS message SCHEMALESS;
DEFINE TABLE IF NOT EXISTS chat_folder SCHEMALESS;
DEFINE TABLE IF NOT EXISTS branch SCHEMALESS;
DEFINE TABLE IF NOT EXISTS follows TYPE RELATION SCHEMALESS;
DEFINE TABLE IF NOT EXISTS summary SCHEMALESS;
DEFINE TABLE IF NOT EXISTS summarizes TYPE RELATION SCHEMALESS;
DEFINE TABLE IF NOT EXISTS message_chunk SCHEMALESS;
DEFINE TABLE IF NOT EXISTS chunk_of TYPE RELATION SCHEMALESS;
DEFINE INDEX IF NOT EXISTS message_chat ON message FIELDS chat, seq;
DEFINE INDEX IF NOT EXISTS message_branch ON message FIELDS branch, seq;
DEFINE INDEX IF NOT EXISTS branch_chat ON branch FIELDS chat;
DEFINE INDEX IF NOT EXISTS summary_chat ON summary FIELDS chat, after;
DEFINE INDEX IF NOT EXISTS message_chunk_chat ON message_chunk FIELDS chat;
DEFINE INDEX IF NOT EXISTS message_chunk_message ON message_chunk FIELDS message;
DEFINE INDEX IF NOT EXISTS chat_updated ON chat FIELDS updated;
"""


def rid(table: str, key: str) -> Any:
    """The record id of `key` in `table`."""
    return parse_id(f"{table}:{key}")


def new_key() -> str:
    return uuid.uuid4().hex


def _key(chat_id: str, table: str = "chat") -> str:
    key = str(chat_id or "").strip().removeprefix(f"{table}:")
    if not key or not all(c.isalnum() or c in "-_" for c in key):
        if table == "chat_folder":
            raise NotFoundError("no folder {folder_id}", folder_id=repr(chat_id))
        raise NotFoundError("no chat {chat_id}", chat_id=repr(chat_id))
    return key


def shown(value: Any, limits: tuple[int, int]) -> int:
    """A picture's dim or blur as saved, or its default when it isn't."""
    default, most = limits
    return min(most, max(0, int(value))) if isinstance(value, int | float) else default


def chat_json(row: dict[str, Any], messages: int | None = None) -> dict[str, Any]:
    r = plain(row)
    out = {
        "id": str(r.get("id", "")).removeprefix("chat:"),
        "title": r.get("title") or "",
        "agent": r.get("agent") or "",
        "created": r.get("created"),
        "updated": r.get("updated"),
        "pinned": bool(r.get("pinned")),
        "temporary": bool(r.get("temporary")),
        "folder": r.get("folder") or None,
        # The project its turns run in (docs/library/projects.md#runs-carry-their-project).
        "project": r.get("project") or None,
        # The branch shown (docs/ai/context.md#branches).
        "branch": r.get("branch") or None,
        "background": r.get("background") or None,
        "background_dim": shown(r.get("background_dim"), DIM),
        "background_blur": shown(r.get("background_blur"), BLUR),
    }
    if messages is not None:
        out["messages"] = messages
    return out


def folder_json(row: dict[str, Any]) -> dict[str, Any]:
    r = plain(row)
    return {
        "id": str(r.get("id", "")).removeprefix("chat_folder:"),
        "name": r.get("name") or "Folder",
        "parent": r.get("parent") or None,
        "created": r.get("created"),
    }


def message_data(m: dict[str, Any]) -> dict[str, Any]:
    """A message's fields as its record keeps them: those it has, with the role and content
    always."""
    data = {k: m[k] for k in MESSAGE_FIELDS if m.get(k) not in (None, "", [], {})}
    for k in AS_TEXT:
        if k in data and not isinstance(data[k], str):
            data[k] = json.dumps(data[k], ensure_ascii=False, separators=(",", ":"))
    data.setdefault("role", "user")
    data.setdefault("content", "")
    return data


def message_json(row: dict[str, Any]) -> dict[str, Any]:
    r = plain(row)
    for k in AS_TEXT:
        if isinstance(r.get(k), str):
            try:
                r[k] = json.loads(r[k])
            except ValueError:
                r[k] = None
    out: dict[str, Any] = {
        "id": str(r.get("id", "")).removeprefix("message:"),
        "seq": r.get("seq", 0),
        "branch": r.get("branch") or None,
        "at": r.get("at"),
    }
    for f in MESSAGE_FIELDS:
        if r.get(f) not in (None, "", [], {}):
            out[f] = r[f]
    out.setdefault("role", "user")
    out.setdefault("content", "")
    return out


def branch_json(row: dict[str, Any]) -> dict[str, Any]:
    r = plain(row)
    return {
        "id": str(r.get("id", "")).removeprefix("branch:"),
        "parent": r.get("parent") or None,
        "at": r.get("at", 1),
        "left": r.get("left"),
        "created": r.get("created"),
    }


def hours_ago(hours: float) -> datetime:
    return datetime.now(UTC) - timedelta(hours=max(0.0, hours))
