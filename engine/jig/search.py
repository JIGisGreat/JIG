"""Web search for Web Search and Preferences (docs/nodes/web.md#search-providers), through the
provider the user sets up (`JIG_SEARCH_PROVIDER`): a SearXNG server's JSON API
(`JIG_SEARXNG_URL`), Tavily's API with a key of the user's own (`JIG_TAVILY_API_KEY`), or, only
when picked, DuckDuckGo's results page, made for people and read as it is. Unchosen, it's
SearXNG when its address is set, else Tavily when its key is, else none, which is an error
saying how to set one up. All go through `web.py`, so errors are `WebError`s in words,
`Invalid` for what was asked.

A result is {title, url, snippet}, with a date when the service gives one, best first."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qs, urlsplit, urlunsplit

from lxml import html as lxml_html

from . import web

TIME_RANGES = [
    ("any", "Any Time"),
    ("day", "Past Day"),
    ("week", "Past Week"),
    ("month", "Past Month"),
    ("year", "Past Year"),
]
SAFE_SEARCH = [("off", "Off"), ("moderate", "Moderate"), ("strict", "Strict")]
MAX_RESULTS = 50
# The most pages asked for to make up the results: DuckDuckGo gives 10 a page and SearXNG
# about as many, so 50 results are 5 pages, and one more makes up for repeats.
MAX_PAGES = 6

DUCKDUCKGO = "https://html.duckduckgo.com/html/"
TAVILY = "https://api.tavily.com/search"
# The most results Tavily gives for one search; it has no pages.
TAVILY_MOST = 20
# The providers by `JIG_SEARCH_PROVIDER`'s value, as messages name them.
PROVIDERS = {"searxng": "SearXNG", "tavily": "Tavily", "duckduckgo": "DuckDuckGo"}
WHERE = "Preferences › AI › Agents › Web Search"
LANGUAGE = re.compile(r"^([a-z]{2,3})(?:[-_]([a-z]{2}))?$", re.I)


class Invalid(web.WebError):
    """What was asked for can't be searched: the query or another input is wrong."""


def searxng_address(value: str | None) -> str:
    """A SearXNG server's address as Preferences takes it: its home page, or its search page
    with a query (Open WebUI's `…/search?q=<query>`), without what follows."""
    value = (value or "").strip()
    if not value:
        return ""
    parts = urlsplit(web.address(value))
    path = re.sub(r"/search/?$", "", parts.path.rstrip("/"))
    return urlunsplit((parts.scheme, parts.netloc, path, "", ""))


def provider(chosen: str, searxng: str, tavily_key: str) -> str:
    """The provider a search goes through: the one chosen, or unchosen, SearXNG when its address
    is set, else Tavily when its key is; empty for none. DuckDuckGo's page only when chosen."""
    chosen = (chosen or "").strip().lower()
    if chosen:
        return chosen
    return "searxng" if searxng.strip() else "tavily" if tavily_key.strip() else ""


def service(name: str) -> str:
    """A provider's name, as messages give it; empty for none."""
    return PROVIDERS.get(name, "")


