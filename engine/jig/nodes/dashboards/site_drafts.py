"""A site's own Pages (docs/library/sites/a-site.md#a-sites-pages): a Page made in a site, a draft
there until it's published, the site a Page belongs to, and its parent Page
(docs/library/sites/a-site.md#subpages), through the same operations as the API."""

from typing import Any

from ...node import Input, Node, Output, node
from .sites import ADDRESS, SITE

PARENT = "A parent Page of the same site, its key (layout:<id>), from Get Site"


@node("sites.new_page", label="New Page", category="Sites", side_effects="Makes a Page")
class NewPage(Node):
    """A new Page (a layout of the type Page) in a site, a draft there until Publish Page
    publishes it, at its address: the one given, or its name made one (/about/), under its
    Parent's (/about/team/) when it has one. Build it with Update Layout or in the Layout Editor.
    Outputs its key and its address."""

    site = Input(str, suggest="sites", description=SITE)
    page_name = Input(str, id="name", name="Name", default="", description="Its name; empty, Page")
    address = Input(str, default="", description=f"{ADDRESS}; empty, its name made an address")
    parent = Input(
        str,
        suggest="layouts",
        default="",
        description=f"{PARENT}; empty, none, at the top",
    )
    layout = Output(str, id="layout", name="Page")
    address_out = Output(str, id="address", name="Address")

    async def run(self, site: str, name: str, address: str, parent: str) -> dict:
        done: dict[str, Any] = await self.ctx.ops.new_page(
            site.strip(), name, address, parent.strip(), self.ctx.cause
        )
        return {"layout": done["layout"], "address": done["address"]}


@node(
    "sites.page_site",
    label="Set Page's Site",
    category="Sites",
    side_effects="Changes the site a Page belongs to",
)
class SetPageSite(Node):
    """Give a Page to a site, a draft there at an address until it's published, or change its
    draft address there; an empty Site takes it out of its site. A Page belongs to one site, and
    one published in its site is unpublished there first (Unpublish Page), or moved with Move
    Page. Outputs its key and its address."""

    layout = Input(
        str,
        id="layout",
        name="Page",
        suggest="layouts",
        description="A Page's key (layout:<id>), from List Layouts",
    )
    site = Input(str, suggest="sites", default="", description=f"{SITE}; empty, none")
    address = Input(
        str, default="", description=f"{ADDRESS}; empty, its draft address or its name's"
    )
    layout_out = Output(str, id="layout", name="Page")
    address_out = Output(str, id="address", name="Address")

    async def run(self, layout: str, site: str, address: str) -> dict:
        done: dict[str, Any] = await self.ctx.ops.set_page_site(
            layout.strip(), site.strip(), address, self.ctx.cause
        )
        return {"layout": done["layout"], "address": done["address"]}


@node(
    "sites.page_parent",
    label="Set Page's Parent",
    category="Sites",
    side_effects="Moves a Page, and the Pages under it, under another",
)
class SetPageParent(Node):
    """Put a Page of a site under a parent Page of the same site, or at the top with no Parent:
    it moves to its own last part under the parent's address (/about/team/), or to the Address
    given, with the Pages under it; one published leaves a redirect, as Move Page does. A parent
    under the Page itself is refused. Outputs its key and its address."""

    site = Input(str, suggest="sites", description=SITE)
    layout = Input(
        str,
        id="layout",
        name="Page",
        suggest="layouts",
        description="A Page's key (layout:<id>), from Get Site",
    )
    parent = Input(str, suggest="layouts", default="", description=f"{PARENT}; empty, none")
    address = Input(
        str, default="", description=f"{ADDRESS}; empty, its own last part under its parent's"
    )
    layout_out = Output(str, id="layout", name="Page")
    address_out = Output(str, id="address", name="Address")

    async def run(self, site: str, layout: str, parent: str, address: str) -> dict:
        done: dict[str, Any] = await self.ctx.ops.set_page_parent(
            site.strip(), layout.strip(), parent.strip(), address, self.ctx.cause
        )
        return {"layout": done["layout"], "address": done["address"]}


@node(
    "sites.page_order",
    label="Set Page Order",
    category="Sites",
    side_effects="Changes where a Page is listed among its siblings",
)
class SetPageOrder(Node):
    """Give a Page of a site its Order, a whole number: the Pages list and the Pages a menu lists
    with no Menu go by Order, then title, siblings among siblings; 0 is none. Outputs every
    Page's Order the site has, by key."""

    site = Input(str, suggest="sites", description=SITE)
    layout = Input(
        str,
        id="layout",
        name="Page",
        suggest="layouts",
        description="A Page's key (layout:<id>), from Get Site",
    )
    order = Input(int, default=0, description="Where it goes: lower first, 0 for none")
    out = Output("json", id="order", name="Order")

    async def run(self, site: str, layout: str, order: int) -> dict:
        done = await self.ctx.ops.set_page_order(
            site.strip(), {layout.strip(): order}, self.ctx.cause
        )
        return {"order": done["order"]}
