"""Chats and their messages, in the database's `system` tables (docs/ai/agents/chats.md).

A `chat` record holds a conversation's title, the agent it talks to (by asset key), when it was
made and last used, whether it's pinned or temporary, and its own background picture (a file
name in its folder, `data/chats/<id>/`, shown over its agent's) with its own dim and blur. Each
message is a `message` record of its own, linked to its chat and numbered in order (`seq`), so
long chats load in pages and can be searched, and kept as a graph with branches (`history.py`,
docs/ai/context.md#history-as-a-graph), with summaries standing for earlier messages
(`summaries.py`) and chunks embedded for search by meaning (`chunks.py`), which `search.py`
finds with the words said. Chats can be filed in folders the user makes (`chat_folder` records,
nested by their `parent`; a chat is in one folder at most), as in the Chats editor
(docs/editors/chat/chats-list.md).
Only JIG's own operations change these tables (the root role); the Database editor shows them
read-only (docs/architecture/database/records.md#two-databases).
"""

from ..database import SYSTEM, DatabaseError, NotFoundError
from .rows import (
    BLUR,
    DEFINE,
    DIM,
    MESSAGE_FIELDS,
    PAGE,
    PICTURES,
    branch_json,
    chat_json,
    folder_json,
    hours_ago,
    message_json,
    new_key,
    shown,
)
from .store import ChatStore
from .summaries import summary_json

__all__ = [
    "BLUR",
    "ChatStore",
    "DEFINE",
    "DIM",
    "DatabaseError",
    "MESSAGE_FIELDS",
    "NotFoundError",
    "PAGE",
    "PICTURES",
    "SYSTEM",
    "branch_json",
    "chat_json",
    "folder_json",
    "hours_ago",
    "message_json",
    "new_key",
    "shown",
    "summary_json",
]