async def search(
    query: str,
    *,
    count: int = 10,
    time_range: str = "any",
    language: str = "",
    safe_search: str = "moderate",
    timeout: float = 30.0,
    chosen: str = "",
    searxng: str = "",
    tavily_key: str = "",
) -> list[dict[str, str]]:
    """Up to `count` results for `query`, from the provider `chosen` (`JIG_SEARCH_PROVIDER`), or
    as `provider` infers one: SearXNG at `searxng`, Tavily with `tavily_key`, or DuckDuckGo's
    page. `language` is a language with a country after it or not (en, en-CA); empty is the
    service's own."""
    name = provider(chosen, searxng, tavily_key)
    if not name:
        raise web.WebError(
            "No search provider is set up: choose one in {where}, a SearXNG server or Tavily "
            "with an API key of your own",
            where=WHERE,
        )
    if name not in PROVIDERS:
        raise web.WebError(
            "JIG_SEARCH_PROVIDER is searxng, tavily or duckduckgo, not {name}", name=repr(name)
        )
    if name == "searxng" and not searxng.strip():
        raise web.WebError(
            "Web Search is set to SearXNG but has no server: give its address in {where}",
            where=WHERE,
        )
    if name == "tavily" and not tavily_key.strip():
        raise web.WebError(
            "Web Search is set to Tavily but has no API key: give yours in {where}", where=WHERE
        )
    query = " ".join((query or "").split())
    if not query:
        raise Invalid("Query is empty")
    count = max(1, min(MAX_RESULTS, int(count)))
    if time_range not in {v for v, _ in TIME_RANGES}:
        raise Invalid(
            "Time Range is one of any, day, week, month or year, not {time_range}",
            time_range=repr(time_range),
        )
    if safe_search not in {v for v, _ in SAFE_SEARCH}:
        raise Invalid(
            "Safe Search is off, moderate or strict, not {safe_search}",
            safe_search=repr(safe_search),
        )
    lang = (language or "").strip()
    found = LANGUAGE.match(lang)
    if lang and not found:
        raise Invalid(
            "“{lang}” isn't a language: give one such as en, or with a country, en-CA", lang=lang
        )
    code = (found[1].lower(), (found[2] or "").upper()) if found else None
    if name == "searxng":
        pages = _searxng(searxng_address(searxng), query, time_range, code, safe_search, timeout)
    elif name == "tavily":
        pages = _tavily(tavily_key.strip(), query, count, time_range, code, safe_search, timeout)
    else:
        pages = _duckduckgo(query, time_range, code, safe_search, timeout)
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    async for page in pages:
        for r in page:
            if r["url"] in seen:
                continue
            seen.add(r["url"])
            out.append(r)
            if len(out) == count:
                return out
    return out


def _result(title: Any, url: Any, snippet: Any, date: Any = None) -> dict[str, str] | None:
    url = str(url or "").strip()
    if not url.startswith(("http://", "https://")):
        return None
    out = {
        "title": " ".join(str(title or "").split()) or url,
        "url": url,
        "snippet": " ".join(str(snippet or "").split()),
    }
    if date:
        out["date"] = str(date)
    return out


async def _searxng(base: str, query: str, time_range: str, code, safe: str, timeout: float):
    params: dict[str, Any] = {
        "q": query,
        "format": "json",
        "safesearch": {"off": 0, "moderate": 1, "strict": 2}[safe],
    }
    if time_range != "any":
        params["time_range"] = time_range
    if code:
        params["language"] = f"{code[0]}-{code[1]}" if code[1] else code[0]
    for pageno in range(1, MAX_PAGES + 1):
        answer = await web.request(
            "GET",
            f"{base}/search",
            query={**params, "pageno": pageno},
            headers=web.headers(),
            timeout=timeout,
            fail_on_error=False,
        )
        if answer.status == 403:
            raise web.WebError(
                "SearXNG at {base} doesn't answer in JSON: add json to search › formats in its "
                "settings.yml (formats: [html, json]) and restart it",
                base=base,
            )
        if answer.status == 429:
            raise web.WebError(
                "SearXNG at {base} is limiting requests: turn off its limiter (server › limiter: "
                "false in its settings.yml), or wait a while",
                base=base,
            )
        if answer.status >= 400:
            raise web.WebError(
                "SearXNG at {base} answered {status} {reason}",
                base=base,
                status=answer.status,
                reason=answer.reason,
            )
        data = answer.json()
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise web.WebError(
                "{base} didn't answer as SearXNG does: is it a SearXNG server's address?", base=base
            )
        page = [
            r
            for item in data["results"]
            if isinstance(item, dict)
            and (
                r := _result(
                    item.get("title"),
                    item.get("url"),
                    item.get("content"),
                    item.get("publishedDate"),
                )
            )
        ]
        if not page:
            failed = data.get("unresponsive_engines") or []
            if pageno == 1 and failed:
                names = ", ".join(str(f[0]) for f in failed if isinstance(f, list) and f)
                raise web.WebError("SearXNG's search engines didn't answer ({names})", names=names)
            return
        yield page


