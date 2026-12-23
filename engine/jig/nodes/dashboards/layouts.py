"""Layout nodes (docs/editors/layout-editor/the-editor.md#nodes): layouts as data, through the same
operations as the Layout Editor (docs/architecture/operations/README.md); Render Layout is
`rendering.py`'s. What a layout shows has no nodes: the workflows behind its data sources do the
work."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import (
    FIELDS,
    catalogue_field,
    changes_with,
    description_field,
    icon_field,
    name_field,
    project_field,
)

LAYOUT = "A layout's key (layout:<id>), from List Layouts"
TYPES = [
    ("widget", "Widget"),
    ("layout", "Layout"),
    ("page", "Page"),
    ("web_template", "Web Template"),
    ("page_template", "Document Template"),
]
TYPE = (
    "What it's for: a Widget, placed on dashboards; a Layout; a Page; a Web Template, what a "
    "site's posts and tag pages are drawn in; or a Document Template, what a Layout's pages are "
    "based on"
)
PAGE = (
    "A fixed-size page's size, {w, h} in pixels (A4 is 794 by 1123), its components placed on "
    "it by their box; null for a layout that flows. Never a widget's or a Web Template's, and "
    "always a Document Template's"
)
THEME = (
    "The theme it's drawn in on the canvas, presenting and rendered, a theme's key (theme:<id>) "
    "from List Themes; empty for JIG Default, a Document Template's for its page's, or a Web "
    "Template's for its site's. Never a "
    "widget's"
)


@suggestions("layouts")
async def layout_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [{"value": w["key"], "label": w["name"]} for w in ops.list_layouts()]


@node("layouts.list", label="List Layouts", category="Layouts", cache=False)
class ListLayouts(Node):
    """The layouts: each one's key, type, name, description, size, parameters, outputs, events,
    data sources and components, and a Layout's pages."""

    layouts_out = Output("json", id="layouts", name="Layouts")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.list_layouts()
        return {"layouts": found, "count": len(found)}


@node("layouts.get", label="Get Layout", category="Layouts", cache=False)
class GetLayout(Node):
    """A layout, with what each of its data sources runs."""

    layout = Input(str, suggest="layouts", description=LAYOUT)
    out = Output("json", id="info", name="Layout")
    name = Output(str)

    def run(self, layout: str) -> dict:
        got = self.ctx.ops.get_layout(layout.strip())
        return {"info": got, "name": got["name"]}


@node("layouts.create", label="Create Layout", category="Layouts", side_effects="Adds a layout")
class CreateLayout(Node):
    """A new, empty layout of a type: a Widget, placed on dashboards; a Layout, a document of
    pages, which starts with one; a Document Template, what a Layout's pages are based on; a
    Web Template, what a site's posts and tag pages are drawn in; or a Page. A Layout or a Page
    may be a fixed-size page, given a Page Width and Height; a Document Template always is
    (Slides 16:9 without them), and a Widget and a Web Template never. Outputs its key."""

    layout_type = Input(
        str, id="type", name="Type", default="widget", options=TYPES, description=TYPE
    )
    layout_name = Input(
        str,
        id="name",
        name="Name",
        default="",
        description="The layout's name; its type's if empty",
    )
    description = Input(str, multiline=True, description="What it shows")
    page_w = Input(
        float,
        id="page_w",
        name="Page Width",
        default=0,
        min=0,
        max=20_000,
        description="A fixed-size page's width in pixels; 0 for a layout that flows",
    )
    page_h = Input(
        float,
        id="page_h",
        name="Page Height",
        default=0,
        min=0,
        max=20_000,
        description="A fixed-size page's height in pixels; 0 for a layout that flows",
    )
    out = Output(str, id="layout", name="Layout")

    def run(self, type: str, name: str, description: str, page_w: float, page_h: float) -> dict:
        data: dict[str, Any] = {"type": type, "name": name, "description": description}
        if page_w or page_h:
            data["page"] = {"w": page_w, "h": page_h}
        done = self.ctx.ops.create_layout(data, self.ctx.cause)
        return {"layout": done["key"]}


