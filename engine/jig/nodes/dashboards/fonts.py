"""Font nodes (docs/library/fonts.md#nodes): fonts as data, through the same operations as the
Resource Manager (docs/architecture/operations/README.md)."""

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

FONT = "A font's key (font:<id>), from List Fonts"


@suggestions("fonts")
async def font_keys(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [{"value": f["key"], "label": f["name"]} for f in ops.list_fonts()]


@node("fonts.list", label="List Fonts", category="Themes", cache=False)
class ListFonts(Node):
    """The fonts added to JIG, by name: each one's key, its name (its family's, as a theme's
    font families name it), metadata, and files, each with its weight and style."""

    fonts_out = Output("json", id="fonts", name="Fonts")
    count = Output(int)

    def run(self) -> dict:
        found = self.ctx.ops.list_fonts()
        return {"fonts": found, "count": len(found)}


@node("fonts.get", label="Get Font", category="Themes", cache=False)
class GetFont(Node):
    """A font: its name, metadata, and files, each with its weight and style."""

    font = Input(str, suggest="fonts", description=FONT)
    out = Output("json", id="info", name="Font")
    name = Output(str)

    def run(self, font: str) -> dict:
        got = self.ctx.ops.get_font(font.strip())
        return {"info": got, "name": got["name"]}


@node("fonts.add", label="Add Font", category="Themes", side_effects="Adds a font file")
class AddFont(Node):
    """Add a font file (TTF, OTF, WOFF or WOFF2) to JIG: to Font, or else to the font of its
    family, made if there's none, with its author, licence and copyright from the file. A file
    of the same weight and style is replaced. A theme uses it by naming its family in a font
    family (Update Theme's tokens). Outputs the font's key."""

    path = Input(str, subtype="file_path", description="The font file's path")
    font = Input(
        str,
        suggest="fonts",
        default="",
        description="A font's key to add it to (font:<id>); empty for its family's",
    )
    catalogue = Input(
        str,
        suggest="catalogues",
        description="A catalogue's path for a font it makes, such as Fonts; empty for Unassigned",
    )
    out = Output(str, id="font", name="Font")

    def run(self, path: str, font: str, catalogue: str) -> dict:
        done = self.ctx.ops.add_font(path, font, self.ctx.cause, catalogue=catalogue.strip())
        return {"font": done["key"]}


@node("fonts.update", label="Update Font", category="Themes", side_effects="Changes a font")
class UpdateFont(Node):
    """Change a font: the fields picked as sockets, and Changes, what to set (name, the family's
    as themes name it; description, catalogue (by id), tags, author, licence, copyright).
    Outputs its key."""

    font = Input(str, suggest="fonts", description=FONT)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            name_field("font"),
            description_field("font"),
            catalogue_field(),
            *asset_fields(),
        ],
        description=FIELDS,
    )
    out = Output(str, id="font", name="Font")

    def run(self, font: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(changes, fields, LIBRARY_NULLABLE)
        if "tags" in changes:
            changes["tags"] = tag_list(changes["tags"])
        done = self.ctx.ops.update_font(font.strip(), changes, self.ctx.cause)
        return {"font": done["key"]}


@node(
    "fonts.remove_file",
    label="Remove Font File",
    category="Themes",
    side_effects="Removes a font file",
)
class RemoveFontFile(Node):
    """Remove one of a font's files, named as Get Font lists them; the font stays. Outputs its
    key."""

    font = Input(str, suggest="fonts", description=FONT)
    file = Input(str, description="The file's name, as Get Font lists its files")
    out = Output(str, id="font", name="Font")

    def run(self, font: str, file: str) -> dict:
        done = self.ctx.ops.remove_font_file(font.strip(), file.strip(), self.ctx.cause)
        return {"font": done["key"]}


@node("fonts.delete", label="Delete Font", category="Themes", side_effects="Deletes a font")
class DeleteFont(Node):
    """Delete a font and its files; a theme that names it falls back to the next of its fonts.
    Outputs its key."""

    font = Input(str, suggest="fonts", description=FONT)
    out = Output(str, id="font", name="Font")

    def run(self, font: str) -> dict:
        return {"font": self.ctx.ops.delete_font(font.strip(), self.ctx.cause)}
