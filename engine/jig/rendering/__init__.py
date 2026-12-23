"""Drawing layouts to PDFs and pictures
(docs/editors/layout-editor/running-and-rendering.md#rendering): Chromium as a runtime installed
from Preferences (`chromium.py`), driven headless over the DevTools protocol (`cdp.py`,
`browser.py`) to the editor's print page (read by `print_page.py`), which a one-time pass lets in
(`passes.py`). The operation is `operations/rendering.py`'s Render Layout."""

from .browser import DRAWS, Browser, Format, Page, Renderer, RenderError
from .cdp import CDPError
from .chromium import NAME, Chromium
from .passes import Pass, Passes, print_address

__all__ = [
    "DRAWS",
    "NAME",
    "Browser",
    "CDPError",
    "Chromium",
    "Format",
    "Page",
    "Pass",
    "Passes",
    "RenderError",
    "Renderer",
    "print_address",
]
