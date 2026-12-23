"""Reading Ollama's answers (`ollama.py`): whether a request failed and why, whether two names
are one model, and whether an embedding was refused for its length."""

from __future__ import annotations

import httpx2 as httpx

from .base import ProviderError


def same_model(a: str, b: str) -> bool:
    """Whether two model names are the same model: `qwen3` is `qwen3:latest`."""

    def norm(n: str) -> str:
        n = n.strip()
        return n if ":" in n.rsplit("/", 1)[-1] else f"{n}:latest"

    return norm(a) == norm(b)


def too_long(error: str) -> bool:
    """Whether Ollama refused to embed a text for being longer than the model takes: past its
    context, or past the batch it's embedded in."""
    said = error.lower()
    return "context length" in said or "too large" in said


def check(res: httpx.Response, model: str | None = None) -> None:
    if res.status_code < 400:
        return
    if res.status_code == 404 and model:
        raise ProviderError(
            "Model {model} isn't installed in Ollama. Pull it with `ollama pull {name}`.",
            model=repr(model),
            name=model,
        )
    try:
        message = res.json().get("error")
    except ValueError:
        message = None  # not Ollama answering, e.g. a proxy's HTML error page
    origin = f"{res.request.url.scheme}://{res.request.url.netloc.decode()}"
    raise ProviderError(
        message or f"{origin} responded {res.status_code} {res.reason_phrase}".rstrip()
    )
