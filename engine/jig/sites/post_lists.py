"""Posts lists (docs/library/sites/building-a-site.md#posts-lists): a List, Link List, Timeline or
Repeat whose Source is Posts, set where it's placed to a post type (or every type), a tag, how many
and in what order, filled when its page is drawn with the posts the other lists are made from, and
drawn again when what it lists changes, as a page whose parameters list posts is
(`operations/spans.py`). Each is named in what a page spans as `list/<layout id>/<path>`, the path
the components down to it (`c4`, or `c4/c9` inside a Widget component's widget), and what it lists
as `posts:` and its settings as JSON. Its Status is Published but where it's drawn inside JIG (a
dashboard, the Layout Editor), which may list drafts and scheduled posts too; a page that's
published is refused one, so a draft never reaches a site."""

from __future__ import annotations

import json
from typing import Any

# The components that take a Posts source: their Items are the posts.
LISTS = frozenset({"linklist", "list", "timeline", "repeat"})
# Their properties, by id (src/lib/editors/layout/post-list.ts).
SOURCE = "source"
POSTS = "posts"
FIELDS = {
    "type": "posts_type",
    "tag": "posts_tag",
    "count": "posts_count",
    "order": "posts_order",
    "exclude": "posts_exclude",
    "status": "posts_status",
}
ORDERS = ("newest", "oldest", "title")
# Which posts it lists: those published, a site's pages; or, drawn inside JIG only, the drafts,
# the scheduled ones, or all three, from their records.
PUBLISHED, DRAFTS, SCHEDULED, ALL = "published", "draft", "scheduled", "all"
STATUSES = (PUBLISHED, DRAFTS, SCHEDULED, ALL)
# How many a list shows at first, and at most.
COUNT = 5
MOST = 100
# A value's name, and what it's given, in what a page spans.
LIST = "list/"
POSTS_OF = "posts:"


def query(
    type: Any = "",
    tag: Any = "",
    count: Any = COUNT,
    order: Any = "newest",
    exclude: Any = True,
    status: Any = PUBLISHED,
) -> dict[str, Any]:
    """A list's settings made sound: a post type's id or name ('' for every type), a tag ('' for
    any), how many (1 to `MOST`), the order (`ORDERS`), whether the post it's on is left out, and
    which posts by their status (`STATUSES`)."""
    try:
        n = int(count)
    except (TypeError, ValueError):
        n = COUNT
    return {
        "type": " ".join(str(type or "").split()),
        "tag": " ".join(str(tag or "").split()),
        "count": max(1, min(MOST, n)),
        "order": order if order in ORDERS else "newest",
        "exclude": exclude is not False,
        "status": status if status in STATUSES else PUBLISHED,
    }


def what(q: dict[str, Any]) -> str:
    """A list's settings as what a page spans names it by: a published page's lists are only ever
    of published posts, so its Status isn't written, and what pages kept before reads the same."""
    sound = {k: v for k, v in query(**q).items() if k != "status"}
    return POSTS_OF + json.dumps(sound, sort_keys=True, ensure_ascii=False)


def read(text: str) -> dict[str, Any]:
    """What `what` wrote, made sound again."""
    try:
        got = json.loads(text.removeprefix(POSTS_OF))
    except ValueError:
        got = {}
    return query(**{k: got[k] for k in FIELDS if isinstance(got, dict) and k in got})


def unpublished(q: dict[str, Any]) -> bool:
    """Whether a list asks for more than published posts, which only JIG itself may show."""
    return q["status"] != PUBLISHED


def _setting(c: Any, parameters: list[Any], pid: str) -> Any:
    """A list's setting as it's set: its static value, or the default of the parameter it's bound
    to; None for one left as it starts."""
    b = c.props.get(pid)
    if b is None:
        return None
    if b.kind == "static":
        return b.value
    if b.kind == "param":
        return next((p.default for p in parameters if p.id == b.param), None)
    return None


def settings(c: Any, parameters: list[Any]) -> dict[str, Any] | None:
    """A component's Posts list settings, or None when it isn't one."""
    if c.type not in LISTS or _setting(c, parameters, SOURCE) != POSTS:
        return None
    got = {k: _setting(c, parameters, pid) for k, pid in FIELDS.items()}
    return query(**{k: v for k, v in got.items() if v is not None})


def named(lid: str, path: str) -> str:
    return f"{LIST}{lid}/{path}"


def split(values: Any) -> tuple[Any, dict[str, dict[str, Any]]]:
    """Values given a layout, less the lists', and those by the layout's id and each list's
    path."""
    if not isinstance(values, dict):
        return values, {}
    own = {k: v for k, v in values.items() if not str(k).startswith(LIST)}
    lists: dict[str, dict[str, Any]] = {}
    for k, v in values.items():
        if str(k).startswith(LIST):
            lid, _, path = str(k)[len(LIST) :].partition("/")
            lists.setdefault(lid, {})[path] = v
    return own, lists