async def _tavily(key: str, query: str, count: int, time_range: str, code, safe: str, timeout):
    """One search of Tavily's, its basic depth (a credit each): it has no pages, so at most
    `TAVILY_MOST` results. Its language is the language alone, a country being ignored, and
    Safe Search is on or off, Moderate and Strict alike."""
    sent: dict[str, Any] = {
        "query": query,
        "max_results": min(count, TAVILY_MOST),
        "search_depth": "basic",
        "topic": "general",
        "include_published_date": True,
        "safe_search": safe != "off",
    }
    if time_range != "any":
        sent["time_range"] = time_range
    if code:
        sent["language"] = code[0]
    answer = await web.request(
        "POST",
        TAVILY,
        headers=web.headers({"Authorization": f"Bearer {key}"}),
        body={"json": sent},
        timeout=timeout,
        fail_on_error=False,
    )
    _tavily_refused(answer.status)
    data = answer.json()
    if answer.status >= 400:
        detail = data.get("detail") if isinstance(data, dict) else None
        said = detail.get("error") if isinstance(detail, dict) else None
        raise web.WebError(
            "Tavily answered {status} {reason}: {said}",
            status=answer.status,
            reason=answer.reason,
            said=str(said or detail or "")[:300],
        )
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        raise web.WebError("Tavily didn't answer as its API does")
    yield [
        r
        for item in data["results"]
        if isinstance(item, dict)
        and (
            r := _result(
                item.get("title"), item.get("url"), item.get("content"), item.get("published_date")
            )
        )
    ]


def _tavily_refused(status: int) -> None:
    """Tavily's errors that need the user (docs.tavily.com, the Search endpoint), in words."""
    if status == 401:
        raise web.WebError(
            "Tavily refused the API key: check JIG_TAVILY_API_KEY in {where}", where=WHERE
        )
    if status == 429:
        raise web.WebError("Tavily is limiting requests: wait a while and search again")
    if status == 432:
        raise web.WebError(
            "The Tavily key's credits or its plan's limit are used up: see your Tavily "
            "dashboard, or wait for next month's credits"
        )
    if status == 433:
        raise web.WebError(
            "Tavily's pay-as-you-go limit is reached: raise it on your Tavily dashboard"
        )


def _region(code) -> str:
    """DuckDuckGo's region for a language: ca-en for en-CA, uk-en for en-GB. A language alone
    has none, as DuckDuckGo's regions are countries."""
    if not code or not code[1]:
        return "wt-wt"
    country = code[1].lower()
    return f"{'uk' if country == 'gb' else country}-{code[0]}"


async def _duckduckgo(query: str, time_range: str, code, safe: str, timeout: float):
    form: dict[str, str] = {
        "q": query,
        "kl": _region(code),
        "kp": {"off": "-2", "moderate": "-1", "strict": "1"}[safe],
    }
    if time_range != "any":
        form["df"] = time_range[0]
    for _ in range(MAX_PAGES):
        answer = await web.request(
            "POST", DUCKDUCKGO, headers=web.headers(), body={"data": form}, timeout=timeout
        )
        doc = lxml_html.fromstring(answer.body or b"<html/>")
        if answer.status == 202 or not doc.xpath('//*[@id="links"]'):
            raise web.WebError(
                "DuckDuckGo refused the search or its page changed: JIG reads the page it makes "
                "for people, which isn't an API. Set up SearXNG or Tavily in {where}",
                where=WHERE,
            )
        page = []
        for div in doc.xpath('//div[@id="links"]/div[contains(@class, "result")]'):
            classes = div.get("class", "").split()
            if "result--ad" in classes or "result--no-result" in classes:
                continue
            link = div.xpath('.//a[contains(@class, "result__a")]')
            if not link:
                continue
            snippet = div.xpath('.//*[contains(@class, "result__snippet")]')
            r = _result(
                link[0].text_content(),
                _unwrapped(link[0].get("href", "")),
                snippet[0].text_content() if snippet else "",
            )
            if r:
                page.append(r)
        if not page:
            return
        yield page
        # The next page is a form of what DuckDuckGo needs to give it.
        nxt = doc.xpath('//div[@class="nav-link"]/form[.//input[@value="Next"]]')
        if not nxt:
            return
        form = {
            i.get("name"): i.get("value", "")
            for i in nxt[0].xpath(".//input[@type='hidden' or not(@type)]")
            if i.get("name")
        }


def _unwrapped(href: str) -> str:
    """A result's own address, from DuckDuckGo's redirect (//duckduckgo.com/l/?uddg=…) when it
    gives one."""
    if href.startswith("//"):
        href = f"https:{href}"
    parts = urlsplit(href)
    if parts.hostname and parts.hostname.endswith("duckduckgo.com") and parts.path == "/l/":
        return parse_qs(parts.query).get("uddg", [""])[0]
    return href
