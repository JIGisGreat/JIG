"""Site nodes (docs/library/sites/a-site.md#nodes): sites as data, and their pages published,
unpublished and moved, through the same operations as the API
(docs/architecture/operations/README.md)."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import FIELDS, changes_with
from .site_fields import site_fields, starter_field

SITE = "A site's key (site:<id>), from List Sites"
ADDRESS = "An address in the site: / its home, /about/, /2026/hello/"


@suggestions("sites")
async def site_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [{"value": s["key"], "label": s["name"]} for s in ops.list_sites()]


@node("sites.list", label="List Sites", category="Sites", cache=False)
class ListSites(Node):
    """The sites, by name: each one's key, name, address, theme, side, posts table, posts', tag
    pages' and Pages' templates, submissions table, posts' address, Menu, folder, the pages it
    has published (address, layout, title, when, web address, a post's record id, a tag page's
    tag, its Forms), its draft Pages (layout, address, title) and its redirects."""

    sites_out = Output("json", id="sites", name="Sites")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.list_sites()
        return {"sites": found, "count": len(found)}


@node("sites.get", label="Get Site", category="Sites", cache=False)
class GetSite(Node):
    """A site: its name, address, theme, side, posts table (its posts are records there, List
    Posts lists them), posts', tag pages' and Pages' templates, submissions table (what visitors
    send through its Forms, a record each), posts' address, Menu, folder, the pages it has
    published, its draft Pages and its redirects; its other post types (post_types, each with its
    table, templates and addresses), Posts' index page and its tags' own templates; its other
    languages, and its translations (each page's and post's language and original, by
    page:<key> or post:<id>)."""

    site = Input(str, suggest="sites", description=SITE)
    out = Output("json", id="info", name="Site")
    pages = Output("json", description="Its pages: address, layout, title, when, web address")

    def run(self, site: str) -> dict:
        got = self.ctx.ops.get_site(site.strip())
        return {"info": got, "pages": got["pages"]}


@node("sites.create", label="Create Site", category="Sites", side_effects="Adds a site")
class CreateSite(Node):
    """A new site, publishing nothing yet: Publish Page puts pages in it, and Publish Post its
    posts, records in its posts table; started from Simple Site, its templates are ready to
    draw them in. Outputs its key."""

    site_name = Input(str, id="name", name="Name", default="Site", description="Its name")
    (
        address,
        theme,
        side,
        posts,
        template,
        tag_template,
        page_template,
        submissions,
        post_address,
        menu,
        site_description,
        icon,
        image,
        source_link,
        language,
        languages,
        index_template,
        index_address,
        post_types,
        tag_templates,
        type_names,
    ) = site_fields()[1:]
    starter = starter_field()
    out = Output(str, id="site", name="Site")

    async def run(
        self,
        name: str,
        address: str,
        theme: str,
        side: str,
        posts: str,
        template: str,
        tag_template: str,
        page_template: str,
        submissions: str,
        post_address: str,
        menu: Any,
        description: str,
        icon: str,
        image: str,
        source_link: bool,
        language: str,
        languages: Any,
        index_template: str,
        index_address: str,
        post_types: Any,
        tag_templates: Any,
        type_names: Any,
        starter: str,
    ) -> dict:
        data = {
            "name": name,
            "address": address,
            "theme": theme.strip() or None,
            "side": side,
            "posts": posts,
            "template": template.strip() or None,
            "tag_template": tag_template.strip() or None,
            "page_template": page_template.strip() or None,
            "submissions": submissions,
            "post_address": post_address,
            "menu": menu or [],
            "description": description,
            "icon": icon,
            "image": image,
            "source_link": source_link,
            "language": language,
            "languages": languages or [],
            "index_template": index_template.strip() or None,
            "index_address": index_address,
            "post_types": post_types or [],
            "tag_templates": tag_templates or [],
            "type_names": type_names or {},
            "starter": "" if starter == "none" else starter,
        }
        return {"site": (await self.ctx.ops.create_site(data, self.ctx.cause))["key"]}


@node("sites.update", label="Update Site", category="Sites", side_effects="Changes a site")
class UpdateSite(Node):
    """Change a site: the fields picked as sockets, and Changes, what to set (name, address,
    theme, side, posts, template, tag_template, page_template, submissions, post_address, menu,
    description, icon, image, source_link, language, languages, index_template, index_address,
    post_types, tag_templates, type_names). What's published next is drawn with them; what's there
    stays as it was, but for the tag and index pages, the feeds, the search index, the sitemap, the
    missing page and what each page's head and foot say of the site, which follow; a post
    already published keeps its address. Outputs its key."""

    site = Input(str, suggest="sites", description=SITE)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(fields=site_fields(), description=FIELDS)
    out = Output(str, id="site", name="Site")

    async def run(self, site: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(
            changes,
            fields,
            ("theme", "template", "tag_template", "page_template", "index_template"),
        )
        made = await self.ctx.ops.update_site(site.strip(), changes, self.ctx.cause)
        return {"site": made["key"]}


@node("sites.delete", label="Delete Site", category="Sites", side_effects="Deletes a site")
class DeleteSite(Node):
    """Delete a site, everything it published and what visitors sent that JIG hasn't taken yet
    (what it has is in the submissions table, which stays). Outputs its key."""

    site = Input(str, suggest="sites", description=SITE)
    out = Output(str, id="site", name="Site")

    async def run(self, site: str) -> dict:
        return {"site": await self.ctx.ops.delete_site(site.strip(), self.ctx.cause)}


@node(
    "sites.publish",
    label="Publish Page",
    category="Sites",
    side_effects="Publishes a page",
    slow=True,
    icon="lucide:globe",
    search=("web", "blog", "html", "website", "post"),
)
class PublishPage(Node):
    """Draw a Page (a layout of the type Page) as the Layout Editor draws it, by Chromium, which
    Preferences › System › Runtimes or Install Runtime installs, and publish it in a site at an
    address, over what's there. Parameters sets its parameters, by id or name; its data sources
    that run when it's shown run first. Outputs the address, the file written, its web address
    (when the site's is known), Still: the components a reader can't use yet, and Unlinked:
    the site's pages it links to (page:<layout key> in a Link) that aren't published, drawn as
    no link."""

    site = Input(str, suggest="sites", description=SITE)
    layout = Input(
        str, suggest="layouts", description="A Page's key (layout:<id>), from List Layouts"
    )
    address = Input(str, default="/", description=ADDRESS)
    values = Input(
        "json",
        id="values",
        name="Parameters",
        default={},
        description="The page's parameters' values, an object by id or name",
    )
    address_out = Output(str, id="address", name="Address")
    path = Output(str, id="path", name="Path")
    url = Output(str, id="url", name="Web Address")
    still = Output("json", description="The components a reader can't use yet")
    unlinked = Output("json", description="The site's pages it links to that aren't published")

    async def run(self, site: str, layout: str, address: str, values: Any) -> dict:
        done = await self.ctx.ops.publish_page(
            site.strip(), layout.strip(), address, values, self.ctx.cause
        )
        return {k: done[k] for k in ("address", "path", "url", "still", "unlinked")}


@node(
    "sites.unpublish", label="Unpublish Page", category="Sites", side_effects="Unpublishes a page"
)
class UnpublishPage(Node):
    """Remove the page published at an address in a site, or the redirect there. Outputs the
    site's key."""

    site = Input(str, suggest="sites", description=SITE)
    address = Input(str, default="/", description=ADDRESS)
    out = Output(str, id="site", name="Site")

    async def run(self, site: str, address: str) -> dict:
        done = await self.ctx.ops.unpublish_page(site.strip(), address, self.ctx.cause)
        return {"site": done["key"]}


@node("sites.move", label="Move Page", category="Sites", side_effects="Moves a page")
class MovePage(Node):
    """Move a published page to another address in its site, leaving a redirect at the old
    one; not onto another page. Outputs its new address."""

    site = Input(str, suggest="sites", description=SITE)
    address = Input(str, description=ADDRESS)
    to = Input(str, description="Where it goes, an address in the site")
    out = Output(str, id="address", name="Address")

    async def run(self, site: str, address: str, to: str) -> dict:
        await self.ctx.ops.move_page(site.strip(), address, to, self.ctx.cause)
        return {"address": to}


@node(
    "sites.visibility",
    label="Set Visibility",
    category="Sites",
    side_effects="Changes who can find a page",
)
class SetVisibility(Node):
    """Make a published page public or unlisted. An unlisted page stays at its address, for
    whoever has the link, but is left out of every list, tag page, the feed and the search
    index, and asks search engines not to index it; a post's record follows. A draft post is
    made unlisted by its record's `unlisted` field, as Update Record sets it. Outputs the
    site's key."""

    site = Input(str, suggest="sites", description=SITE)
    address = Input(str, default="/", description=ADDRESS)
    visibility = Input(
        "enum",
        options=[("public", "Public"), ("unlisted", "Unlisted")],
        default="public",
        description="Public, or Unlisted: only for whoever has the link",
    )
    out = Output(str, id="site", name="Site")

    async def run(self, site: str, address: str, visibility: str) -> dict:
        done = await self.ctx.ops.set_visibility(site.strip(), address, visibility, self.ctx.cause)
        return {"site": done["key"]}


@node("sites.again", label="Publish Again", category="Sites", side_effects="Publishes pages again")
class PublishAgain(Node):
    """Draw a site's pages again with what they were published with, in their layout and
    theme as they are now: after the site's theme, a layout or a template changed. Addresses
    names the pages, a list or one; empty, every page. A post whose template is another now
    is published from its record, as Publish Post does. It goes on in the background, a page
    at a time, about half a second each; outputs the addresses to be drawn."""

    site = Input(str, suggest="sites", description=SITE)
    addresses = Input("json", default=[], description="The pages' addresses; empty, every page")
    out = Output("json", id="addresses", name="Addresses")

    async def run(self, site: str, addresses: Any) -> dict:
        done = await self.ctx.ops.publish_again(site.strip(), addresses or None, self.ctx.cause)
        return {"addresses": done["addresses"]}
