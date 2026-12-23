"""A site's post types and tag templates (docs/library/sites/posts.md#post-types), E133 (`b82b`).

A **post type** is a stream of posts of its own: a table its posts are records of, the address
they're published at, the Web Template they're drawn in, an index page listing them, and a feed.
Posts is the first, made of the site's own fields as before (`posts`, `template`,
`post_address`, `index_template`, `index_address`); any others are the site's `post_types`.
Named after WordPress's custom post types, since a library's *collection* is something else in
JIG (docs/library/projects.md).

A **tag template** gives one tag its own tag page's template, its posts' template, or both, over
the site's Tag Template and its post types' Post Templates."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

# Posts, the post type every site has, made of its own fields.
POSTS = "posts"
POSTS_NAME = "Posts"
# A post type's id, as its addresses and files name it.
TYPE_ID = r"^[a-z0-9][a-z0-9-]{0,39}$"
# The id no post type can have, whose feed holds every type's posts together, at `feeds/all.xml`:
# a post type's own feeds are `feeds/<id>.xml`, so the address is one no type's can be.
ALL = "all"
# Where a post type's feed is, but for Posts', `feed.xml` beside the pages.
FEEDS = "feeds"


class PostType(BaseModel):
    """A stream of posts beside Posts: Projects, say. Frozen, as a site's pages are."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(pattern=TYPE_ID)
    name: str
    # The table in the user database its posts are records of.
    table: str
    # The Web Template its posts are drawn in unless one names its own; none, the site's Post
    # Template.
    template: str | None = None
    # Where a post of it with no address of its own is published: `{year}`, `{month}`, `{day}`
    # and `{slug}` filled in.
    address: str = ""
    # Its index page, listing its posts, drawn in `index_template` at `index_address`; with no
    # template, it has none.
    index_template: str | None = None
    index_address: str = ""


class TagTemplate(BaseModel):
    """One tag's own templates: its tag page's, and its posts', each over the site's."""

    model_config = ConfigDict(frozen=True)

    tag: str
    template: str | None = None
    post_template: str | None = None


def feed_file(type_id: str) -> str:
    """Where a post type's feed is in the site's folder: Posts' `feed.xml`, any other's
    `feeds/<id>.xml`."""
    return "feed.xml" if type_id in ("", POSTS) else f"{FEEDS}/{type_id}.xml"


def all_feed_file() -> str:
    """Where the feed of every post type's posts together is, kept only by a site with more than
    one (with one, it would be `feed.xml` again)."""
    return f"{FEEDS}/{ALL}.xml"


def type_of(post_type: str) -> str:
    """A page's post type as it's kept ('' for Posts) as an id."""
    return post_type or POSTS
