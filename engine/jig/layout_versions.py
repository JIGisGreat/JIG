"""A layout's format versions before this one (`layouts.LAYOUT_VERSION`), read up: the one place
the engine knows a component's properties, since migrating a document is the engine's job."""

from __future__ import annotations

from typing import Any

from .migrate_fields import OLD_FILES

# A Text's Size before version 2, on a scale of its own: Large and Huge, as the type scale's steps.
_OLD_SIZES = {"md": "lg", "xl": "3xl"}


def _version_2(doc: dict[str, Any]) -> dict[str, Any]:
    """Version 2 (E53): a Text's Bold becomes its Weight, and its Size names the type scale's
    step: Large (`md`) is `lg`, and Huge (`xl`) is `3xl`, which was Semibold. The one place the
    engine knows a component's properties, since migrating a document is the engine's job. A
    Bold bound to come from elsewhere is dropped, as a weight isn't true or false, and a Size
    bound to a parameter keeps the value it's given."""
    for c in doc.get("components") or []:
        props = c.get("props") if isinstance(c, dict) and c.get("type") == "text" else None
        if not isinstance(props, dict):
            continue
        bold, size = props.pop("bold", None), props.get("size")
        old = size.get("value") if isinstance(size, dict) and size.get("kind") == "static" else None
        if isinstance(size, dict) and old in _OLD_SIZES:
            props["size"] = {**size, "value": _OLD_SIZES[old]}
        if isinstance(bold, dict) and bold.get("kind") == "static" and bold.get("value") is True:
            props["weight"] = {"kind": "static", "value": "bold"}
        elif old == "xl":
            props["weight"] = {"kind": "static", "value": "semibold"}
    doc["version"] = 2
    return doc


def _version_3(doc: dict[str, Any]) -> dict[str, Any]:
    """Version 3 (2dd6): a component's size is its Width and Height, each Hug, Fill or Fixed. A
    Place of Stretch is a Width and Height of Fill, placed as its container aligns it, and a
    Button's Fill Width a Width of Fill. Either bound to come from elsewhere is dropped, as
    neither is a size."""
    fill = {"kind": "static", "value": "fill"}

    def static(b: object, value: object) -> bool:
        return isinstance(b, dict) and b.get("kind") == "static" and b.get("value") == value

    for c in doc.get("components") or []:
        props = c.get("props") if isinstance(c, dict) else None
        if not isinstance(props, dict):
            continue
        if static(props.get("place"), "stretch"):
            del props["place"]
            props["width"], props["height"] = dict(fill), dict(fill)
        stretch = props.pop("stretch", None) if c.get("type") == "button" else None
        if static(stretch, True):
            props["width"] = dict(fill)
    doc["version"] = 3
    return doc


def _version_5(doc: dict[str, Any]) -> dict[str, Any]:
    """Version 5 (F28b): a Layout's components are on its pages, so a Layout's own become its
    first page. Version 4 (F21a) added a widget's outputs and events, which an older one has none
    of, so it changed only the number."""
    if doc.get("type") == "layout":
        doc["pages"] = [{"components": doc.get("components") or []}]
        doc["components"] = []
    doc["version"] = 5
    return doc


def _version_6(doc: dict[str, Any]) -> dict[str, Any]:
    """Version 6 (b82b): templates are told apart. A Page Template with no page size flows, as a
    site's posts and tag pages are drawn in, so it's a Web Template; one with a size stays what a
    Layout's pages are based on, a Document Template, its type id (`page_template`) unchanged."""
    if doc.get("type") == "page_template" and not doc.get("page"):
        doc["type"] = "web_template"
        doc.pop("page", None)
    doc["version"] = 6
    return doc


def _version_7(doc: dict[str, Any]) -> dict[str, Any]:
    """Version 7 (E123): a Page may name the Web Template it's drawn in (`template`) and its own
    components the slots they fill (`slot`). One from before has neither, so it's drawn in its
    site's Page Template, if the site has one, as it was before without: only the number
    changes, so an older JIG, which would drop them, refuses the file."""
    doc["version"] = 7
    return doc


# A component's look (docs/editors/layout-editor/layout.md) whose None meant "as the theme draws
# it" before version 8; since, None is none and the theme's is Theme.
_THEMED = ("padding", "background", "radius", "border", "shadow")


def _version_8(doc: dict[str, Any]) -> dict[str, Any]:
    """Version 8 (E131): a component's Padding, Background, Corners, Border and Shadow left to the
    theme are Theme, and None is none at all, a Card without its card's padding or outline. One
    from before set to None meant the theme's, so it's Theme; a property bound to come from
    elsewhere is left as it is. The layout's own Background and Padding are unchanged: their
    None was always none."""
    pages = [p for p in doc.get("pages") or [] if isinstance(p, dict)]
    for components in [doc.get("components") or [], *(p.get("components") or [] for p in pages)]:
        for c in components:
            props = c.get("props") if isinstance(c, dict) else None
            if not isinstance(props, dict):
                continue
            for key in _THEMED:
                b = props.get(key)
                if not isinstance(b, dict) or b.get("kind", "static") != "static":
                    continue
                if b.get("value") == "none":
                    props[key] = {**b, "value": "theme"}
    doc["version"] = 8
    return doc


def _version_9(doc: dict[str, Any]) -> dict[str, Any]:
    """Version 9: Load File's and Save Text's File is empty by default, where it was `notes.txt`
    and `output.txt`. A data source running one of those nodes with nothing bound to File ran it
    with the old default, so it's bound to that, and reads or writes the file it did, as a
    workflow's version 17 keeps it (`migrate_fields.file_names_kept`)."""
    for s in doc.get("sources") or []:
        old = OLD_FILES.get(s.get("node", "")) if isinstance(s, dict) else None
        if old is None:
            continue
        inputs = s.get("inputs")
        if not isinstance(inputs, dict):
            inputs = s["inputs"] = {}
        inputs.setdefault("file", {"kind": "static", "value": old})
    doc["version"] = 9
    return doc


def upgraded(doc: dict[str, Any]) -> dict[str, Any]:
    """A layout of version 1 to 8, brought up to version 9 in place."""
    if doc["version"] == 1:
        doc = _version_2(doc)
    if doc["version"] == 2:
        doc = _version_3(doc)
    if doc["version"] in (3, 4):
        doc = _version_5(doc)
    if doc["version"] == 5:
        doc = _version_6(doc)
    if doc["version"] == 6:
        doc = _version_7(doc)
    if doc["version"] == 7:
        doc = _version_8(doc)
    return _version_9(doc)
