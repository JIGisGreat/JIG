"""Read Page (docs/nodes/web.md), with the network replaced by a mock transport."""

import httpx2 as httpx
import pytest
from helpers import link, node, sock
from test_files import run_root
from test_web import web_server  # noqa: F401  (fixtures)

from jig.access import FROM_NODE
from jig.executor import NodeError

ARTICLE = """<html lang="en"><head><title>Cats | Pet Site</title>
<meta name="author" content="Ann Smith"><meta name="description" content="All about cats">
<meta property="og:site_name" content="Pet Site">
<meta property="article:published_time" content="2025-03-04"></head>
<body><nav><a href="/">Home</a> <a href="/about">About us</a></nav>
<article><h1>Cats</h1>
<p>Cats are small <a href="/fur">furry</a> animals that people <b>keep</b> as pets all over the
world, and have for thousands of years.</p><h2>Food</h2>
<p>They eat fish, and many other things that people put in front of them every day.</p>
<p>Most sleep for twelve to sixteen hours a day, more as kittens and when they grow old.</p>
<p>A cat's whiskers are as wide as its body, so it can tell whether it fits through a gap.</p>
<ul><li>Fish</li><li>Chicken</li></ul>
<table><tr><th>Breed</th><th>Weight</th></tr><tr><td>Siamese</td><td>4 kg</td></tr></table>
<img src="/cat.png" alt="A cat"></article>
<footer>Copyright Pet Site, all rights reserved</footer></body></html>"""


PAGE_OUTPUTS = ("text", "title", "author", "date", "description", "site_name", "url")


def read_page(tmp_path, values, items=()):
    n = node("p", "web.read_page", values=dict(values))
    if items:
        n["items"] = {
            "secret_headers": [{"id": i, "name": name, "type": "string"} for i, name, _ in items]
        }
        n["values"].update({i: v for i, _, v in items})
    out, _ = run_root(
        [n],
        [link("p", o, "out", o) for o in PAGE_OUTPUTS],
        [sock(o, "string") for o in PAGE_OUTPUTS],
        tmp_path,
    )
    return out


def test_a_page_is_read_as_its_main_content_in_markdown(tmp_path, server):
    server.routes["/cats"] = lambda r: httpx.Response(
        200, text=ARTICLE, headers={"content-type": "text/html; charset=utf-8"}
    )
    server.routes["/old"] = lambda r: httpx.Response(301, headers={"location": "/cats"})
    out = read_page(
        tmp_path, {"url": "pets.example.com/old"}, items=[("it1", "Authorization", "Bearer s3cret")]
    )
    text = out["text"]
    assert text.startswith("# Cats\n\nCats are small furry animals that people **keep**")
    assert "## Food" in text and "- Fish\n- Chicken" in text and "| Siamese | 4 kg |" in text
    # No menus or footers; links and images only when asked for.
    assert "About us" not in text and "Copyright" not in text
    assert "](" not in text
    assert out["title"] == "Cats" and out["author"] == "Ann Smith" and out["date"] == "2025-03-04"
    assert out["description"] == "All about cats" and out["site_name"] == "Pet Site"
    assert out["url"] == "https://pets.example.com/cats"
    sent = server.seen[-1]
    assert sent.headers["authorization"] == "Bearer s3cret" and sent.headers[FROM_NODE] == "1"

    out = read_page(
        tmp_path, {"url": "https://pets.example.com/cats", "links": True, "images": True}
    )
    assert "[furry](https://pets.example.com/fur)" in out["text"]
    assert "![A cat](https://pets.example.com/cat.png)" in out["text"]
    out = read_page(tmp_path, {"url": "https://pets.example.com/cats", "tables": False})
    assert "Siamese" not in out["text"]


def test_a_page_is_read_in_its_own_encoding_and_text_as_it_is(tmp_path, server):
    page = ARTICLE.replace("<head>", '<head><meta charset="windows-1252">').replace(
        "Food", "Café food"
    )
    server.routes["/cp"] = lambda r: httpx.Response(
        200, content=page.encode("cp1252"), headers={"content-type": "text/html"}
    )
    server.routes["/latin"] = lambda r: httpx.Response(
        200,
        content=ARTICLE.replace("Food", "Café food").encode("latin-1"),
        headers={"content-type": "text/html; charset=ISO-8859-1"},
    )
    assert "## Café food" in read_page(tmp_path, {"url": "https://x/cp"})["text"]
    assert "## Café food" in read_page(tmp_path, {"url": "https://x/latin"})["text"]

    server.routes["/notes.md"] = lambda r: httpx.Response(
        200, text="# Notes\n\n<b>as it is</b>", headers={"content-type": "text/markdown"}
    )
    out = read_page(tmp_path, {"url": "https://x/notes.md"})
    assert out["text"] == "# Notes\n\n<b>as it is</b>" and out["title"] == ""

    # A page that's nearly empty still gives what it has.
    server.routes["/short"] = lambda r: httpx.Response(
        200,
        text="<html><body><p>Back soon.</p></body></html>",
        headers={"content-type": "text/html"},
    )
    assert read_page(tmp_path, {"url": "https://x/short"})["text"] == "Back soon."


def test_what_isnt_a_page_is_said(tmp_path, server):
    server.routes["/a.pdf"] = lambda r: httpx.Response(
        200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"}
    )
    with pytest.raises(NodeError, match=r"https://x/a.pdf gave application/pdf, not a web page"):
        read_page(tmp_path, {"url": "https://x/a.pdf"})
    with pytest.raises(NodeError, match="answered 404 Not Found"):
        read_page(tmp_path, {"url": "https://x/gone"})
