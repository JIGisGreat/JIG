"""What spans a site's pages (docs/library/sites/posts.md#what-spans-pages): its latest posts, a
post's related ones, its tags and a tag's posts, given to the parameters of a page or a template
that are named for them; the tag pages; the feed; and the search index. Worked out from what each
post page was published with, never its record as it is now, so what a list shows is what's
published."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from . import field_pictures, post_lists
from .files import up
from .links import menu_pages, with_own
from .post_types import POSTS, type_of
from .posts import EDITED, KEPT_APART, slug, tag_key, tags_of, when
from .store import Published, Site
from .tree import crumbs, parents_of

# How many posts Latest and Related list, and the feed holds.
LATEST = 10
RELATED = 5
FEED = 20
# Where tag pages are, and the site's own files beside its pages.
TAGS = "tags"
FEED_FILE = "feed.xml"
INDEX_FILE = "search.json"
# The parameters given what spans pages, by their plain names; a tag page's are given its tag
# and its posts too, and a post type's index page its posts and the type's name. Pages is the
# site's pages for a menu (`links.menu_pages`). Latest is the page's own post type's, and
# `Latest <Type>` (Latest Projects) a post type's by its name or id (`latest:<id>`).
# Breadcrumbs is a Page's way down from the site's home, through its parent Pages
# (docs/library/sites/a-site.md#subpages).
SPANS = {
    "latest": "latest",
    "related": "related",
    "alltags": "all_tags",
    "pages": "pages",
    "breadcrumbs": "breadcrumbs",
}
TAG_SPANS = {**SPANS, "tag": "tag", "posts": "posts"}
INDEX_SPANS = {**SPANS, "posts": "posts", "type": "type"}
LATEST_OF = "latest:"
# What a list's item gives by these names itself, over a post's record field of the same name.
ITEM = ("title", "link", "date", "summary", "tags", "address", "type")


def plain(text: str) -> str:
    """A name as parameters are matched by it: case, spaces, `_` and `-` aside."""
    return re.sub(r"[\s_-]+", "", text).lower()


def tag_list(value: Any) -> list[str]:
    """A post's tags as its record holds them, a list or text separated by commas, each once."""
    out: list[str] = []
    for text in tags_of({"tags": value}):
        if tag_key(text) not in {tag_key(o) for o in out}:
            out.append(text)
    return out


def own_fields(record: dict[str, Any], named: Mapping[str, str]) -> dict[str, Any]:
    """The fields of a post's record that a list's item gives beside its own
    (docs/library/sites/posts.md#what-spans-pages): `named`, the field that gives each of its
    template's parameters, by the name the item gives it under, and so on its own page already.
    Never one an item gives itself, one JIG reads (`EDITED`, the Body among them) or what isn't
    drawn (`KEPT_APART`). Its share picture is given when the template takes it, as it's on its
    page and in its head already."""
    mine = {plain(n) for n in (*ITEM, *KEPT_APART, *EDITED)}
    return {
        name: record[k]
        for name, k in named.items()
        if k in record and not k.startswith("$") and not {plain(k), plain(name)} & mine
    }


def tag_address(tag: str) -> str:
    """A tag's page's address: its name's address part, or for a tag with none (only emoji or
    symbols) a short hash of its name, so those tags have pages apart."""
    part = slug(tag, empty="")
    if not part:
        part = "tag-" + hashlib.sha256(tag_key(tag).encode()).hexdigest()[:8]
    return f"/{TAGS}/{part}/"


def link(at: str, to: str) -> str:
    """The way from the page at `at` to the address `to`, relative, so the site works wherever
    it's served: `../2026/hello/`, or `./2026/hello/` from the home page."""
    return (up(at) or "./") + to.lstrip("/")


@dataclass
class Entry:
    """A published post as the lists see it."""

    post: str
    title: str
    address: str
    date: datetime | None
    summary: str = ""
    tags: list[str] = field(default_factory=list)
    published: str = ""
    # Left out of every list, the feed and the index (docs/library/sites/publishing.md#visibility).
    unlisted: bool = False
    # Its post type, by id (docs/library/sites/posts.md#post-types).
    type: str = POSTS
    # Its record's fields that its template takes (`own_fields`), as published.
    fields: dict[str, Any] = field(default_factory=dict)

    @property
    def day(self) -> str:
        return self.date.date().isoformat() if self.date else ""


def entries(pages: list[Published], own: Entry | None = None) -> list[Entry]:
    """The site's published posts, the latest first; `own`, a post being published, in place of
    its page."""
    found = [
        Entry(
            p.post,
            p.title,
            p.address,
            when(p.date),
            p.description,
            p.tags,
            p.published,
            p.unlisted,
            type_of(p.post_type),
            p.fields,
        )
        for p in pages
        if p.post and not (own and p.post == own.post)
    ] + ([own] if own else [])
    return latest_first(found)


def latest_first(es: list[Entry]) -> list[Entry]:
    """Posts the latest first, those of a day by their addresses, those with no date last."""
    least = datetime.min.replace(tzinfo=UTC)
    es.sort(key=lambda e: e.address)
    es.sort(key=lambda e: e.date or least, reverse=True)
    return es


