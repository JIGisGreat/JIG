"""A site's own files for search engines
(docs/library/sites/publishing-basics.md#sitemap-and-robots): `sitemap.xml`, every page a search
engine may list, by its whole address, with its versions in the site's other languages
(docs/library/sites/languages.md#published-in-each-language), and `robots.txt`, which lets them in
and names the sitemap."""

from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

from .language_links import Versions
from .store import Published, Site

SITEMAP_FILE = "sitemap.xml"
ROBOTS_FILE = "robots.txt"


def listed(p: Published) -> bool:
    """Whether a search engine is told of a page: not an unlisted one."""
    return not p.unlisted


def sitemap(s: Site, vs: Versions | None = None) -> str | None:
    """The site's sitemap, its public pages by whole address with when each was published, and
    a page with versions in other languages each of them by `hreflang` (`vs`, where the pages
    are); none without the site's address, which a sitemap needs, or with no page to list."""
    top = s.address.rstrip("/")
    pages = [p for p in s.pages if listed(p)]
    if not top or not pages:
        return None
    vs = (vs or Versions(s)) if s.languages else None
    xhtml = ' xmlns:xhtml="http://www.w3.org/1999/xhtml"' if vs is not None else ""
    out = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"{xhtml}>',
    ]
    for p in pages:
        out.append(f"<url><loc>{escape(top + p.address)}</loc>")
        for tag, at in (vs.alternates(p) if vs is not None else {}).items():
            href = quoteattr(top + at)
            out.append(f'<xhtml:link rel="alternate" hreflang={quoteattr(tag)} href={href}/>')
        if p.published:
            out.append(f"<lastmod>{escape(p.published[:10])}</lastmod>")
        out.append("</url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def robots(s: Site) -> str | None:
    """The site's `robots.txt`: every page open to search engines (an unlisted one asks not to
    be indexed in its own head), and the sitemap, with the site's address; none for a site with
    no page."""
    if not s.pages:
        return None
    out = "User-agent: *\nAllow: /\n"
    if s.address:
        out += f"\nSitemap: {s.address.rstrip('/')}/{SITEMAP_FILE}\n"
    return out
