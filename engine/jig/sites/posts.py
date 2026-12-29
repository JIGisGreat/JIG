"""A site's posts (docs/library/sites/posts.md): records in the table the site names, each drawn
in a Web Template when it's published. What a post's record holds is read here: its status,
its date, the address it's given when it has none, and what it held when published."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import UTC, datetime
from typing import Any

from ..messages import Wrong
from .post_types import PostType, TagTemplate
from .store import POST_ADDRESS, Site, address_of

# A post's status: a draft isn't published, a scheduled one is at its date, and a published one
# is. A record with none is a draft.
DRAFT, SCHEDULED, PUBLISHED = "draft", "scheduled", "published"
STATUSES = (DRAFT, SCHEDULED, PUBLISHED)
# What a record holds that isn't what's drawn: changing them isn't a change to the post.
KEPT_APART = ("id", "status")
# The fields of a post's record that JIG reads and the writer and its sidebar edit: a template's
# parameter of one of these names has no field of its own beside them (`post_fields`).
EDITED = ("title", "body", "summary", "tags", "date", "address", "template", "unlisted")


def status(record: dict[str, Any]) -> str:
    got = str(record.get("status") or "").strip().lower()
    return got if got in STATUSES else DRAFT


def when(value: Any) -> datetime | None:
    """A date as a record holds it, a datetime's text or a date's, in UTC; None for none or
    one that can't be read."""
    text = str(value or "").strip()
    if not text:
        return None
    try:
        got = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return got.replace(tzinfo=UTC) if got.tzinfo is None else got.astimezone(UTC)


# Latin letters with no ASCII in them, written as English does.
LATIN = str.maketrans(
    {"ø": "o", "ł": "l", "æ": "ae", "œ": "oe", "đ": "d", "ð": "d", "þ": "th", "ħ": "h", "ı": "i"}
)


def slug(title: Any, empty: str = "post") -> str:
    """A title as a part of an address: `Hello, World!` is `hello-world`, `Café` `cafe`,
    `Straße` `strasse`, `Søren` `soren`; `empty` (`post`, a Page's `page`) for none or only
    punctuation, symbols and emoji.
    The letters and digits of another script that are left out (`日本`) are a short hash, the
    same for `Россия` and `россия`, alone or after what's left (`2026-…` for `日本 2026`), so
    tags and titles in it are still told apart (H88, H89)."""
    kept = unicodedata.normalize("NFKC", str(title or "")).casefold().translate(LATIN)
    text = unicodedata.normalize("NFKD", kept).encode("ascii", "ignore").decode()
    got = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    out = _left_out(kept)
    if not out:
        return got[:80].strip("-") or empty
    tail = hashlib.sha256(out.encode()).hexdigest()[:8]
    return f"{got[:71].strip('-')}-{tail}" if got else tail


def tag_key(tag: Any) -> str:
    """What makes two tags one (docs/library/sites/posts.md#tags): their addresses' part, so
    `Cats` and `cats` are, and when a tag has none (`🐱`, `!!!`: only symbols, emoji or
    punctuation) its whole name, spaces and case aside, so those aren't all `post`. The editor's
    `tagKey` is held to it by `tag-cases.json`."""
    got = slug(tag, empty="")
    if got:
        return got
    return " ".join(unicodedata.normalize("NFKC", str(tag or "")).casefold().split())


def _left_out(kept: str) -> str:
    """The letters and digits of `kept` that nothing of is left in ASCII, a space for the rest:
    `日本` of `日本 2026`, `日本 中国` of `日本, 中国`."""
    out = (
        c
        if unicodedata.category(c)[0] in "LN"
        and not unicodedata.normalize("NFKD", c).encode("ascii", "ignore")
        else " "
        for c in kept
    )
    return " ".join("".join(out).split())


# What a site's posts' address may fill in (docs/library/sites/posts.md).
FILLED = ("year", "month", "day", "slug")
PLACEHOLDER = re.compile(r"\{([^{}]*)\}")