def listed(es: list[Entry]) -> list[Entry]:
    """The posts a list, a tag page, the feed and the index show: all but those unlisted."""
    return [e for e in es if not e.unlisted]


def of_type(es: list[Entry], tid: str) -> list[Entry]:
    """The posts of one post type."""
    return [e for e in es if e.type == tid]


def kind_of(p: Published) -> str:
    """The post type a page's lists are of: a post's own, an index page's, or Posts."""
    return p.index or type_of(p.post_type)


def item(e: Entry, at: str) -> dict[str, Any]:
    """A post as a list gives it: what a Link List, a Table or a Repeat reads by name."""
    return {
        "title": e.title,
        "link": link(at, e.address),
        "date": e.day,
        "summary": e.summary,
        "tags": e.tags,
        "address": e.address,
        "type": e.type,
        **field_pictures.linked(e.fields, up(at) or "./"),
    }


class Lists:
    """What the lists are made from, worked out once for every page they're given to: the
    posts, the latest first, each one's tags by their address's part, and each tag's posts; and
    `pages`, what the site's Pages list holds."""

    def __init__(
        self,
        es: list[Entry],
        pages: list[Published] | None = None,
        names: dict[str, str] | None = None,
        every: list[Published] | None = None,
        parents: dict[str, str] | None = None,
        home: str = "/",
    ):
        self.pages = pages or []
        # Every page of the site (of its language), its Pages' parents and its home: breadcrumbs.
        self.every = every or []
        self.parents = parents or {}
        self.home = home
        # Each post type's name, by id; and its posts, the latest first.
        self.names = names or {}
        # An unlisted post is given lists, its own Related too, but is in none of them.
        self.entries = listed(es)
        self.slugs = {e.post: {tag_key(t) for t in e.tags} for e in es}
        self.by_tag: dict[str, tuple[str, list[Entry]]] = {}
        for e in self.entries:
            for t in e.tags:
                self.by_tag.setdefault(tag_key(t), (t, []))[1].append(e)
        self.by_tag = dict(sorted(self.by_tag.items(), key=lambda kv: kv[1][0].lower()))
        self.by_post = {e.post: e for e in es}
        self.by_type: dict[str, list[Entry]] = {}
        for e in self.entries:
            self.by_type.setdefault(e.type, []).append(e)

    def related(self, own: Entry) -> list[Entry]:
        """The posts sharing the most tags with `own`, the nearest in date first among those
        sharing as many, so a new post changes only its neighbours' lists, not every one that
        shares a tag."""
        mine = self.slugs.get(own.post) or {tag_key(t) for t in own.tags}
        at = own.date.timestamp() if own.date else 0.0
        shared: dict[str, int] = {}
        for t in mine:
            for e in self.by_tag.get(t, ("", []))[1]:
                if e.post != own.post and e.type == own.type:
                    shared[e.post] = shared.get(e.post, 0) + 1

        def nearness(post: str) -> tuple[int, float]:
            e = self.by_post[post]
            return (-shared[post], abs((e.date.timestamp() if e.date else 0.0) - at))

        return [self.by_post[p] for p in sorted(shared, key=nearness)[:RELATED]]

    def query(self, q: dict[str, Any], own: str = "") -> list[Entry]:
        """The posts a Posts list shows (docs/library/sites/building-a-site.md#posts-lists): of a
        post type, by its id or name (every type's for none, nothing for one the site hasn't), with
        a tag, `own` (the post it's on) left out unless it asks to keep it, newest first, oldest
        first or by title, as many as it asks."""
        es = self.entries
        if q["type"]:
            want = plain(q["type"])
            kind = next((i for i, n in self.names.items() if want in (plain(i), plain(n))), "")
            es = self.by_type.get(kind, []) if kind else []
        if q["tag"]:
            mine = tag_key(q["tag"])
            es = [e for e in es if mine in self.slugs.get(e.post, set())]
        if q["exclude"] and own:
            es = [e for e in es if e.post != own]
        if q["order"] == "oldest":
            es = es[::-1]
        elif q["order"] == "title":
            es = sorted(es, key=lambda e: (e.title.casefold(), e.address))
        return es[: q["count"]]

    def values(
        self, spans: dict[str, str], at: str, own: str = "", tag: str = "", kind: str = ""
    ) -> dict[str, Any]:
        """What the parameters `spans` names are given on the page at `at`: `own` the post it
        is, `tag` the tag a tag page is for, `kind` the post type an index page lists (a post's
        is its own; any other page's, Posts)."""
        me = self.by_post.get(own) if own else None
        kind = kind or (me.type if me else POSTS)
        out: dict[str, Any] = {}
        for pid, what in spans.items():
            if what == "latest" or what.startswith(LATEST_OF):
                of = what.removeprefix(LATEST_OF) if what != "latest" else kind
                out[pid] = [item(e, at) for e in self.by_type.get(of, [])[:LATEST]]
            elif what == "related":
                out[pid] = [item(e, at) for e in self.related(me)] if me else []
            elif what == "all_tags":
                out[pid] = [
                    {"label": name, "link": link(at, tag_address(name)), "badge": len(posts)}
                    for name, posts in self.by_tag.values()
                ]
            elif what == "tag":
                out[pid] = self.by_tag.get(tag_key(tag), (tag, []))[0]
            elif what == "posts" and tag:
                out[pid] = [item(e, at) for e in self.by_tag.get(tag_key(tag), ("", []))[1]]
            elif what == "posts":
                out[pid] = [item(e, at) for e in self.by_type.get(kind, [])]
            elif what == "type":
                out[pid] = self.names.get(kind, kind)
            elif what == "pages":
                out[pid] = [
                    {
                        "title": p.title,
                        "link": link(at, p.address),
                        "address": p.address,
                        "current": p.address == at,
                    }
                    for p in self.pages
                ]
            elif what.startswith(post_lists.POSTS_OF):
                q = post_lists.read(what)
                # A published page lists published posts only, whatever it was given.
                shown = [] if post_lists.unpublished(q) else self.query(q, own)
                out[pid] = [item(e, at) for e in shown]
            elif what == "breadcrumbs":
                out[pid] = [
                    {"label": title, "link": link(at, address)}
                    for title, address in crumbs(at, self.every, self.parents, self.home)
                ]
        return out


