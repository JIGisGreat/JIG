"""Web Search (docs/nodes/web.md#search-providers): SearXNG, Tavily and DuckDuckGo's page, with
the network replaced by a mock transport."""

import json
from urllib.parse import parse_qs

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from helpers import link, make_ops, node, sock
from test_files import SETTINGS, run_root
from test_web import web_server  # noqa: F401  (fixtures)

from jig.access import FROM_NODE
from jig.app import create_app
from jig.executor import NodeError
from jig.paths import Paths
from jig.settings import Settings


def search_page(results, nxt=None, ad=False):
    """A page of DuckDuckGo's HTML results: (title, href, snippet) each, an ad first with `ad`,
    and a Next form of `nxt`'s fields."""
    rows = [
        f'''<div class="result results_links web-result {"result--ad" if ad and i == 0 else ""}">
        <h2 class="result__title"><a class="result__a" href="{href}">{title}</a></h2>
        <a class="result__snippet" href="{href}">{snippet}</a></div>'''
        for i, (title, href, snippet) in enumerate(results)
    ]
    form = ""
    if nxt is not None:
        fields = "".join(f'<input type="hidden" name="{k}" value="{v}" />' for k, v in nxt.items())
        form = f"""<div class="nav-link"><form action="/html/" method="post">
        <input type="submit" class="btn" value="Next" />{fields}</form></div>"""
    page = f'<html><body><div id="links" class="results">{"".join(rows)}{form}</div></body></html>'
    return httpx.Response(200, text=page, headers={"content-type": "text/html; charset=UTF-8"})


def web_search(tmp_path, values, settings=None):
    out, _ = run_root(
        [node("s", "web.search", values=dict(values))],
        [link("s", "results", "out", "results")],
        [sock("results", "json")],
        tmp_path,
        ops=make_ops(tmp_path, settings or SETTINGS),
    )
    return out["results"]


DUCKDUCKGO = Settings.from_env({"JIG_SEARCH_PROVIDER": "duckduckgo"})


def test_a_search_with_duckduckgo_chosen_reads_its_results_page_by_page(tmp_path, server):
    def results(r):
        form = {k: v[0] for k, v in parse_qs(r.content.decode()).items()}
        if form.get("s") == "10":
            return search_page(
                [
                    ("Two &amp; more", "https://b.example/2", "again"),
                    ("Cats", "https://a.example/cats", "repeated"),
                    ("Three", "https://c.example/3", ""),
                ]
            )
        return search_page(
            [
                ("Ad", "https://ads.example/buy", "buy now"),
                ("Cats", "https://a.example/cats", "All <b>about</b>\n   cats"),
                (
                    "Dogs",
                    "//duckduckgo.com/l/?uddg=https%3A%2F%2Fd.example%2Fdogs%3Fa%3D1&rut=x",
                    "",
                ),
            ],
            nxt={"q": form["q"], "s": "10", "vqd": "4-1", "kl": form["kl"]},
            ad=True,
        )

    server.routes["/html/"] = results
    got = web_search(
        tmp_path,
        {
            "query": "  cats   and dogs ",
            "max_results": 4,
            "time_range": "week",
            "language": "en-CA",
        },
        DUCKDUCKGO,
    )
    assert got == [
        {"title": "Cats", "url": "https://a.example/cats", "snippet": "All about cats"},
        {"title": "Dogs", "url": "https://d.example/dogs?a=1", "snippet": ""},
        {"title": "Two & more", "url": "https://b.example/2", "snippet": "again"},
        {"title": "Three", "url": "https://c.example/3", "snippet": ""},
    ]
    first, second = (parse_qs(r.content.decode()) for r in server.seen)
    assert server.seen[0].method == "POST" and server.seen[0].url.host == "html.duckduckgo.com"
    assert first == {"q": ["cats and dogs"], "kl": ["ca-en"], "kp": ["-1"], "df": ["w"]}
    assert second == {"q": ["cats and dogs"], "s": ["10"], "vqd": ["4-1"], "kl": ["ca-en"]}
    assert server.seen[0].headers[FROM_NODE] == "1"
    # Enough on the first page asks for no second; a language alone is no region.
    server.seen.clear()
    got = web_search(
        tmp_path,
        {"query": "cats", "max_results": 1, "language": "fr", "safe_search": "off"},
        DUCKDUCKGO,
    )
    assert [r["title"] for r in got] == ["Cats"] and len(server.seen) == 1
    assert parse_qs(server.seen[0].content.decode())["kl"] == ["wt-wt"]
    assert parse_qs(server.seen[0].content.decode())["kp"] == ["-2"]


