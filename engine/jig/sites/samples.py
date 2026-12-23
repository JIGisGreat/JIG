"""The sample content a site started from Simple Site comes with
(docs/library/sites/a-site.md#starters): a Home and an About Page and a post, drafts each, short and
plainly samples, to rewrite or delete. Home is drawn in the site's Page Template, About in the Side
Page Template, so a new user sees pages in different templates, their slots filled, a parameter
bound to what's given and the menu picking the pages up as they're published."""

from __future__ import annotations

from typing import Any


def _bound(value: Any) -> dict[str, Any]:
    if isinstance(value, dict) and "kind" in value:
        return value
    return {"kind": "static", "value": value}


def _c(cid: str, kind: str, parent: str | None = None, slot: str = "", **props: Any) -> dict:
    """A component, its properties static values unless given as bindings."""
    out: dict[str, Any] = {
        "id": cid,
        "type": kind,
        "parent": parent,
        "props": {k: _bound(v) for k, v in props.items()},
        "on": {},
    }
    if slot:
        out["slot"] = slot
    return out


HEADING = {"size": "3xl", "weight": "bold", "font": "display", "line_height": "tight"}


def home(name: str) -> dict[str, Any]:
    """Home, at the site's top: a welcome, a button to the posts, and its Latest posts, a Link
    List bound to the parameter Latest, which each page is given when it's published."""
    return {
        "name": "Home",
        "description": "A sample home page: rewrite it, or delete it.",
        "parameters": [
            {
                "id": "latest",
                "name": "Latest",
                "type": "list",
                "default": [{"Title": "A Sample Post", "Link": ""}],
                "description": "The site's latest posts, given when it's published",
                "fields": [{"name": "Title"}, {"name": "Link", "kind": "link"}],
            }
        ],
        "components": [
            _c("home", "column", slot="Content", gap="lg"),
            _c("welcome", "text", "home", text=f"Welcome to {name}", **HEADING),
            _c(
                "intro",
                "markdown",
                "home",
                text="This is a sample home page, ready to rewrite. Its words and button fill "
                "the **Content** slot of the site's Page Template, which sits inside the site "
                "template with its header and footer.\n\nOpen it in the Layout Editor to change "
                "it, then publish it from the Sites editor.",
            ),
            _c(
                "more",
                "button",
                "home",
                label="Read the posts",
                icon="lucide:arrow-right",
                link="index:posts",
                variant="outline",
                width="hug",
            ),
            _c("latest_heading", "text", "home", text="Latest posts", size="xl", weight="bold"),
            _c(
                "latest",
                "linklist",
                "home",
                items={"kind": "param", "param": "latest"},
                divided=True,
                compact=False,
            ),
        ],
    }


def about(template: str) -> dict[str, Any]:
    """About, drawn in the Side Page Template (`template`): its words in Content and a picture's
    place in Side."""
    return {
        "name": "About",
        "description": "A sample about page: rewrite it, or delete it.",
        "template": template,
        "components": [
            _c("about", "column", slot="Content", gap="md"),
            _c("title", "text", "about", text="About", **HEADING),
            _c(
                "words",
                "markdown",
                "about",
                text="A sample page, drawn in a different template from Home: the **Side Page "
                "Template**, with a column beside its content. Its words fill the Content slot, "
                "and the picture beside them the Side slot.\n\nSay who you are and what the "
                "site is for.",
            ),
            _c("picture", "column", slot="Side", gap="xs"),
            _c("photo", "image", "picture", alt="A picture of you", ratio="1:1"),
            _c("caption", "text", "picture", text="Your picture here", size="xs", tone="tertiary"),
        ],
    }


# The sample post, a record in the site's posts table, a draft.
POST = {
    "title": "A Sample Post",
    "summary": "A sample post, to rewrite or delete.",
    "body": "This is a sample post, a draft to rewrite or delete. The Post Template shows its "
    "title, date and tags, and this text fills its **Content** slot.\n\nWrite it in Markdown:\n\n"
    "- *emphasis* and **bold**\n- lists like this one\n- links to the site's pages",
    "tags": ["sample"],
    "status": "draft",
}
