"""Rendering layouts (docs/editors/layout-editor/running-and-rendering.md#rendering): a layout's
pages drawn by headless Chromium from the editor's print page, to a PDF or a PNG per page, for
Render Layout and `POST /api/layouts/{id}/render`."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import files, rendering
from ..account.gate import COOKIE_PREFIX
from .base import Cause, Invalid, NotFound, OperationsBase, Unavailable

FORMATS = ("pdf", "png")
EXTENSIONS = {"pdf": ".pdf", "png": ".png"}
# The scales a picture may be drawn at, as a screen's pixel ratio.
MIN_SCALE, MAX_SCALE = 0.25, 4.0
# The most pixels a page's picture may have: the largest page (20,000 by 20,000) at scale 1.
MAX_PIXELS = 400_000_000


@dataclass
class Rendered:
    """What a render wrote, in page order, and the addresses of what it left out: pictures,
    videos, sound and maps from the web, which a rendered page draws as empty frames."""

    paths: list[Path]
    skipped: list[str] = field(default_factory=list)


class RenderOps(OperationsBase):
    # Where the print page is opened (`app.py` sets it): the engine's own address, or the dev
    # server's while developing; and the port whose session cookie lets it in.
    print_base: str = "http://127.0.0.1:8730"
    print_port: int = 8730

    def print_job(self, token: str) -> dict[str, Any]:
        """What the print page draws, for the pass it was opened with; a NotFound for none."""
        found = self.passes.find(token)
        if found is None:
            raise NotFound("This page is opened by Render Layout, with a pass of its own")
        return found.job

    async def render_layout(
        self,
        layout: str,
        path: str | Path,
        values: Any = None,
        format: str = "",
        items: Any = None,
        scale: float = 2.0,
        cause: Cause | None = None,
        if_exists: str = "error",
        padding: int = 3,
        delimiter: str = ".",
    ) -> Rendered:
        """A layout's pages drawn at their size by Chromium as the editor draws them, its
        parameters given `values` and its data sources run (`layout_filling.py`): one PDF at
        `path`, or a PNG of each page, at `scale`, named for it and numbered when there's more
        than one. With `items`, a mail merge: the pages once for each, each item setting the
        parameters it names. `format` is the file's extension's when empty. The files
        written, and what from the web was left out."""
        w = self._layout(layout)
        if w.page is None:
            raise Invalid(
                "“{name}” has no page size: only a layout of fixed-size pages is rendered",
                name=w.name,
            )
        if w.type == "layout" and not w.pages:
            raise Invalid("“{name}” has no pages", name=w.name)
        if not str(path or "").strip():
            raise Invalid("No file to write was given")
        dest = self.path(path)
        format = (format or dest.suffix.lstrip(".")).lower()
        if format not in FORMATS:
            raise Invalid("Format is pdf or png, not {format}", format=repr(format))
        if dest.suffix.lower() != EXTENSIONS[format]:
            # A rendering's own extension replaced (`layout.pdf` as PNG is `layout.png`), as
            # Save Image's is, and added to anything else (`report.v2` is `report.v2.pdf`).
            known = dest.suffix.lower() in EXTENSIONS.values()
            dest = dest.with_name((dest.stem if known else dest.name) + EXTENSIONS[format])
        if not MIN_SCALE <= scale <= MAX_SCALE:
            raise Invalid(
                "Scale is from {min} to {max}, not {scale}",
                min=MIN_SCALE,
                max=MAX_SCALE,
                scale=scale,
            )
        pixels = round(w.page.w * scale) * round(w.page.h * scale)
        if format == "png" and pixels > MAX_PIXELS:
            raise Invalid(
                "A page's picture would have {n} million pixels, past the {max} million a "
                "picture may have: lower Scale",
                n=f"{pixels / 1e6:,.0f}",
                max=f"{MAX_PIXELS / 1e6:,.0f}",
            )
        if format == "pdf":
            # One file, so If Exists is known before it's drawn.
            with self._fs():
                self._replacing(dest, False, if_exists, padding, delimiter)
        job = {"layout": w.key, "copies": await self._filled(w, values, items, cause)}
        token = self.passes.make(job)
        page = rendering.Page(
            f"{self.print_base}/print",
            (f"{COOKIE_PREFIX}{self.print_port}", token),
            w.page.w,
            w.page.h,
            scale,
        )
        try:
            drawn = await self.renderer.draw(page, format)  # type: ignore[arg-type]
        except rendering.RenderError as e:
            raise Unavailable(str(e)) from e
        finally:
            self.passes.end(token)
        written = await self._rendered(dest, drawn, w.name, cause, if_exists, padding, delimiter)
        return Rendered(written, list(dict.fromkeys(page.skipped)))

    async def draw_charts(self, charts: list[Any], width: float, height: float) -> list[bytes]:
        """Charts (ECharts options) drawn by Chromium as the window draws them, each an SVG
        `width` by `height` CSS pixels, empty for one it couldn't draw; all empty when Chromium
        isn't installed or couldn't draw at all (logged), for Make PDF to write their code
        instead (docs/graph/charts.md#in-a-pdf)."""
        if not charts or self.chromium.executable() is None:
            return [b"" for _ in charts]
        token = self.passes.make({"charts": charts, "width": width, "height": height})
        page = rendering.Page(
            f"{self.print_base}/print", (f"{COOKIE_PREFIX}{self.print_port}", token), width, height
        )
        try:
            drawn = await self.renderer.draw(page, "svg")
        except rendering.RenderError as e:
            self.log.warning(f"Couldn't draw charts, so they're written as code: {e}", source="jig")
            drawn = []
        finally:
            self.passes.end(token)
        return [*drawn, *(b"" for _ in range(len(charts) - len(drawn)))][: len(charts)]

    async def _rendered(
        self,
        dest: Path,
        drawn: list[bytes],
        name: str,
        cause: Cause | None,
        if_exists: str,
        padding: int,
        delimiter: str,
    ) -> list[Path]:
        """What was drawn written: one file at `dest`, or several beside it numbered from 1."""
        width = len(str(len(drawn)))

        def numbered(i: int) -> Path:
            return dest.with_name(f"{dest.stem} {i:0{width}d}{dest.suffix}")

        named = [dest] if len(drawn) == 1 else [numbered(i + 1) for i in range(len(drawn))]
        with self._fs():
            targets = [self._replacing(d, False, if_exists, padding, delimiter) for d in named]
            self._keep_out(cause, *(t for t, _ in targets))
            made = self._made(targets[0][0])
            for (target, overwrite), data in zip(targets, drawn, strict=True):
                await asyncio.to_thread(files.write_bytes, target, data, overwrite)
        written = [t for t, _ in targets]
        what = str(written[0]) if len(written) == 1 else f"{len(written)} pictures in {dest.parent}"
        self._files_changed(f"Rendered {name} to {what}", cause, *written, made=made)
        return written