def site_lists(s: Site, own: Entry | None = None, page: Published | None = None) -> Lists:
    """The lists for a site's pages: `own` a post being published, `page` a page, each in place
    of what's at its address."""
    pages = with_own(s.pages, page)
    names = {t.id: t.name for t in s.types()}
    parents = parents_of(s)
    listed = menu_pages(pages, s.menu, parents, s.order)
    return Lists(entries(pages, own), listed, names, pages, parents)


def wanted(
    parameters: list[Any], tag_page: bool = False, s: Site | None = None, index_page: bool = False
) -> dict[str, str]:
    """A layout's parameters named for what spans pages, by id: what each is given; with the
    site `s`, `Latest <Type>` for each of its post types too."""
    names = dict(TAG_SPANS if tag_page else INDEX_SPANS if index_page else SPANS)
    for t in s.types() if s is not None else []:
        for n in (t.id, t.name):
            names.setdefault(f"latest{plain(n)}", f"{LATEST_OF}{t.id}")
    out: dict[str, str] = {}
    for p in parameters:
        got = names.get(plain(p.id)) or names.get(plain(p.name))
        if got:
            out[p.id] = got
    return out


def given_hash(given: dict[str, Any]) -> str:
    """What spanning parameters were given, as a hash: a page is drawn again when it differs."""
    text = json.dumps(given, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _stamp(text: str) -> str:
    got = when(text)
    return (got or datetime.now(UTC)).isoformat().replace("+00:00", "Z")


def feed(
    name: str,
    base: str,
    es: list[Entry],
    file: str = FEED_FILE,
    home: str = "/",
    lang: str = "",
) -> str:
    """An Atom feed of a post type's latest posts, `base` the site's address, whole as a feed
    needs: Posts' at `feed.xml`, another's at its `file`, its `home` its index page; in `lang`,
    the site's Language, when it has one."""
    top = base.rstrip("/")
    shown = es[:FEED]
    said = f" xml:lang={quoteattr(lang)}" if lang else ""
    updated = max((_stamp(e.published) for e in shown), default=_stamp(""))
    out = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<feed xmlns="http://www.w3.org/2005/Atom"{said}>',
        f"<title>{escape(name)}</title>",
        f"<id>{escape(top + home)}</id>",
        f'<link rel="alternate" href={quoteattr(top + home)}/>',
        f'<link rel="self" href={quoteattr(f"{top}/{file}")}/>',
        f"<updated>{updated}</updated>",
        f"<author><name>{escape(name)}</name></author>",
        "<generator>JIG</generator>",
    ]
    for e in shown:
        url = top + e.address
        out += [
            "<entry>",
            f"<title>{escape(e.title)}</title>",
            f"<id>{escape(url)}</id>",
            f'<link rel="alternate" href={quoteattr(url)}/>',
            f"<published>{_stamp(e.date.isoformat() if e.date else e.published)}</published>",
            f"<updated>{_stamp(e.published)}</updated>",
        ]
        if e.summary:
            out.append(f"<summary>{escape(e.summary)}</summary>")
        out += [f"<category term={quoteattr(t)}/>" for t in e.tags]
        out.append("</entry>")
    out.append("</feed>")
    return "\n".join(out) + "\n"


def index(es: list[Entry]) -> str:
    """The search index a page's Search reads: each post's title, summary, tags, date and
    address, the latest first."""
    posts = [
        {
            "title": e.title,
            "summary": e.summary,
            "tags": e.tags,
            "date": e.day,
            "address": e.address,
            "type": e.type,
        }
        for e in es
    ]
    return json.dumps({"posts": posts}, ensure_ascii=False, separators=(",", ":"))