def address_pattern(text: Any) -> str:
    """A site's posts' address as it's kept, a `/` at each end, `/{year}/{slug}/` for none;
    `Wrong`, saying what's wrong, for one without `{slug}`, with another placeholder, or that
    can't be an address once they're filled in."""
    raw = str(text or "").strip() or POST_ADDRESS
    names = PLACEHOLDER.findall(raw)
    rest = PLACEHOLDER.sub("", raw)
    wrong = next((n for n in names if n not in FILLED), None)
    if wrong is not None or "{" in rest or "}" in rest:
        raise Wrong(
            "A post's address fills in {list}, not {name}",
            list="{year}, {month}, {day} and {slug}",
            name="{" + (wrong or "") + "}" if wrong is not None else rest,
        )
    if "slug" not in names:
        raise Wrong("A post's address needs {slug}, its title's: /news/{slug}/", slug="{slug}")
    sample = {"year": "2026", "month": "01", "day": "01", "slug": "post"}
    address_of(PLACEHOLDER.sub(lambda m: sample[m.group(1)], raw))
    return "/" + "".join(f"{p}/" for p in raw.split("/") if p)


def made_address(
    record: dict[str, Any], now: datetime, taken: set[str], pattern: str = POST_ADDRESS
) -> str:
    """The address a post with none is given: the site's posts' address with its date and its
    title's slug filled in, `/2026/hello/`, with `-2` and on after the slug when another page has
    it."""
    day = when(record.get("date")) or now
    parts = {"year": f"{day.year}", "month": f"{day.month:02}", "day": f"{day.day:02}"}
    base = slug(record.get("title"))

    def filled(name: str) -> str:
        return PLACEHOLDER.sub(lambda m: {**parts, "slug": name}[m.group(1)], pattern)

    at, n = filled(base), 1
    while at in taken:
        n += 1
        at = filled(f"{base}-{n}")
    return at


def new_field(name: str, pid: str) -> str:
    """The record field a parameter is given when the post has none for it: its name as a field's
    is written, `Hero Image` as `hero_image` and `Price ($)` as `price`; its id, `pid`, when
    that leaves nothing or the name starts with `$`, as what JIG adds to a record does."""
    got = re.sub(r"[\W_]+", "_", name.strip().lower()).strip("_")
    return got if got and not name.strip().startswith("$") else pid


def post_hash(record: dict[str, Any]) -> str:
    """What a post holds that's drawn, as a hash: it differs once the post's changed."""
    content = {k: v for k, v in record.items() if k not in KEPT_APART and not k.startswith("$")}
    text = json.dumps(content, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def tag_own(s: Site, tag: str) -> TagTemplate | None:
    """A tag's own templates (docs/library/sites/posts.md#tag-templates), matched as tags are, by
    their addresses' part: `Cats` and `cats` are one."""
    mine = tag_key(tag)
    return next((t for t in s.tag_templates if tag_key(t.tag) == mine), None)


def tags_of(record: dict[str, Any]) -> list[str]:
    """A post's tags as its record holds them, a list or text separated by commas."""
    raw = record.get("tags")
    items = raw if isinstance(raw, list) else str(raw or "").split(",")
    out = []
    for t in items:
        text = str(t if not isinstance(t, dict) else t.get("text") or t.get("name") or "").strip()
        if text:
            out.append(text)
    return out


def post_template(s: Site, t: PostType, record: dict[str, Any]) -> str:
    """The key of the Web Template a post is drawn in, as its record names it: its own, else its
    first tag's with a Post Template of its own, else its post type's, else the site's Post
    Template (docs/library/sites/posts.md#post-types)."""
    own = str(record.get("template") or "").strip()
    if own:
        return own
    for tag in tags_of(record):
        mine = tag_own(s, tag)
        if mine is not None and mine.post_template:
            return mine.post_template
    return t.template or s.template or ""


def tag_page_template(s: Site, tag: str) -> str:
    """The key of the Web Template a tag's page is drawn in: its own, else the site's Tag
    Template; '' for none, and so no page."""
    mine = tag_own(s, tag)
    return (mine.template if mine is not None else None) or s.tag_template or ""
