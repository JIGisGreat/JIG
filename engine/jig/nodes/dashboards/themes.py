"""Theme nodes (docs/library/themes.md#nodes): themes as data, through the same operations as the
Resource Manager and the Theme Editor (docs/architecture/operations/README.md)."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import (
    FIELDS,
    LIBRARY_NULLABLE,
    asset_fields,
    catalogue_field,
    changes_with,
    description_field,
    name_field,
    tag_list,
)

THEME = "A theme's key (theme:<id>), from List Themes"


def sets_field(section: str, what: str) -> Input:
    return Input(
        "json",
        id=section,
        default={},
        description=f"{what}, an object by key; a key's null puts it back to JIG Default's",
    )


@suggestions("themes")
async def theme_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [{"value": t["key"], "label": t["name"]} for t in ops.list_themes()]


@node("themes.list", label="List Themes", category="Themes", cache=False)
class ListThemes(Node):
    """The themes, the built-in ones first (JIG Default, the design system as it is, the first of
    them): each one's key, name, metadata, whether it's built in, and what it sets, only what
    differs from JIG Default."""

    themes_out = Output("json", id="themes", name="Themes")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.list_themes()
        return {"themes": found, "count": len(found)}


@node("themes.get", label="Get Theme", category="Themes", cache=False)
class GetTheme(Node):
    """A theme: its name, metadata, whether it's built in, and what it sets, only what differs
    from JIG Default."""

    theme = Input(str, suggest="themes", description=THEME)
    out = Output("json", id="info", name="Theme")
    name = Output(str)

    def run(self, theme: str) -> dict:
        got = self.ctx.ops.get_theme(theme.strip())
        return {"info": got, "name": got["name"]}


@node("themes.create", label="Create Theme", category="Themes", side_effects="Adds a theme")
class CreateTheme(Node):
    """A new theme, a copy of From, or setting nothing (JIG Default's look) when From is empty;
    the built-in themes are changed only through a copy. Outputs its key."""

    source = Input(
        str,
        id="source",
        name="From",
        default="",
        suggest="themes",
        description="The key of a theme to copy (theme:<id>), from List Themes; empty for none",
    )
    theme_name = Input(
        str, id="name", name="Name", default="", description="Its name; From's if empty"
    )
    description = Input(str, multiline=True, description="What it looks like, or is for")
    out = Output(str, id="theme", name="Theme")

    def run(self, source: str, name: str, description: str) -> dict:
        data: dict[str, Any] = {"from": source.strip()}
        if name.strip():
            data["name"] = name
        if description:
            data["description"] = description
        return {"theme": self.ctx.ops.create_theme(data, self.ctx.cause)["key"]}


@node("themes.update", label="Update Theme", category="Themes", side_effects="Changes a theme")
class UpdateTheme(Node):
    """Change a theme: the fields picked as sockets, and Changes, what to set (name, description,
    catalogue (by id), tags, author, licence, copyright, and what it sets: palettes, each role's
    palette by name; light and dark, each colour's value on that side, a shade such as slate-300
    or primary-600, one at an opacity, neutral-900/50, or hex, #RRGGBB, and a kind of control's
    (button-inner) one of the others followed, @bg-surface; tokens, each token's value, a
    scale's base in rem or its factor, a border's width in pixels, a kind of control's
    roundness, a font family's names as a list, a shadow's {x, y, blur, spread} in pixels; keys
    as List Themes and
    docs/library/themes.md name them). A section's keys are set over what it has, null putting
    one back; a value set to JIG Default's is dropped. A key JIG doesn't know or a value it
    can't read is refused; a built-in theme is never changed. Outputs its key."""

    theme = Input(str, suggest="themes", description=THEME)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            name_field("theme"),
            description_field("theme"),
            catalogue_field(),
            *asset_fields(),
            sets_field("palettes", "Each role's palette: primary, accent, success and so on"),
            sets_field("light", "Its colours on the light side"),
            sets_field("dark", "Its colours on the dark side"),
            sets_field("tokens", "Its tokens: radii, spaces, type, borders, fonts and shadows"),
        ],
        description=FIELDS,
    )
    out = Output(str, id="theme", name="Theme")

    def run(self, theme: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(changes, fields, LIBRARY_NULLABLE)
        if "tags" in changes:
            changes["tags"] = tag_list(changes["tags"])
        done = self.ctx.ops.update_theme(theme.strip(), changes, self.ctx.cause)
        return {"theme": done["key"]}


@node("themes.delete", label="Delete Theme", category="Themes", side_effects="Deletes a theme")
class DeleteTheme(Node):
    """Delete a theme; a built-in one can't be. Outputs its key."""

    theme = Input(str, suggest="themes", description=THEME)
    out = Output(str, id="theme", name="Theme")

    def run(self, theme: str) -> dict:
        return {"theme": self.ctx.ops.delete_theme(theme.strip(), self.ctx.cause)}
