"""What the providers of online services share (docs/ai/models/connections.md): requests with
JSON, replies streamed as server-sent events, and errors as `{"error": {"message"}}`, each said
in words that name the connection. OpenAI-compatible servers, Anthropic and Google speak so."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

import httpx2 as httpx

from ..counted import Counted
from .base import Provider, ProviderError, Unreachable

if TYPE_CHECKING:
    from ..outgoing import Budget

# Tests replace this with an `httpx.MockTransport`.
TRANSPORT: httpx.AsyncBaseTransport | None = None

# A long reply, or a local server loading its model, can take minutes.
TIMEOUT = httpx.Timeout(connect=10.0, read=600.0, write=60.0, pool=10.0)


class Refused(ProviderError):
    """The service answered with an error: its status and its own message, which adapters read
    to try again without what it refused."""

    def __init__(self, said: str, status: int, message: str):
        super().__init__(said)
        self.status = status
        self.message = message


class Service(Provider):
    # Its use today against the limit, for a service that isn't on this machine or the local
    # network (`ConnectionOps._provider`, docs/architecture/safeguards/what-goes-out.md#spending).
    budget: Budget | None = None

    def _may_spend(self) -> None:
        if self.budget is not None and self.budget.full():
            raise ProviderError(
                "{name} has used today's limit of tokens: raise it in Preferences › Account › "
                "Limits, or wait until tomorrow",
                name=self.name,
            )

    def _spent(self, used: Used) -> None:
        if self.budget is not None:
            self.budget.spend(used.total())

    def headers(self) -> dict[str, str]:
        """What every request carries: its key, as the service takes it."""
        return {"Authorization": f"Bearer {self.key}"} if self.key else {}

    def _client(self) -> httpx.AsyncClient:
        return Counted(
            base_url=self.url, timeout=TIMEOUT, transport=TRANSPORT, headers=self.headers()
        )

    def _unreachable(self, e: Exception) -> ProviderError:
        return Unreachable(
            "Can't reach {name} at {url} ({type}). Its address is in Preferences › AI.",
            name=self.name,
            url=self.url,
            type=type(e).__name__,
        )

    def _refused(self, res: httpx.Response, model: str | None) -> Refused:
        try:
            body = res.json()
        except ValueError:
            body = None  # not the service answering, such as a proxy's HTML page
        message = said(body).rstrip(".") or f"{res.status_code} {res.reason_phrase}".rstrip()
        if res.status_code in (401, 403) and not self.key:
            words = f"{self.name} needs a key: {message}. Give it one in Preferences › AI"
        elif res.status_code in (401, 403):
            words = f"{self.name} refused its key: {message}. Its key is set in Preferences › AI"
        elif res.status_code == 404 and model:
            words = f"{self.name} has no model {model!r}: {message}"
        else:
            words = f"{self.name} answered {res.status_code}: {message}"
        return Refused(words, res.status_code, message)

    async def _send(self, method: str, path: str, model: str | None = None, **kw) -> Any:
        if method == "POST":  # what's used: a list of models costs nothing
            self._may_spend()
        try:
            async with self._client() as client:
                res = await client.request(method, path, **kw)
        except httpx.TransportError as e:
            raise self._unreachable(e) from e
        if res.status_code >= 400:
            raise self._refused(res, model)
        body = res.json()
        if isinstance(body, dict):
            used = Used()
            used.read(body)
            self._spent(used)
        return body

    async def _events(
        self, path: str, body: dict[str, Any], model: str, **kw
    ) -> AsyncIterator[dict[str, Any]]:
        """A streamed reply's events, each one's data read as JSON (`[DONE]` ends it). A
        connection lost once the service had answered says it dropped mid-reply, not that the
        service can't be reached."""
        self._may_spend()
        answered = False
        used = Used()
        try:
            async with (
                self._client() as client,
                client.stream("POST", path, json=body, **kw) as res,
            ):
                if res.status_code >= 400:
                    await res.aread()
                    raise self._refused(res, model)
                answered = True
                data: list[str] = []
                async for line in res.aiter_lines():
                    if line.startswith("data:"):
                        data.append(line[5:].strip())
                    elif not line.strip() and data:
                        if (event := self._event(data)) is None:
                            return
                        used.read(event)
                        yield event
                        data = []
                if data and (event := self._last(data)) is not None:
                    used.read(event)
                    yield event
        except httpx.TransportError as e:
            raise (self._dropped(e) if answered else self._unreachable(e)) from e
        finally:
            self._spent(used)

    def _last(self, data: list[str]) -> dict[str, Any] | None:
        """The event the stream ended in without the blank line after it: one cut off as the
        connection dropped, when it isn't whole JSON."""
        try:
            json.loads("\n".join(data))
        except ValueError as e:
            if "\n".join(data) != "[DONE]":
                raise self._dropped(e) from e
        return self._event(data)

    def _event(self, data: list[str]) -> dict[str, Any] | None:
        text = "\n".join(data)
        if text == "[DONE]":
            return None
        try:
            event = json.loads(text)
        except ValueError as e:
            raise ProviderError(
                "{name} sent what isn't JSON: {text}", name=self.name, text=text[:200]
            ) from e
        if isinstance(event, dict) and (message := said(event)):
            raise ProviderError("{name}: {message}", name=self.name, message=message)
        return event if isinstance(event, dict) else {}


def said(body: Any) -> str:
    """The message of an error a service sent, or "" when it isn't one."""
    if not isinstance(body, dict):
        return ""
    error = body.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or error.get("type") or "")
    return error if isinstance(error, str) else ""


class Used:
    """The tokens a reply says it used, as each service says them: OpenAI's `usage`
    (`prompt_tokens`, `completion_tokens`), Anthropic's (`input_tokens`, `output_tokens`, the
    input in its first event's `message`), Google's `usageMetadata`. Each is the most seen, since
    a stream says them again as it goes."""

    def __init__(self) -> None:
        self.sent = 0
        self.given = 0

    def read(self, event: dict[str, Any]) -> None:
        for usage in (
            event.get("usage"),
            (event.get("message") or {}).get("usage")
            if isinstance(event.get("message"), dict)
            else None,
            event.get("usageMetadata"),
        ):
            if not isinstance(usage, dict):
                continue
            sent = _number(usage, "prompt_tokens", "input_tokens", "promptTokenCount")
            given = _number(usage, "completion_tokens", "output_tokens", "candidatesTokenCount")
            if not (sent or given):
                given = _number(usage, "total_tokens", "totalTokenCount")
            self.sent = max(self.sent, sent)
            self.given = max(self.given, given)

    def total(self) -> int:
        return self.sent + self.given


def _number(usage: dict[str, Any], *names: str) -> int:
    for name in names:
        value = usage.get(name)
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return 0
