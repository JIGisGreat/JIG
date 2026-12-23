"""Render Layout as placed, its answer and its limits
(docs/editors/layout-editor/running-and-rendering.md#rendering): Items needn't be linked, what the
print page left out from the web comes back as Skipped, and a picture's pixels are capped."""

from __future__ import annotations

import asyncio

import pytest
from helpers import OUT, group, link, make_ops, node, run_root, sock, workflow
from test_rendering import Drawn, page_layout

from jig import default_registry
from jig.compiler import compile_workflow
from jig.operations import Invalid
from jig.operations.rendering import Rendered, RenderOps


def test_render_layout_runs_as_placed_without_items_linked():
    nodes = [node("r", "layouts.render", values={"layout": "layout:x"}), OUT]
    links = [link("r", "path", "out", "p")]
    plan = compile_workflow(
        workflow({"root": group(nodes, links, outputs=[sock("p", "string")])}), default_registry()
    )
    assert [i.message for i in plan.issues if i.severity == "error"] == []


def test_unlinked_items_draw_the_pages_once_and_skipped_is_answered(tmp_path, monkeypatch):
    asked: list = []

    async def render(self, layout, path, values, format, items, scale, **kw):
        asked.append(items)
        return Rendered([self.path("a.pdf")], ["https://pictures.example/a.png"])

    monkeypatch.setattr(RenderOps, "render_layout", render)
    nodes = [node("r", "layouts.render", values={"layout": "layout:x"})]
    links = [link("r", "skipped", "out", "s")]
    out, _ = run_root(nodes, links, [sock("s", "json")], tmp_path)
    assert asked == [None]
    assert out["s"] == ["https://pictures.example/a.png"]


def test_what_the_print_page_left_out_is_answered_once_each(tmp_path):
    ops = make_ops(tmp_path)
    key = page_layout(ops)

    class Skipping(Drawn):
        async def draw(self, page, format):
            page.skipped = [
                "https://a.example/1.png",
                "https://b.example/v.mp4",
                "https://a.example/1.png",
            ]
            return await super().draw(page, format)

    ops.renderer = Skipping()
    done = asyncio.run(ops.render_layout(key, "a.pdf"))
    assert done.skipped == ["https://a.example/1.png", "https://b.example/v.mp4"]


def test_a_pictures_pixels_are_capped(tmp_path):
    ops = make_ops(tmp_path)
    key = ops.create_layout({"type": "layout", "name": "Big", "page": {"w": 20000, "h": 20000}})[
        "key"
    ]
    ops.renderer = Drawn()
    with pytest.raises(Invalid, match="million pixels"):
        asyncio.run(ops.render_layout(key, "big.png", scale=4))
    # The largest page at scale 1 is still drawn, and a PDF has no pixels to cap.
    asyncio.run(ops.render_layout(key, "big.png", scale=1))
    asyncio.run(ops.render_layout(key, "big.pdf", scale=4))
    assert len(ops.renderer.asked) == 2
