"""HTTP Request: a web API's answer."""

import json
from typing import Any

from ... import agents, web
from ...context import CALLING
from ...node import Input, Items, Node, Output, Panel, node
from ...operations.errors import Invalid
from ..common import WAITS, timeout

URL = "The address, such as https://api.example.com/items. Without http:// or https://, https://"
HEADERS = (
    "Headers as an object of names and values, over JIG's own User-Agent. Their values are in "
    "the log: put a key in Secret Headers"
)
SECRET_HEADERS = (
    "Headers whose values stay out of the log, by name, such as Authorization with Bearer and a "
    "key. Link Get Environment Variable to keep the key in a variable"
)
TIMEOUT = (
    "Seconds to wait for the server each time: to connect, and between parts of its answer. "
    f"{WAITS}"
)

# The methods that read rather than send (docs/architecture/safeguards/untrusted-content.md).
READING = ("GET", "HEAD", "OPTIONS")

BODY_TYPES = [("none", "None"), ("json", "JSON"), ("form", "Form"), ("text", "Text")]


def secret_header_list(panel: str | None = None) -> Items:
    return Items(
        panel=panel,
        types=["string"],
        name="Secret Headers",
        item_name="Authorization",
        secret=True,
        hint="Link to add a secret header",
        description=SECRET_HEADERS,
    )


def form(body: Any) -> dict[str, Any]:
    """An object as form fields: text as it is, a list as the field repeated, the rest as JSON."""
    if not isinstance(body, dict):
        raise Invalid("a Form body is an object of fields and values")

    def text(v: Any) -> str:
        return v if isinstance(v, str) else json.dumps(v)

    return {k: [text(i) for i in v] if isinstance(v, list) else text(v) for k, v in body.items()}


@node(
    "web.request",
    label="HTTP Request",
    category="Web",
    side_effects="Sends a web request, which can change something on the server",
    icon="lucide:send",
    slow=True,
    search=("api", "rest", "fetch", "curl", "get", "post", "webhook", "url"),
    panels=(Panel("advanced", "Advanced"),),
)
class HTTPRequest(Node):
    """Send a request to a web address, as for a web API, and output its answer: the status, the
    headers, and the body as text and, when it's JSON, as a value. An answer of more than 32 MB is
    an error: save files with Download File. A status of 400 or more stops the run with what the
    server said, unless Fail on Error is off. JIG itself refuses these requests: use its nodes."""

    method = Input(
        "enum",
        options=web.METHODS,
        default="GET",
        description="GET reads; POST, PUT, PATCH and DELETE send or change something",
    )
    url = Input(str, name="URL", description=URL)
    query = Input(
        "json",
        default={},
        description='Query parameters as an object, added to the URL\'s: {"q": "cats", "page": 2}. '
        "A list repeats the parameter",
    )
    headers = Input("json", default={}, description=HEADERS)
    secret_headers = secret_header_list(panel="advanced")
    body_type = Input(
        "enum",
        options=BODY_TYPES,
        default="none",
        description="The body: none, a JSON value, an object sent as a form "
        "(application/x-www-form-urlencoded), or text",
    )
    body = Input(
        "json",
        default={},
        usage_by_menu=("body_type", ["json", "form"]),
        description="JSON: the value sent. Form: an object of fields",
    )
    text_body = Input(
        str,
        multiline=True,
        name="Text",
        usage_by_menu=("body_type", ["text"]),
        description="The text sent",
    )
    content_type = Input(
        str,
        default="text/plain; charset=utf-8",
        usage_by_menu=("body_type", ["text"]),
        description="The text's Content-Type header",
    )
    timeout = timeout("", 30.0, soft_max=300.0, step=1.0, description=TIMEOUT, panel="advanced")
    follow_redirects = Input(
        bool,
        default=True,
        description="Follow a redirect to where it leads; off, the redirect is the answer",
        panel="advanced",
    )
    fail = Input(
        bool,
        id="fail_on_error",
        name="Fail on Error",
        default=True,
        description="Stop the run when the status is 400 or more; off, it's output as any other",
        panel="advanced",
    )
    status = Output(int, description="The status code, such as 200 or 404")
    ok = Output(bool, name="OK", description="Whether the status is from 200 to 299")
    text = Output(str, description="The body as text")
    value = Output(
        "json", id="json", name="JSON", description="The body read as JSON; null when it isn't"
    )
    answer_headers = Output(
        "json",
        id="headers",
        name="Headers",
        description="The answer's headers by lower-case name",
    )
    final_url = Output(
        str, id="url", name="URL", description="Where the answer came from, after redirects"
    )

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return [{"kind": "page", "url": web.shown(str(values.get("url") or "").strip())}]

    @classmethod
    async def sends(cls, values: dict[str, Any], ops: Any) -> list[dict[str, str]] | None:
        # A GET with a body sends it, as a POST does (what-goes-out.md#sending-through-reading).
        reads = str(values.get("method") or "GET").upper() in READING
        if reads and str(values.get("body_type") or "none") == "none":
            return None
        host = agents.host_of(web.address(str(values.get("url") or "")))
        return [agents.host_place(host)] if host else None

    async def run(
        self,
        method: str,
        url: str,
        query: Any,
        headers: Any,
        secret_headers: dict[str, Any],
        body_type: str,
        body: Any,
        text_body: str,
        content_type: str,
        timeout: float,
        follow_redirects: bool,
        fail_on_error: bool,
    ) -> dict:
        sent: dict[str, Any] = {}
        typed: dict[str, str] = {}
        if body_type == "json":
            sent = {"json": body}
        elif body_type == "form":
            sent = {"data": form(body)}
        elif body_type == "text":
            sent = {"content": text_body.encode()}
            if content_type.strip():
                typed = {"Content-Type": content_type.strip()}
        asked = {"method": method, "url": url, "body_type": body_type}
        if places := await self.sends(asked, self.ctx.ops):
            # A host an agent hasn't sent to asks first (untrusted_places.py).
            await self.ctx.ops.ask_new_places(places, self.ctx)
        answer = await web.request(
            method,
            url,
            query=query,
            headers=web.headers(typed, headers, secret_headers),
            body=sent,
            timeout=timeout,
            follow_redirects=follow_redirects,
            fail_on_error=fail_on_error,
            # An agent's reads follow robots.txt, as Read Page's do; a workflow's API calls don't.
            robots=CALLING.get() is not None and method.upper() in READING,
            guarded=True,
        )
        return {
            "status": answer.status,
            "ok": 200 <= answer.status < 300,
            "text": answer.text,
            "json": answer.json(),
            "headers": answer.headers,
            "url": answer.url,
        }
