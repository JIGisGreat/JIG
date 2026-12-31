"""What an exported workspace leaves out (docs/library/sharing/exporting.md#what-exports-leave-out):
each editor's content view state, where it is in its content rather than how it's presented.

An area keeps a state per editor type (`spaces`, the editor's own object, `space()` in
`src/lib/app/layout.svelte.ts`). `CONTENT` names, per editor type, the keys of it that point into
the user's content: selections, zoom and paths into groups, folders opened, what was typed in a
search or a draft, a file or chat shown. A workspace exported without them opens on the
importer's install with each editor at its start (an editor fills a missing key with its own
default). The rest (sidebars, tabs, filters and sorts, the workflow or dashboard shown) stays,
and so does Editor Settings. A backup keeps everything: it's the user's own window.

A new editor type, or a new key in one's state that points into content, is added here; the
engine's tests fail on an editor type missing from `CONTENT`."""

from __future__ import annotations

import json
from typing import Any

# Per editor type, the keys of its area state that are where it is in its content.
LIST = ("selected", "picked", "folder", "open", "query")
CONTENT: dict[str, tuple[str, ...]] = {
    # Zoom and where it's centred, and the paths into groups, by workflow.
    "node": ("views", "paths"),
    "assets": ("catalogue", "kind", "selected", "expanded", "query"),
    "agents": LIST,
    "skills": LIST,
    "prompts": LIST,
    "files": ("path", "back", "forward", "selected", "open", "query", "trash"),
    "text": ("text", "path", "pinned", "wired"),
    "spreadsheet": ("path", "sheet", "cell"),
    "document": ("path", "page", "at", "pdf"),
    # The image shown and where it's looked at; Display Channels and Follow stay.
    "image": ("path", "layer", "ref", "from", "zoom", "x", "y", "annotation"),
    # The media shown, where it's looked at and played to; Follow, the transform and sound stay.
    "video": ("path", "media", "from", "zoom", "x", "y", "time", "mark_in", "mark_out"),
    # The geometry shown, where it's looked at from and the parts selected; shading and
    # overlays stay.
    "view3d": ("path", "geometry", "from", "pose", "selected"),
    # The sequence shown, the strips selected, where it's looked at and played to, and where
    # each sequence was rendered to.
    "sequencer": ("path", "selected", "active", "transition", "frame", "scroll", "look", "renders"),
    "timeline": ("path", "pinned", "selected", "active", "frame", "scroll"),
    # JIG's own docs, the same on every install: the page and heading stay, the history and
    # the search go.
    "docs": ("back", "forward", "query"),
    "terminal": ("session",),
    # What's on the machine is the user's: the kind shown, searched and selected.
    "containers": ("kind", "query", "shows", "selected", "folded", "adding"),
    "automations": ("selected", "picked", "query", "page"),
    "tasks": ("list", "selected", "picked", "folded"),
    "task": ("task", "pinned"),
    "event": ("event", "pinned"),
    "contact": ("contact", "pinned"),
    # The day shown and the calendars hidden, which are the user's.
    "calendar": ("date", "selected", "picked", "hidden", "query"),
    # The address book and group shown, which are the user's.
    "contacts": ("book", "group", "selected", "picked", "query"),
    # The folder shown and the filter, which are the user's.
    "mail": (
        "folder",
        "selected",
        "picked",
        "query",
        "from",
        "to",
        "subject",
        "unread",
        "flagged",
        "attachments",
        "writing",
        "write_to",
        "open_message",
    ),
    # The table and what was looked up in it; column widths and hidden columns stay.
    "database": (
        "table",
        "selected",
        "picked",
        "page",
        "order",
        "desc",
        "search",
        "conditions",
        "query",
        "recent",
        "graph_from",
    ),
    "chats": ("selected", "picked", "search", "open"),
    "chat": ("chat", "pinned", "turn", "draft", "pictures", "files"),
    "dashboard": ("selected", "wiring", "params"),
    "layout": ("selected", "picked", "folded", "page", "zoom", "flow_zoom"),
    "widgetview": ("values",),
    # The theme shown, which is the user's.
    "theme": ("theme",),
    # The site shown, which is the user's, and the post being written.
    "sites": ("site", "selected", "picked", "query", "writing", "folded"),
    "info": ("query", "source", "source_name"),
    # The model whose details its sidebar shows.
    "preferences": ("model",),
    # A canvas's own area: its header and view options, nothing of the user's content.
    "canvas": (),
}
# An area's own, beside its editors' states: Back to Previous, where it has been.
AREA = ("back",)


def without_content(root: Any) -> Any:
    """A copy of a workspace's area tree without its editors' content view state. Walked with a
    stack, as area trees nest without limit."""
    root = json.loads(json.dumps(root))
    stack = [root]
    while stack:
        node = stack.pop()
        if not isinstance(node, dict):
            continue
        if node.get("kind") == "split":
            stack += [node.get("a"), node.get("b")]
            continue
        for key in AREA:
            node.pop(key, None)
        spaces = node.get("spaces")
        if isinstance(spaces, dict):
            for kind, space in spaces.items():
                if isinstance(space, dict):
                    for key in CONTENT.get(kind, ()):
                        space.pop(key, None)
    return root
