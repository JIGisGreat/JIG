"""Where a download really is (docs/nodes/web.md#download-file): whether an address names a
file or a page, the link or refresh a download page leads a browser to, which `web.stream`
follows, and what to call the file."""

from __future__ import annotations

import email.message
import html
import mimetypes
import posixpath
import re
from urllib.parse import quote, unquote, urljoin, urlsplit

import httpx2 as httpx

from .files import safe_file_name

# A web page's types, and the extensions of addresses that give pages.
PAGE_TYPES = ("text/html", "application/xhtml+xml")
PAGE_EXTENSIONS = {".html", ".htm", ".xhtml", ".shtml", ".php", ".asp", ".aspx", ".jsp", ".cgi"}
# Downloads Python's table of types may not know, by extension.
FILE_EXTENSIONS = {
    *(".msi", ".exe", ".dmg", ".pkg", ".appimage", ".deb", ".rpm", ".apk", ".iso", ".img"),
    *(".7z", ".rar", ".xz", ".zst", ".bz2", ".gz", ".whl", ".jar", ".blend", ".age"),
}
# The most of a web page read to find the file it links to.
MAX_PAGE = 2 * 1024 * 1024


def content_type(res: httpx.Response) -> str:
    return res.headers.get("content-type", "").split(";")[0].strip().lower()


def last_part(url: httpx.URL | str) -> str:
    """An address's last part, unquoted, a trailing slash ignored: what it names."""
    path = httpx.URL(url).path if isinstance(url, str) else url.path
    return unquote(path.rstrip("/").rsplit("/", 1)[-1])


def names_a_file(name: str) -> bool:
    """Whether an address's last part names a file rather than a page (blender.tar.xz, not
    index.php, about or 5.2)."""
    ext = posixpath.splitext(name)[1].lower()
    # A version (5.2) isn't an extension, whatever the system's table of types says.
    if not re.search("[a-z]", ext) or ext in PAGE_EXTENSIONS:
        return False
    return ext in FILE_EXTENSIONS or mimetypes.guess_type(name, strict=False)[0] is not None


def wanted_file(url: httpx.URL | str) -> str | None:
    """The file an address names, if it names one: its last part (…/blender.tar.xz/), or the
    part before a last "download" (SourceForge's …/files/foo.zip/download)."""
    path = httpx.URL(url).path if isinstance(url, str) else url.path
    parts = [unquote(p) for p in path.rstrip("/").split("/")]
    if parts[-1].lower() == "download" and len(parts) > 1:
        parts.pop()
    return parts[-1] if names_a_file(parts[-1]) else None


def page_link(page: str, base: str, name: str) -> str | None:
    """The address of a link in a web page to the file `name`, the one without a query first.
    Download pages ("your download will start shortly") link to the file itself: in a link, or
    in a script that starts the download, so any quoted address counts, relative ones too."""
    found: list[str] = []
    candidates = re.findall(r"""["']([^"'<>\s]+)["']""", page)
    candidates += re.findall(r"""https?://[^\s"'<>()]+""", page)
    spelt = (name, quote(name))
    for c in candidates:
        if not any(n in c for n in spelt):
            continue
        url = urljoin(base, html.unescape(c).replace("\\/", "/").strip())
        parts = urlsplit(url)
        if parts.scheme in ("http", "https") and unquote(posixpath.basename(parts.path)) == name:
            found.append(url)
    found.sort(key=lambda u: bool(urlsplit(u).query))
    return found[0] if found else None


def refresh_link(page: str, res: httpx.Response) -> str | None:
    """Where a page sends the browser on its own: its Refresh header, or a
    <meta http-equiv="refresh" content="5; url=…">, a relative address made whole."""
    said = [res.headers.get("refresh", "")]
    for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
        if re.search(r"""http-equiv\s*=\s*["']?refresh""", tag, re.I):
            m = re.search(r"""content\s*=\s*(["'])(.*?)\1""", tag, re.I | re.S)
            said.append(m[2] if m else "")
    for content in said:
        m = re.search(r"""^\s*[\d.]*\s*[;,]?\s*(?:url\s*=\s*)?["']?([^"'\s]+)""", content, re.I)
        if m and not re.fullmatch(r"[\d.]+", m[1]):
            return urljoin(str(res.url), html.unescape(m[1]))
    return None


def file_name(res: httpx.Response) -> str:
    """What to call a download: the name the server gives (Content-Disposition), else the
    address's last part, else "download", with an extension for its type when it has none."""
    name = ""
    disposition = res.headers.get("content-disposition")
    if disposition:
        msg = email.message.Message()
        msg["content-disposition"] = disposition
        name = msg.get_filename() or ""
    if not name:
        name = last_part(res.url)
    # Only a name: no folders, nothing hidden, nothing a file system refuses.
    name = safe_file_name(name, "download")
    kind = content_type(res)
    if kind and not posixpath.splitext(name)[1]:
        name += mimetypes.guess_extension(kind) or ""
    return name
