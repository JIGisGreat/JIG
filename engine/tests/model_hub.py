"""A hub that answers Hugging Face's API, served through `web.TRANSPORT`, for the model store's
tests (docs/ai/models/model-store.md): its repositories' files, gated ones, and what it says
of a repository's commit and card."""

from __future__ import annotations

import hashlib

import httpx2 as httpx
from test_model_sources import GB, QWEN, make_gguf

from jig import hardware, web

# ── A hub ────────────────────────────────────────────────────────────────────


class Hub:
    """A hub's repositories: `files[repo][path] = bytes`; `gated` ones list their files to
    anyone and give them only for `token`, as Hugging Face's do; `cards[repo]` what its API says
    of one (its commit and card). Ranged requests are answered, and every request is kept."""

    def __init__(self, files: dict[str, dict[str, bytes]], gated=(), token=""):
        self.files, self.gated, self.token = files, set(gated), token
        self.seen: list[httpx.Request] = []
        self.bad: set[str] = set()
        self.cards: dict[str, dict] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        path = request.url.path
        parts = path.strip("/").split("/")
        if path.startswith("/api/models/") and request.url.host == "huggingface.co":
            repo = f"{parts[2]}/{parts[3]}"
            if repo not in self.files:
                return httpx.Response(404, json={"error": "Repository not found"})
            if len(parts) > 4 and parts[4] == "revision":
                if repo not in self.cards:
                    return httpx.Response(404, json={"error": "Revision not found"})
                return httpx.Response(200, json=self.cards[repo])
            listed = [
                {
                    "type": "file",
                    "path": p,
                    "size": len(b),
                    "lfs": {"oid": hashlib.sha256(b).hexdigest(), "size": len(b)},
                }
                for p, b in self.files[repo].items()
            ]
            return httpx.Response(200, json=listed)
        if len(parts) > 4 and parts[2] == "resolve":
            repo, file = f"{parts[0]}/{parts[1]}", "/".join(parts[4:])
            data = self.files.get(repo, {}).get(file)
            if data is None:
                return httpx.Response(404)
            if (
                repo in self.gated
                and request.headers.get("authorization") != f"Bearer {self.token}"
            ):
                return httpx.Response(401, json={"error": "Access to model is restricted"})
            if file in self.bad:
                data = data[:-1] + b"!"
            start = 0
            if r := request.headers.get("range"):
                start = int(r.removeprefix("bytes=").rstrip("-"))
                if start >= len(data):
                    return httpx.Response(416)
                return httpx.Response(206, content=data[start:])
            return httpx.Response(200, content=data)
        if path == "/page.gguf":  # a link that answers with a page, not the model
            page = b"<html>Sign in to download</html>"
            if request.method == "HEAD":
                return httpx.Response(200, headers={"content-length": str(len(page))})
            return httpx.Response(200, content=page)
        if path == "/tiny.gguf":
            data = make_gguf(QWEN, 100)
            if request.method == "HEAD":
                return httpx.Response(200, headers={"content-length": str(len(data))})
            return httpx.Response(200, content=data)
        return httpx.Response(404, text="<html>not here</html>")


REPO = "hf.co/unsloth/Qwen3-8B-GGUF"
PROJECTOR = make_gguf({"general.architecture": "clip"})  # each model downloads it with it


def a_hub(monkeypatch, **kw) -> Hub:
    q4, q8 = make_gguf(QWEN, 3000), make_gguf(QWEN, 6000)
    h = Hub(
        {
            "unsloth/Qwen3-8B-GGUF": {
                "Qwen3-8B-Q4_K_M.gguf": q4,
                "Qwen3-8B-Q8_0.gguf": q8,
                "mmproj-BF16.gguf": make_gguf({"general.architecture": "clip"}, 50),
                "mmproj-F16.gguf": PROJECTOR,
                "README.md": b"# Qwen3",
                "BF16/Qwen3-8B-BF16-00001-of-00002.gguf": q8,
                "BF16/Qwen3-8B-BF16-00002-of-00002.gguf": b"\0" * 5000,
            },
            "o/empty": {"README.md": b"nothing"},
            "o/two": {"a/m.gguf": make_gguf(QWEN, 100), "b/m.gguf": make_gguf(QWEN, 200)},
        },
        **kw,
    )
    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(h))
    # A 24 GB GPU: the models are kilobytes, so their whole context fits.
    monkeypatch.setattr(hardware, "gpus", lambda: [{"name": "GPU", "total": 24 * GB, "used": 0}])
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 4 * GB, "available": 2 * GB})
    return h
