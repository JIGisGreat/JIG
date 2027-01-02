"""A site in more than one language (docs/library/sites/languages.md): a Page's or a post's
translation made, and its language and original set, through the same operations as the API."""

from typing import Any

from ...node import Input, Node, Output, node
from .sites import SITE

ITEM = "A Page's key (layout:<id>) or a post's record id (posts:abc), or either as page:… or post:…"
LANGUAGE = "One of the site's languages, a tag (fr, pt-BR); its main Language's is the main one"


@node(
    "sites.new_translation",
    label="New Translation",
    category="Sites",
    side_effects="Makes a Page or a post",
)
class NewTranslation(Node):
    """A translation of a Page or a post of a site in another of its languages: a copy of it to
    translate, a draft, linked to the original with its other translations. A Page's is a new Page
    named with its language, at the original's address under the language's prefix (/fr/about/);
    a post's a new record in its table. Rewrite it in its language (Update Layout, Update Record),
    then publish it as any other. Outputs what it is (page:… or post:…), its Page's key or its
    record's id, and its address."""

    site = Input(str, suggest="sites", description=SITE)
    of = Input(str, id="of", name="Original", description=ITEM)
    language = Input(str, default="", description=LANGUAGE)
    target = Output(str, id="target", name="Translation")
    made = Output(str, id="made", name="Page or Post")
    address = Output(str)

    async def run(self, site: str, of: str, language: str) -> dict:
        done: dict[str, Any] = await self.ctx.ops.new_translation(
            site.strip(), of.strip(), language, self.ctx.cause
        )
        made = done.get("layout") or done.get("post") or ""
        return {"target": done["target"], "made": made, "address": done["address"]}


@node(
    "sites.set_translation",
    label="Set Translation",
    category="Sites",
    side_effects="Changes a Page's or a post's language",
)
class SetTranslation(Node):
    """Set a Page's or a post's language in its site, and the original it's a translation of, to
    link pages made apart as one; with no Original, it's a page of its own. A draft Page moves
    under its language's prefix. Changing a published one's language is refused: unpublish it
    first, as its language is where it's published. Outputs what it is and its address."""

    site = Input(str, suggest="sites", description=SITE)
    item = Input(str, id="target", name="Page or Post", description=ITEM)
    language = Input(str, default="", description=f"{LANGUAGE}; empty, the main one")
    of = Input(str, id="of", name="Original", default="", description=f"{ITEM}; empty, none")
    target = Output(str, id="target", name="Translation")
    address = Output(str)

    async def run(self, site: str, target: str, language: str, of: str) -> dict:
        done: dict[str, Any] = await self.ctx.ops.set_translation(
            site.strip(), target.strip(), language, of.strip(), self.ctx.cause
        )
        return {"target": done["target"], "address": done["address"]}
