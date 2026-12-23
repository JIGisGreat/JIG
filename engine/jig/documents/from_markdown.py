"""Markdown parsed into blocks to write (docs/nodes/documents/word-documents.md#writing-documents),
by markdown-it-py as GitHub has it: tables, strikethrough and task boxes, front matter set aside
(its `title` kept). HTML in the Markdown is read as an HTML page is (`from_html`), a line break
(`<br>`) in a paragraph or a cell too; other inline tags keep their text."""

from __future__ import annotations

import re
from dataclasses import replace

import yaml
from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.front_matter import front_matter_plugin
from mdit_py_plugins.tasklists import tasklists_plugin

from .from_html import read_html
from .markdown import BREAK, Block, Code, Heading, List, Para, Quote, Rule, Span, Table

_PARSER = (
    MarkdownIt("gfm-like", {"linkify": False, "typographer": False})
    .use(front_matter_plugin)
    .use(tasklists_plugin)
)
_BR = re.compile(r"^<br\s*/?>$", re.I)
_CLOSES = ("list_item_close", "bullet_list_close", "ordered_list_close", "blockquote_close")
_MARKS = {"strong": "bold", "em": "italic", "s": "strike"}


def parse_markdown(text: str) -> tuple[str, list[Block]]:
    """Markdown's title (its front matter's) and its blocks."""
    tokens = _PARSER.parse(text)
    title = ""
    # Each open container: its block list, and the list or quote it is (None for the root).
    stack: list[tuple[list[Block], List | Quote | None]] = [([], None)]
    table: list[list[list[Span]]] | None = None
    heading = 0
    for token in tokens:
        out = stack[-1][0]
        kind = token.type
        if kind == "front_matter":
            title = _front_title(token.content)
        elif kind == "heading_open":
            heading = int(token.tag[1:])
        elif kind == "inline":
            spans = spans_of(token.children or [])
            if table is not None:
                table[-1].append(spans)
            elif heading:
                out.append(Heading(heading, spans))
                heading = 0
            else:
                out.append(Para(spans))
        elif kind in ("bullet_list_open", "ordered_list_open"):
            made = List(kind == "ordered_list_open", start=int(token.attrs.get("start", 1) or 1))
            out.append(made)
            stack.append(([], made))
        elif kind == "list_item_open":
            items = stack[-1][1]
            if isinstance(items, List):
                items.items.append([])
                stack.append((items.items[-1], None))
        elif kind in _CLOSES:
            stack.pop()
        elif kind == "blockquote_open":
            made = Quote([])
            out.append(made)
            stack.append((made.blocks, made))
        elif kind in ("fence", "code_block"):
            out.append(Code(token.content, token.info.strip().split(" ")[0]))
        elif kind == "hr":
            out.append(Rule())
        elif kind == "table_open":
            table = []
        elif kind == "tr_open" and table is not None:
            table.append([])
        elif kind == "table_close" and table is not None:
            out.append(Table(table))
            table = None
        elif kind == "html_block":
            out.extend(read_html(token.content.encode(), lambda src, alt: None)[1])
    return title, stack[0][0]


def _front_title(text: str) -> str:
    try:
        found = yaml.safe_load(text)
    except yaml.YAMLError:
        return ""
    title = found.get("title") if isinstance(found, dict) else None
    return " ".join(str(title).split()) if title else ""


def spans_of(children: list[Token]) -> list[Span]:
    """An inline token's children as spans, marks and links carried from their open to close."""
    spans: list[Span] = []
    on: dict[str, bool] = {"bold": False, "italic": False, "strike": False}
    links: list[str] = []

    def add(**fields: object) -> None:
        spans.append(Span(**on, link=links[-1] if links else "", **fields))  # type: ignore[arg-type]

    for child in children:
        kind = child.type
        if kind == "text":
            add(text=child.content)
        elif kind == "softbreak":
            add(text=" ")
        elif kind == "hardbreak":
            spans.append(Span(raw=BREAK))
        elif kind == "code_inline":
            add(text=child.content, code=True)
        elif kind.endswith("_open") and kind[:-5] in _MARKS:
            on[_MARKS[kind[:-5]]] = True
        elif kind.endswith("_close") and kind[:-6] in _MARKS:
            on[_MARKS[kind[:-6]]] = False
        elif kind == "link_open":
            links.append(str(child.attrs.get("href", "")))
        elif kind == "link_close" and links:
            links.pop()
        elif kind == "image":
            add(text=child.content, image=str(child.attrs.get("src", "")))
        elif kind == "html_inline":
            if _BR.match(child.content.strip()):
                spans.append(Span(raw=BREAK))
            elif "task-list-item-checkbox" in child.content:
                add(text="☑ " if "checked" in child.content else "☐ ")
    return [replace(s, link="") if s.raw else s for s in spans]