@node("layouts.update", label="Update Layout", category="Layouts", side_effects="Changes a layout")
class UpdateLayout(Node):
    """Change a layout: the fields picked as sockets, and Changes, what to set (type, name,
    description, catalogue, icon, w, h, fit, page, a fixed-size page's size, parameters, outputs
    (values it gives, each with a value binding), events (a control's, by component and event, or
    a data source's finishing, by source), sources,
    components (a Layout's are on its pages), pages (a Layout's: each its components, notes and
    template, a Document Template's key, whose components are drawn under its own), template, a
    Page's Web Template, each list whole,
    a component's box its place on a page, a Widget or Repeat
    component's widget and params the widget it shows and its parameters, a Page's own
    component's slot the template's Slot it fills, by name, and surface, its
    Background and Padding as bindings, theme and side, the theme it's drawn in and its light or
    dark side, and project, the key of the one its data sources run in,
    or null). Outputs its key."""

    layout = Input(str, suggest="layouts", description=LAYOUT)
    changes = Input(
        "json",
        default={},
        approvals_inside=True,
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="type", name="Type", default="widget", options=TYPES, description=TYPE),
            name_field("layout"),
            description_field("layout"),
            catalogue_field(),
            icon_field(),
            Input(
                int,
                id="w",
                name="Width",
                default=4,
                min=1,
                max=48,
                description="Its width, in columns",
            ),
            Input(
                int,
                id="h",
                name="Height",
                default=3,
                min=1,
                max=48,
                description="Its height, in rows, when it isn't fitted",
            ),
            Input(
                bool,
                id="fit",
                name="Fit Height",
                default=True,
                description="Placed, it takes the rows its content needs rather than Height",
            ),
            Input("json", id="page", default=None, description=PAGE),
            Input(str, id="theme", name="Theme", default="", suggest="themes", description=THEME),
            Input(
                str,
                id="side",
                name="Side",
                default="light",
                options=[("light", "Light"), ("dark", "Dark")],
                description="The side of its theme it's drawn in, wherever it's shown",
            ),
            Input(
                "json", id="parameters", default=[], description="Its parameters, the whole list"
            ),
            Input("json", id="outputs", default=[], description="Its outputs, the whole list"),
            Input("json", id="events", default=[], description="Its events, the whole list"),
            Input(
                "json",
                id="sources",
                default=[],
                approvals_inside=True,
                description="Its data sources, the whole list, each running a workflow (its "
                "workflow, a link key) or a node without side effects (its node, a type id)",
            ),
            Input(
                "json",
                id="components",
                default=[],
                description="Its components, the whole list; a Widget component shows the "
                "widget its widget names, its parameters bound in params, and a Repeat one for "
                "each item of its items, or with no widget the components inside it, which bind "
                "to the item's fields with item bindings; on a page, each one on "
                "the page itself may have a box, {x, y, w, h} in pixels",
            ),
            Input(
                "json",
                id="pages",
                default=[],
                description="A Layout's pages, the whole list, each {components, notes, "
                "template}: its components as Components has them, ids unique across every "
                "page, its speaker's notes, and the key of the Document Template it's based on, or "
                "null. A Text's {page} and {pages} show its number and how many there are",
            ),
            Input(
                str,
                id="template",
                name="Template",
                default="",
                suggest="layouts",
                description="A Page's Web Template (layout:<id>), drawn around it: its own "
                "components fill the template's Slots, each naming its slot in its slot field "
                "(none fills Content, or the first); empty, its site's Page Template. A Web "
                "Template's is its parent, drawn around it the same way; empty, none",
            ),
            Input(
                "json",
                id="surface",
                default={},
                description="Its Background and Padding, as bindings by property",
            ),
            project_field("its data sources run"),
        ],
        description=FIELDS,
    )
    out = Output(str, id="layout", name="Layout")

    def run(self, layout: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(
            changes, fields, ("catalogue", "icon", "project", "theme", "template")
        )
        done = self.ctx.ops.update_layout(layout.strip(), changes, self.ctx.cause)
        return {"layout": done["key"]}


@node("layouts.delete", label="Delete Layout", category="Layouts", side_effects="Deletes a layout")
class DeleteLayout(Node):
    """Delete a layout; dashboards that place it show that it's missing. Outputs its key."""

    layout = Input(str, suggest="layouts", description=LAYOUT)
    out = Output(str, id="layout", name="Layout")

    def run(self, layout: str) -> dict:
        return {"layout": self.ctx.ops.delete_layout(layout.strip(), self.ctx.cause)}


@node(
    "layouts.rename_item_field",
    label="Rename Item Field",
    category="Layouts",
    side_effects="Renames a List parameter's field, and in the values given it",
)
class RenameItemField(Node):
    """Rename an Item Field of a layout's List parameter, and with it every value already given
    the parameter, so none loses the field: its Default, the Widget and Repeat components showing
    the layout, the Item bindings of a Repeat over it, its placements on dashboards, a Page's
    published values, and for a Web Template's parameter, each Page and Web Template drawn in it
    with a parameter of the same name. A record without the field is left as it is, and one with
    the new name already keeps its own. Outputs the layout's key, how many documents changed and
    how many Item bindings."""

    layout = Input(str, suggest="layouts", description=LAYOUT)
    parameter = Input(str, description="The List parameter, by its id or its name")
    old = Input(str, id="from", name="From", description="The field's name now")
    to = Input(str, name="To", description="The field's new name")
    out = Output(str, id="layout", name="Layout")
    changed = Output(int, description="How many documents changed: layouts, dashboards, sites")
    bindings = Output(int, description="How many Item bindings of a Repeat's components changed")

    async def run(self, layout: str, parameter: str, to: str, **inputs: Any) -> dict:
        done: dict[str, Any] = await self.ctx.ops.rename_item_field(
            layout.strip(), parameter.strip(), inputs["from"], to, self.ctx.cause
        )
        return {
            "layout": done["layout"],
            "changed": sum(len(v) for v in done["changed"].values()),
            "bindings": done["bindings"],
        }
