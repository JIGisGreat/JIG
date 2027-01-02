"""Post nodes (docs/library/sites/posts.md): a site's posts, records in its posts table written
with the record nodes, listed, published in its Web Template, scheduled, unpublished and moved,
through the same operations as the API (docs/architecture/operations/README.md)."""

from typing import Any

from ...node import Input, Node, Output, node
from .sites import SITE

POST = "A post's record id (posts:<key>), from List Posts or List Records on the site's table"
INFO = (
    "The post: id, title, status, date, address, web address, when published, changed since, "
    "unlisted, template, behind, type, tags and its record's other fields, but not its Body"
)


def _post(info: dict[str, Any]) -> dict:
    return {"post": info["id"], "info": info}


@node("sites.list_posts", label="List Posts", category="Sites", cache=False)
class ListPosts(Node):
    """A site's posts of one post type, Posts at first, the latest first (up to 1,000 from
    Start): each one's record id, title, status (draft, scheduled or published), date, address,
    web address, when it was published, whether its record has changed since, its tags, and its
    record's other fields by their names, its Body only with Body on. A post is a record in the
    table Get Site names as its posts (another post type's, its post_types' table); Create Record
    and Update Record write them (title, body, summary, date, tags, address, and template for a
    Web Template of its own)."""

    site = Input(str, suggest="sites", description=SITE)
    post_type = Input(
        str,
        id="type",
        name="Post Type",
        default="",
        description="A post type's id or name, from Get Site's post_types; empty, Posts",
    )
    start = Input(int, default=0, min=0, description="How many of the latest to pass over")
    body = Input(bool, default=False, description="Give each post's Body too; off, it's left out")
    out = Output("json", id="posts", name="Posts")
    total = Output(int, description="How many posts the post type has")

    async def run(self, site: str, type: str, start: int, body: bool) -> dict:
        got = await self.ctx.ops.list_posts(site.strip(), start, type, body)
        return {"posts": got["posts"], "total": got["total"]}


@node("sites.published_posts", label="Published Posts", category="Sites", cache=False)
class PublishedPosts(Node):
    """The published posts of a site that a list set to show Posts would show, as it gives them:
    each a title, link (from the site's home), date, summary, tags, address and type, and the
    record fields its template's parameters take, by the parameters' names, as published (a
    picture as its copy in assets/), and its record's id and status; never its other fields or its
    body. Unlisted posts are left out, and drafts and scheduled posts unless Status asks for them:
    Drafts, Scheduled or All read them from their records as they are now, for a dashboard or a
    workflow; a site's published pages list only published posts."""

    site = Input(str, suggest="sites", description=SITE)
    post_type = Input(
        str,
        id="type",
        name="Post Type",
        default="",
        description="A post type's id or name, from Get Site's post_types; empty, every type",
    )
    tag = Input(str, default="", description="Only the posts with this tag; empty, any")
    count = Input(int, default=5, min=1, max=100, description="How many, at most")
    order = Input(
        "enum",
        options=[("newest", "Newest First"), ("oldest", "Oldest First"), ("title", "By Title")],
        default="newest",
        description="Newest first, oldest first, or by title",
    )
    status = Input(
        "enum",
        options=[
            ("published", "Published"),
            ("draft", "Drafts"),
            ("scheduled", "Scheduled"),
            ("all", "All"),
        ],
        default="published",
        description="Which posts: those published, the drafts, those scheduled, or all three",
    )
    language = Input(
        str,
        default="",
        description="One of the site's languages, by its tag (fr): its posts; empty, the main "
        "language's",
    )
    out = Output("json", id="posts", name="Posts")

    async def run(
        self, site: str, type: str, tag: str, count: int, order: str, status: str, language: str
    ) -> dict:
        return await self.ctx.ops.published_posts(
            site.strip(), type, tag, count, order, status, language
        )


@node(
    "sites.publish_post",
    label="Publish Post",
    category="Sites",
    side_effects="Publishes a post",
    slow=True,
    icon="lucide:newspaper",
    search=("blog", "article", "website"),
)
class PublishPost(Node):
    """Draw a post in its Web Template (its own, or the site's), by Chromium as Publish Page
    does, the template's parameters given the post's fields by name (Title, Body, Date, Tags…),
    and publish it at its address, or with none /<year>/<its title>/. Published again after
    its address changed, it's moved, a redirect left at the old one. Its record is marked
    published. Outputs its id, web address and the post."""

    site = Input(str, suggest="sites", description=SITE)
    post = Input(str, description=POST)
    post_out = Output(str, id="post", name="Post")
    url = Output(str, id="url", name="Web Address")
    info = Output("json", id="info", name="Info", description=INFO)

    async def run(self, site: str, post: str) -> dict:
        done = await self.ctx.ops.publish_post(site.strip(), post, self.ctx.cause)
        return {**_post(done), "url": done["url"]}