def test_duckduckgo_refusing_is_said_once_and_not_worked_around(tmp_path, server):
    server.routes["/html/"] = lambda r: httpx.Response(
        202, text="<html><body><form id='challenge-form'>anomaly</form></body></html>"
    )
    with pytest.raises(NodeError, match="DuckDuckGo refused the search or its page changed"):
        web_search(tmp_path, {"query": "cats"}, DUCKDUCKGO)
    assert len(server.seen) == 1
    # A page without its results, as when it changes, is the same.
    server.routes["/html/"] = lambda r: httpx.Response(200, text="<html><body>new</body></html>")
    with pytest.raises(NodeError, match="its page changed: JIG reads the page it makes"):
        web_search(tmp_path, {"query": "cats"}, DUCKDUCKGO)
    with pytest.raises(NodeError, match="isn't a language"):
        web_search(tmp_path, {"query": "cats", "language": "English"}, DUCKDUCKGO)
    with pytest.raises(NodeError, match="Query is empty"):
        web_search(tmp_path, {"query": "  "}, DUCKDUCKGO)


def test_a_search_without_a_provider_says_how_to_set_one_up(tmp_path, server):
    for env, said in (
        ({}, "No search provider is set up: choose one in Preferences › AI › Agents › Web "),
        ({"JIG_SEARCH_PROVIDER": "tavily"}, "set to Tavily but has no API key"),
        ({"JIG_SEARCH_PROVIDER": "searxng"}, "set to SearXNG but has no server"),
        ({"JIG_SEARCH_PROVIDER": "google"}, "is searxng, tavily or duckduckgo, not 'google'"),
    ):
        with pytest.raises(NodeError, match=said):
            web_search(tmp_path, {"query": "cats"}, Settings.from_env(env))
    # Nothing is asked of anyone, DuckDuckGo least of all.
    assert server.seen == []


TAVILY = Settings.from_env({"JIG_TAVILY_API_KEY": "tvly-secret"})


def test_a_search_goes_to_tavily_with_the_users_key(tmp_path, server):
    server.routes["/search"] = lambda r: httpx.Response(
        200,
        json={
            "query": "cats",
            "results": [
                {
                    "title": "Cats",
                    "url": "https://a.example/cats",
                    "content": "All about\n cats",
                    "score": 0.9,
                    "published_date": "Mon, 12 Oct 2026 09:00:00 GMT",
                },
                {"title": "Dogs", "url": "https://d.example/dogs", "content": "", "score": 0.5},
                {"title": "Not a page", "url": "ftp://x", "content": ""},
            ],
            "response_time": 0.8,
        },
    )
    got = web_search(
        tmp_path,
        {"query": "cats", "max_results": 50, "time_range": "week", "language": "fr-CA"},
        TAVILY,
    )
    assert got == [
        {
            "title": "Cats",
            "url": "https://a.example/cats",
            "snippet": "All about cats",
            "date": "Mon, 12 Oct 2026 09:00:00 GMT",
        },
        {"title": "Dogs", "url": "https://d.example/dogs", "snippet": ""},
    ]
    (sent,) = server.seen
    assert sent.method == "POST" and str(sent.url) == "https://api.tavily.com/search"
    assert sent.headers["authorization"] == "Bearer tvly-secret"
    assert sent.headers[FROM_NODE] == "1"
    assert json.loads(sent.content) == {
        "query": "cats",
        "max_results": 20,
        "search_depth": "basic",
        "topic": "general",
        "include_published_date": True,
        "safe_search": True,
        "time_range": "week",
        "language": "fr",
    }
    # Chosen, it wins over a SearXNG server set too; Safe Search off is off.
    server.seen.clear()
    both = {"JIG_SEARXNG_URL": "http://searx.lan", "JIG_TAVILY_API_KEY": "k"}
    web_search(
        tmp_path,
        {"query": "cats", "safe_search": "off"},
        Settings.from_env({**both, "JIG_SEARCH_PROVIDER": "Tavily"}),
    )
    assert server.seen[0].url.host == "api.tavily.com"
    assert json.loads(server.seen[0].content)["safe_search"] is False
    # Unchosen, a SearXNG server set goes first, as before.
    server.seen.clear()
    web_search(tmp_path, {"query": "cats"}, Settings.from_env(both))
    assert server.seen[0].url.host == "searx.lan"


