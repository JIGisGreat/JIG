"""Builders for workflow documents in tests."""

from __future__ import annotations

import contextlib
import itertools
import tempfile
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any, cast

from jig.document import Workflow
from jig.settings import Settings

_ids = itertools.count()

# Test clients entered by hand (`test_import_export.client`), left by `conftest.entered` once
# the test is done, so their apps stop: each watches files, and the system's watchers run out.
ENTERED: list[Any] = []


def node(id: str, type: str, **kw: Any) -> dict:
    return {"id": id, "type": type, **kw}


def link(src: str, out: str, dst: str, inp: str) -> dict:
    return {"id": f"l{next(_ids)}", "from": [src, out], "to": [dst, inp]}


def sock(id: str, type: str, name: str | None = None, default: Any = None) -> dict:
    return {"id": id, "name": name or id, "type": type, "default": default}


def group(
    nodes: list, links: list, inputs: list | None = None, outputs: list | None = None
) -> dict:
    return {
        "name": "g",
        "interface": {"inputs": inputs or [], "outputs": outputs or []},
        "nodes": nodes,
        "links": links,
    }


def workflow(groups: dict, root: str = "root") -> Workflow:
    return Workflow.model_validate({"id": "wf", "name": "Test", "root": root, "groups": groups})


OUT = node("out", "core.group_output")
IN = node("in", "core.group_input")


def make_ops(home: Path, settings: Any = None) -> Any:
    """The engine's operations over a scratch home, for runs that use file or library nodes."""
    from jig.environment import Environment
    from jig.log import EngineLog
    from jig.operations import Operations
    from jig.paths import Paths

    paths = Paths.under(home)
    paths.prepare()
    fixed = settings or Settings.from_env({})
    return Operations(paths, Environment(paths.settings, {}), EngineLog(), lambda: fixed)


def state(c: Any) -> Any:
    """The app's state (`ops`, `log`, `library`…) behind a test client, whose `app` is typed as
    any ASGI app."""
    from fastapi import FastAPI

    return cast(FastAPI, c.app).state


# ── Packages (docs/library/sharing/packages.md) ──────────────────────────────


def unzipped(res: Any) -> dict[str, Any]:
    """A package sent as its zip (`/api/export` or `/api/backup` without a path): its manifest's
    fields, its `contents`, its `files` as bytes, and the zip itself (`zip`)."""
    from jig import sharing

    assert res.status_code == 200, res.text
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "package.jig"
        path.write_bytes(res.content)
        with sharing.open_file(path) as pkg:
            files = {p: pkg.files[p] for p in pkg.files}
            return {**pkg.meta, "contents": pkg.contents, "files": files, "zip": res.content}


def uploaded(c: Any, data: bytes, name: str = "package.jig") -> dict[str, str]:
    """An import's source: `data` dropped on the window (`/api/import/upload`)."""
    res = c.post("/api/import/upload", params={"name": name}, content=data)
    assert res.status_code == 200, res.text
    return {"upload": res.json()["upload"]}


def changed(c, wf_id: str) -> None:
    """A workflow here changed, its Group Output moved, so a package's copy of it is a different
    version: a clash, not what's here already."""
    wf = c.get(f"/api/workflows/{wf_id}").json()
    for n in wf["groups"]["root"]["nodes"]:
        n["position"] = [n["position"][0] + 40, n["position"][1]]
    assert c.put(f"/api/workflows/{wf_id}", json=wf).status_code == 200


SETTINGS = Settings(ollama_host="http://ollama.test:11434")


def run_root(nodes, links, outputs, tmp_path, inputs=None):
    """Runs a root group of `nodes` and the Group Output with the default registry: its
    outputs, and the run's events."""
    import asyncio

    from jig import default_registry
    from jig.compiler import compile_workflow
    from jig.context import RunEnv
    from jig.executor import Executor

    plan = compile_workflow(
        workflow({"root": group([*nodes, OUT], links, outputs=outputs)}), default_registry()
    )
    assert plan.ok, plan.issues
    events = []
    env = RunEnv(
        files=tmp_path / "files",
        settings=SETTINGS,
        tmp_root=tmp_path / "tmp",
        ops=make_ops(tmp_path, SETTINGS),
    )
    out = asyncio.run(Executor(plan, events.append, inputs, env).run())
    return out, events


def items(*specs):
    """A node's item list from (id, name, type) triples."""
    return {"items": [{"id": i, "name": n, "type": t} for i, n, t in specs]}


def hub_files(monkeypatch: Any, body: Any, fails: bool = False) -> list[str]:
    """A stand-in for the hub's pinned files (`hub.pinned` reads them through `web.stream`),
    each address's `body(url)`, or a WebError for every one with `fails`; the addresses asked
    for."""
    from jig import web

    got: list[str] = []

    class Answer:
        def __init__(self, data: bytes) -> None:
            self.data = data

        async def aiter_bytes(self, size: int | None = None) -> AsyncIterator[bytes]:
            yield self.data

    @contextlib.asynccontextmanager
    async def stream(url: str, *args: Any, **kwargs: Any) -> AsyncIterator[Answer]:
        got.append(url)
        if fails:
            raise web.WebError("the hub can't be reached")
        yield Answer(body(url))

    monkeypatch.setattr(web, "stream", stream)
    return got


def written_on_loop(monkeypatch: Any) -> list[bool]:
    """Whether each piece `web.write` writes is written on the event loop's thread, as a
    download writes them, filled as they're written: each should be False (H100, H123)."""
    import asyncio

    from jig import web

    seen: list[bool] = []
    take = web._take

    def recorded(out: Any, chunk: bytes, digest: Any) -> None:
        try:
            asyncio.get_running_loop()
            seen.append(True)
        except RuntimeError:
            seen.append(False)
        take(out, chunk, digest)

    monkeypatch.setattr(web, "_take", recorded)
    return seen


def signed_file(c: Any, data: dict[str, Any], target: Path, trusted: bool = True) -> str:
    """A JSON package written to `target` as a zip signed by a new Ed25519 key, which `c`
    trusts unless `trusted` is off (docs/library/sharing/signing.md#checked-at-import). Its signer's
    fingerprint."""
    from cryptography.hazmat.primitives import serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ed25519

    from jig import sharing

    key = ed25519.Ed25519PrivateKey.generate()
    private = key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.OpenSSH, ser.NoEncryption())
    signer = sharing.Signer(private.decode())
    sharing.write_zip(target, sharing.opened(data), signer.sign)
    public = key.public_key().public_bytes(ser.Encoding.OpenSSH, ser.PublicFormat.OpenSSH)
    if trusted:
        body = {"public_key": public.decode(), "fingerprint": signer.fingerprint}
        body |= {"name": "Tester", "confirm": True}
        r = c.post("/api/ssh/signers", json=body, headers={"x-jig-client": "tab-1"})
        assert r.status_code == 200, r.text
    return signer.fingerprint