@node(
    "sites.schedule_post",
    label="Schedule Post",
    category="Sites",
    side_effects="Schedules a post",
)
class SchedulePost(Node):
    """Publish a post at a date and time: JIG publishes it when that comes, as Publish Post
    does, or at once if it has. A published one is unpublished first. Outputs its id."""

    site = Input(str, suggest="sites", description=SITE)
    post = Input(str, description=POST)
    at = Input(
        str,
        subtype="date",
        description="When, a date and time: 2026-12-01T09:00:00Z, or with an offset",
    )
    post_out = Output(str, id="post", name="Post")
    info = Output("json", id="info", name="Info", description=INFO)

    async def run(self, site: str, post: str, at: str) -> dict:
        return _post(await self.ctx.ops.schedule_post(site.strip(), post, at, self.ctx.cause))


@node(
    "sites.unpublish_post",
    label="Unpublish Post",
    category="Sites",
    side_effects="Unpublishes a post",
)
class UnpublishPost(Node):
    """Remove a post's page, or don't publish a scheduled one after all: it's a draft again.
    Outputs its id."""

    site = Input(str, suggest="sites", description=SITE)
    post = Input(str, description=POST)
    post_out = Output(str, id="post", name="Post")
    info = Output("json", id="info", name="Info", description=INFO)

    async def run(self, site: str, post: str) -> dict:
        return _post(await self.ctx.ops.unpublish_post(site.strip(), post, self.ctx.cause))


@node("sites.move_post", label="Move Post", category="Sites", side_effects="Moves a post")
class MovePost(Node):
    """Give a post another address in its site: a published one's page moves there, leaving a
    redirect at the old one; not onto another page. Outputs its id."""

    site = Input(str, suggest="sites", description=SITE)
    post = Input(str, description=POST)
    to = Input(str, description="Its new address in the site, /2026/hello/")
    post_out = Output(str, id="post", name="Post")
    info = Output("json", id="info", name="Info", description=INFO)

    async def run(self, site: str, post: str, to: str) -> dict:
        return _post(await self.ctx.ops.move_post(site.strip(), post, to, self.ctx.cause))


@node(
    "sites.rename_tag",
    label="Rename Tag",
    category="Sites",
    side_effects="Renames a tag in a site's posts",
    slow=True,
)
class RenameTag(Node):
    """Rename a tag in every post of a site that has it (Cats and cats are one tag), in its own
    templates and the site's Menu. The posts that were published as they are are published
    again, so their tag pages follow; one changed since keeps its changes to publish. Refused
    when the site has the new name as another tag already. Outputs the tag and the posts it was
    renamed in."""

    site = Input(str, suggest="sites", description=SITE)
    tag = Input(str, description="The tag as a post names it, from List Posts' tags")
    to = Input(str, name="New Name", description="What it's called now")
    tag_out = Output(str, id="tag", name="Tag")
    renamed = Output("json", id="posts", name="Posts", description="The posts' record ids")

    async def run(self, site: str, tag: str, to: str) -> dict:
        done = await self.ctx.ops.rename_tag(site.strip(), tag, to, self.ctx.cause)
        return {"tag": done["tag"], "posts": done["posts"]}


@node(
    "sites.rename_post_field",
    label="Rename Post Field",
    category="Sites",
    side_effects="Renames a Web Template's parameter, and its field in the posts drawn in it",
    slow=True,
)
class RenamePostField(Node):
    """Rename a Web Template's parameter, and with it the record field that gives it in every
    post of every site drawn in the template, so each keeps its value under the new name. A post
    whose field is keyed by the parameter's id needs nothing; one with a field of the new name
    already keeps its own, and is skipped. From, when given, is the name the posts' fields were
    written for, for a parameter renamed before. Outputs the posts renamed and those skipped."""

    template = Input(str, suggest="layouts", description="The Web Template's key (layout:<id>)")
    parameter = Input(str, description="The parameter, by its id or its name")
    old = Input(str, id="from", name="From", description="The posts' old name; none, its own")
    to = Input(str, name="To", description="The parameter's new name")
    renamed = Output("json", id="posts", name="Posts", description="The renamed posts' ids")
    skipped = Output("json", description="The posts whose new field was taken already")

    async def run(self, template: str, parameter: str, to: str, **inputs: Any) -> dict:
        done = await self.ctx.ops.rename_post_field(
            template.strip(), parameter.strip(), to, inputs["from"], cause=self.ctx.cause
        )
        return {"posts": done["renamed"], "skipped": done["skipped"]}


@node(
    "sites.delete_tag",
    label="Delete Tag",
    category="Sites",
    side_effects="Takes a tag off a site's posts",
    slow=True,
)
class DeleteTag(Node):
    """Take a tag off every post of a site that has it (Cats and cats are one tag), and remove
    its own templates and the Menu's link to its tag page; its tag page goes. The posts that
    were published as they are are published again; one changed since keeps its changes to
    publish. Outputs the tag and the posts it was taken off."""

    site = Input(str, suggest="sites", description=SITE)
    tag = Input(str, description="The tag as a post names it, from List Posts' tags")
    tag_out = Output(str, id="tag", name="Tag")
    taken = Output("json", id="posts", name="Posts", description="The posts' record ids")

    async def run(self, site: str, tag: str) -> dict:
        done = await self.ctx.ops.delete_tag(site.strip(), tag, self.ctx.cause)
        return {"tag": done["tag"], "posts": [p["id"] for p in done["posts"]]}