def test_what_tavily_refuses_is_said_plainly(tmp_path, server):
    def refused(status, detail):
        return httpx.Response(status, json={"detail": {"error": detail}})

    answers = iter(
        [
            refused(401, "Unauthorized: missing or invalid API key."),
            refused(429, "Rate limit"),
            refused(432, "This request exceeds your plan's set usage limit."),
            refused(433, "PayGo limit"),
            refused(400, "Invalid topic."),
            httpx.Response(200, text="<html>a proxy</html>", headers={"content-type": "text/html"}),
        ]
    )
    server.routes["/search"] = lambda r: next(answers)
    for said in (
        "Tavily refused the API key: check JIG_TAVILY_API_KEY in Preferences › AI",
        "Tavily is limiting requests: wait a while",
        "The Tavily key's credits or its plan's limit are used up",
        "Tavily's pay-as-you-go limit is reached",
        "Tavily answered 400 Bad Request: Invalid topic.",
        "Tavily didn't answer as its API does",
    ):
        with pytest.raises(NodeError, match=said) as e:
            web_search(tmp_path, {"query": "cats"}, TAVILY)
        assert "tvly-secret" not in str(e.value)
    assert len(server.seen) == 6


SEARXNG = Settings.from_env({"JIG_SEARXNG_URL": "http://searx.lan:8080/search?q=<query>"})


def test_a_search_goes_to_the_searxng_server_set_in_preferences(tmp_path, server):
    def results(r):
        page = int(r.url.params["pageno"])
        found = {
            1: [
                {
                    "title": "Cats",
                    "url": "https://a.example/cats",
                    "content": "All about cats",
                    "publishedDate": "2026-10-18T09:00:00",
                },
                {"title": "Not a page", "url": "magnet:?xt=1", "content": ""},
                {"title": "Dogs", "url": "https://d.example/dogs", "content": None},
            ],
            2: [{"title": "Cats", "url": "https://a.example/cats"}, {"url": "https://e.example/"}],
        }.get(page, [])
        return httpx.Response(200, json={"query": "cats", "results": found})

    server.routes["/search"] = results
    got = web_search(
        tmp_path,
        {"query": "cats", "time_range": "day", "language": "en-gb", "safe_search": "strict"},
        SEARXNG,
    )
    assert got == [
        {
            "title": "Cats",
            "url": "https://a.example/cats",
            "snippet": "All about cats",
            "date": "2026-10-18T09:00:00",
        },
        {"title": "Dogs", "url": "https://d.example/dogs", "snippet": ""},
        {"title": "https://e.example/", "url": "https://e.example/", "snippet": ""},
    ]
    sent = server.seen[0].url
    assert (sent.host, sent.port, sent.path) == ("searx.lan", 8080, "/search")
    assert dict(sent.params) == {
        "q": "cats",
        "format": "json",
        "safesearch": "2",
        "time_range": "day",
        "language": "en-GB",
        "pageno": "1",
    }
    assert [int(r.url.params["pageno"]) for r in server.seen] == [1, 2, 3]


def test_what_a_searxng_server_cant_do_is_said(tmp_path, server):
    answers = iter(
        [
            httpx.Response(403, text="Forbidden"),
            httpx.Response(429, text="Too Many Requests"),
            httpx.Response(
                200, text="<html>a router</html>", headers={"content-type": "text/html"}
            ),
            httpx.Response(
                200, json={"results": [], "unresponsive_engines": [["google", "timeout"]]}
            ),
        ]
    )
    server.routes["/search"] = lambda r: next(answers)
    for said in (
        "doesn't answer in JSON: add json to search › formats",
        "is limiting requests: turn off its limiter",
        "didn't answer as SearXNG does",
        r"SearXNG's search engines didn't answer \(google\)",
    ):
        with pytest.raises(NodeError, match=said):
            web_search(tmp_path, {"query": "cats"}, SEARXNG)


def test_preferences_tests_a_search_through_the_endpoint(tmp_path, server):
    server.routes["/search"] = lambda r: httpx.Response(
        200, json={"results": [{"title": "Cats", "url": "https://a.example/cats"}]}
    )
    env = {"JIG_SEARXNG_URL": "http://searx.lan"}
    app = create_app(
        static_dir=tmp_path, paths=Paths.under(tmp_path), environ=env, log_stderr=False
    )
    with TestClient(app) as c:
        r = c.get("/api/web/search", params={"q": "cats", "count": 3})
        assert r.status_code == 200
        assert r.json() == {
            "results": [{"title": "Cats", "url": "https://a.example/cats", "snippet": ""}],
            "service": "SearXNG",
        }
        r = c.get("/api/web/search", params={"q": "cats", "time_range": "fortnight"})
        assert r.status_code == 400 and "Time Range is one of" in r.json()["detail"]
