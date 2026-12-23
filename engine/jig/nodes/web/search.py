"""Web Search."""

from typing import Any

from ... import search
from ...node import Input, Node, Output, node
from ..common import timeout
from .request import TIMEOUT


@node(
    "web.search",
    label="Web Search",
    category="Web",
    icon="lucide:search",
    slow=True,
    cache=False,
    search=("google", "searxng", "tavily", "duckduckgo", "internet", "lookup", "find", "results"),
)
class WebSearch(Node):
    """Search the web and output the results, best first, each with its title, address (url),
    a snippet of the page and, when known, its date. Read a result's page with Read Page. Searches
    through the provider set up in Preferences (a SearXNG server, or Tavily); without one it's an
    error saying how to set one up."""

    query = Input(str, description="What to search for, as you'd type it into a search engine")
    max_results = Input(int, default=10, min=1, max=search.MAX_RESULTS, description="At most")
    time_range = Input(
        "enum",
        options=search.TIME_RANGES,
        default="any",
        description="Only pages from the past day, week, month or year",
    )
    language = Input(
        str,
        default="",
        description="Results in a language, and from a country when one follows it: en, fr-CA. "
        "Empty: the search service's own",
    )
    safe_search = Input(
        "enum",
        options=search.SAFE_SEARCH,
        default="moderate",
        description="Leave out adult results: off, moderate or strict",
    )
    timeout = timeout("", 30.0, soft_max=300.0, step=1.0, description=TIMEOUT)
    results = Output(
        "json",
        description="A list of results, each an object of title, url, snippet and, when known, "
        "date",
    )

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return [{"kind": "search", "query": str(values.get("query") or "").strip()}]

    async def run(
        self,
        query: str,
        max_results: int,
        time_range: str,
        language: str,
        safe_search: str,
        timeout: float,
    ) -> dict:
        found = await self.ctx.ops.search_web(
            query,
            count=max_results,
            time_range=time_range,
            language=language,
            safe_search=safe_search,
            timeout=timeout,
        )
        return {"results": found}
