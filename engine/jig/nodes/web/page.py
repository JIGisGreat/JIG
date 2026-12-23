"""Read Page: a web page's main content as Markdown, with trafilatura."""

import asyncio
import logging
from typing import Any

from trafilatura import bare_extraction, html2txt
from trafilatura.core import determine_returnstring
from trafilatura.settings import Document, Extractor, set_date_params

from ... import web
from ...node import Input, Node, Output, node
from ..common import timeout
from .request import HEADERS, TIMEOUT, URL, secret_header_list

# Their warnings are about pages (a date they can't read, an encoding they guessed wrong), not
# JIG, so they stay out of the activity log.
for name in ("trafilatura", "htmldate", "courlan", "justext"):
    logging.getLogger(name).setLevel(logging.CRITICAL)

# Text given as it is, with no page to read.
TEXT_TYPES = ("text/plain", "text/markdown", "text/x-markdown")
FIELDS: tuple[str, ...] = ("title", "author", "date", "description", "site_name")


def charset(content_type: str) -> str | None:
    for part in content_type.split(";")[1:]:
        name, _, value = part.partition("=")
        if name.strip().lower() == "charset" and value.strip():
            return value.strip().strip("\"'")
    return None


def read(
    page: bytes | str,
    url: str,
    *,
    links: bool = False,
    images: bool = False,
    tables: bool = True,
    comments: bool = False,
) -> dict[str, str]:
    """A page's main content as Markdown, without its menus, sidebars and footers, and what it
    says of itself. With no main content found, the page's whole text."""
    options = Extractor(
        output_format="markdown",
        formatting=True,
        links=links,
        images=images,
        tables=tables,
        comments=comments,
        with_metadata=True,
        url=url,
        # Only a date the page states, when it was first published: searching the whole page
        # finds copyright years and dates of other things.
        date_params=set_date_params(extensive=False),
    )
    doc = bare_extraction(page, options=options)
    out: dict[str, str] = dict.fromkeys(FIELDS, "")
    if not isinstance(doc, Document):
        out["text"] = html2txt(page) or ""
        return out
    # The fields were wanted, not a block of them at the text's top.
    options.with_metadata = False
    out["text"] = determine_returnstring(doc, options) or ""
    out.update(
        title=doc.title or "",
        author=doc.author or "",
        date=doc.date or "",
        description=doc.description or "",
        site_name=doc.sitename or "",
    )
    return out


@node(
    "web.read_page",
    label="Read Page",
    category="Web",
    icon="lucide:newspaper",
    slow=True,
    cache=False,
    search=("scrape", "article", "extract", "markdown", "website", "fetch", "url", "html"),
)
class ReadPage(Node):
    """Read a web page and output its main content as Markdown (headings, lists, tables), without
    its menus, sidebars, ads and footers, with its title, author, date and description. Plain
    text is given as it is; other files are an error. JIG doesn't run the page's scripts, so a
    page drawn by them gives little."""

    url = Input(str, name="URL", description=URL)
    links = Input(
        bool,
        default=False,
        description="Keep links, as [text](address) with the address made whole",
    )
    images = Input(bool, default=False, description="Keep images, as ![text](address)")
    tables = Input(bool, default=True, description="Keep tables, as Markdown tables")
    comments = Input(
        bool, default=False, description="Add readers' comments below the page, when it has them"
    )
    headers = Input("json", default={}, description=HEADERS)
    secret_headers = secret_header_list()
    timeout = timeout("", 30.0, soft_max=300.0, step=1.0, description=TIMEOUT)
    text = Output(str, description="The main content as Markdown")
    title = Output(str)
    author = Output(str, description="Who wrote it, when the page says")
    date = Output(str, description="When it was published, as 2026-10-19, when the page says")
    description = Output(str, description="The page's own summary of itself, when it has one")
    site_name = Output(str, description="The site's name, when the page gives it")
    final_url = Output(
        str, id="url", name="URL", description="Where the page came from, after redirects"
    )

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return [{"kind": "page", "url": web.shown(str(values.get("url") or "").strip())}]

    async def run(
        self,
        url: str,
        links: bool,
        images: bool,
        tables: bool,
        comments: bool,
        headers: Any,
        secret_headers: dict[str, Any],
        timeout: float,
    ) -> dict:
        answer = await web.request(
            "GET",
            url,
            headers=web.headers(headers, secret_headers),
            timeout=timeout,
            robots=True,
            guarded=True,
        )
        typed = answer.headers.get("content-type", "")
        kind = typed.split(";")[0].strip().lower()
        if kind in TEXT_TYPES:
            return {**dict.fromkeys(FIELDS, ""), "text": answer.text, "url": answer.url}
        if kind not in web.PAGE_TYPES and (kind or not answer.body.lstrip()[:1] == b"<"):
            raise web.WebError(
                f"{web.shown(answer.url)} gave {kind or 'a file'}, not a web page: "
                "read it with HTTP Request or save it with Download File"
            )
        # Without a charset, trafilatura finds it in the page.
        page = answer.text if charset(typed) else answer.body
        out = await asyncio.to_thread(
            read, page, answer.url, links=links, images=images, tables=tables, comments=comments
        )
        return {**out, "url": answer.url}
