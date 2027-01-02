"""Endpoints: the engine's status, models and connections, the web, node types, the log and live
events, Preferences and terminals. Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, WebSocket
from fastapi import HTTPException as APIError
from fastapi.responses import Response
from pydantic import BaseModel

from .. import files, providers, suggest, version
from ..account import gate
from ..document import VERSION as WORKFLOW_VERSION
from ..environment import SECRET_NAME
from ..messages import message_of
from ..operations import NotFound
from ..storage import PICTURE_TYPES
from . import watching
from .common import Engine, aop, op, refusal, while_open
from .running import MAX_COUNT


class VariableValue(BaseModel):
    value: str
    # Marks it secret, sealed and hidden, or not; left out, it stays as it is.
    secret: bool | None = None


class DefaultModel(BaseModel):
    # A model value; empty for none.
    model: str = ""


class ModelName(BaseModel):
    # A model value; empty for the default chat model.
    model: str = ""


class NewConnection(BaseModel):
    kind: str
    name: str = ""
    url: str = ""
    # The key's variable; None for the kind's usual one.
    key: str | None = None
    local: bool | None = None


class BackgroundPicture(BaseModel):
    # A picture file to copy into the window's backgrounds.
    path: str


class NewTerminal(BaseModel):
    # Where the shell starts; empty: the files folder.
    folder: str = ""
    cols: int = 80
    rows: int = 24


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops
    paths = e.paths
    runs = e.runs
    log = e.log
    hub = e.hub
    registry = e.registry
    current_settings = e.current_settings

    @app.get("/api/health")
    def health(request: Request) -> dict:
        # Signed out, only that it's up: which build it is would say which fixes it lacks
        # (docs/architecture/sign-in/sessions.md#open-without-a-session).
        if not gate.signed_in(request):
            return {"ok": True}
        about = {"ok": True, **version.about()}
        # `home` too, so a scratch engine's checks see it has its own (e2e/global-setup.ts).
        return {
            **about,
            "paths": paths.describe(),
            "home": str(Path.home()),
            "home_protected": files.protecting_home(),
            "max_count": MAX_COUNT,
        }

    @app.get("/api/system")
    def system() -> dict:
        return version.system(paths)

    # The workflow format the editor writes its documents in, so a save isn't migrated again.
    descriptor = {**registry.descriptor(), "workflow_version": WORKFLOW_VERSION}

    @app.get("/api/suggest/{source}")
    async def suggestions(source: str, by: str | None = None) -> dict:
        if source not in suggest.SOURCES:
            raise APIError(404, f"no suggestion source {source!r}")
        try:
            found = await suggest.ask(source, current_settings(), ops, by)
            return {"items": suggest.sent_items(found)}
        except Exception as e:  # e.g. Ollama not running: the widget says so
            return {"items": [], "error": str(e) or type(e).__name__, "error_said": message_of(e)}

    # ── Models (docs/ai/models/connections.md#the-model-value) ──────────────────────────

    @app.get("/api/models")
    async def model_catalogue(kind: str = "", fresh: bool = False) -> dict:
        return {
            "connections": await aop(ops.model_catalogue, kind, fresh),
            "defaults": ops.default_models(),
            "uses": ops.used_models(),
        }

    # `project`: a key, for Preferences' with a project chosen; without one, Preferences' alone,
    # whatever the window's is. `own`: what it sets itself (docs/library/projects.md#settings).

    def defaults_in(project: str) -> dict:
        own = op(ops.get_project, project)["settings"]["default_models"] if project else {}
        with ops.scoped(project or None):
            found = {"defaults": ops.default_models(), "uses": ops.used_models(), "own": own}
            return {**found, "needs": ops.image_parts_needed(), "files": ops.used_image_files()}

    @app.get("/api/models/defaults")
    def default_models(project: str = "") -> dict:
        return defaults_in(project)

    @app.put("/api/models/defaults/{kind}")
    def set_default_model(kind: str, body: DefaultModel, project: str = "") -> dict:
        op(ops.set_default_model, kind, body.model, project=project or None)
        return defaults_in(project)

    @app.get("/api/models/connection")
    async def model_connection(model: str = "", kind: str = "chat") -> dict:
        return {"connection": await aop(ops.model_connection, model, kind)}

    @app.get("/api/models/loaded")
    async def loaded_models(connection: str = "") -> dict:
        # Asked as each window opens and every few seconds: a server that's off is no error.
        models, failed, _ = await aop(ops.loaded_now, connection)
        unreachable = [
            {"connection": c, "error": str(e)}
            for c, e in failed
            if not isinstance(e, providers.Unsupported)
        ]
        return {"models": models, "unreachable": unreachable}

    @app.get("/api/models/info")
    async def model_info(model: str) -> dict:
        return await aop(ops.model_info, model)

    @app.post("/api/models/load")
    async def load_model(body: ModelName) -> dict:
        return {"model": await aop(ops.load_model, body.model)}

    @app.post("/api/models/unload")
    async def unload_model(body: ModelName) -> dict:
        return {"model": await aop(ops.unload_model, body.model)}

    # ── Connections (docs/ai/models/connections.md) ─────────────────────────

    @app.get("/api/connections")
    def list_connections(project: str = "") -> dict:
        # With `project`, whether each key's variable is set there.
        with ops.scoped(project or None):
            return {"connections": ops.list_connections(), "kinds": ops.connection_kinds()}

    @app.post("/api/connections")
    def add_connection(body: NewConnection) -> dict:
        return op(ops.add_connection, body.kind, body.name, body.url, body.key, body.local)

    @app.patch("/api/connections/{connection_id}")
    def change_connection(connection_id: str, changes: dict[str, Any]) -> dict:
        return op(ops.change_connection, connection_id, changes)

    @app.delete("/api/connections/{connection_id}")
    def remove_connection(connection_id: str) -> dict:
        return op(ops.remove_connection, connection_id)

    @app.post("/api/connections/{connection_id}/test")
    async def test_connection(connection_id: str) -> dict:
        return await aop(ops.test_connection, connection_id)

    # ── The web (docs/nodes/web.md) ─────────────────────────────

    @app.get("/api/web/search")
    async def search_web(
        q: str,
        count: int = 10,
        time_range: str = "any",
        language: str = "",
        safe_search: str = "moderate",
    ) -> dict:
        return {
            "results": await aop(
                ops.search_web,
                q,
                count=count,
                time_range=time_range,
                language=language,
                safe_search=safe_search,
            ),
            "service": ops.search_service(),
        }

    @app.get("/api/nodes")
    def nodes() -> dict:
        return descriptor

    # ── Log and live events ──────────────────────────────────────────────────

    @app.get("/api/log")
    def get_log() -> dict:
        return {"entries": list(log.entries)}

    @app.get("/api/logs")
    def log_files() -> dict:
        """The log files' folder, size and each one's limits
        (docs/architecture/logging.md#log-files)."""
        files = log.files
        return {
            "folder": str(paths.logs),
            "bytes": files.size() if files else 0,
            "files": [p.name for p in files.files()] if files else [],
            "limits": {k: v._asdict() for k, v in files.limits.items()} if files else {},
        }

    @app.delete("/api/log")
    async def clear_log() -> dict:
        log.clear()
        hub.publish({"type": "log_cleared"})
        return {"ok": True}

    @app.websocket("/api/events")
    async def events(ws: WebSocket) -> None:
        """The log and the queue, then changes as they happen; what it shows is watched."""
        await ws.accept()
        q = hub.subscribe()
        # The security log's entries as they happen, to a browser's session alone: a token's
        # socket, or the print page's, hears none of them (docs/architecture/safeguards/
        # automated-attacks.md#the-security-log).
        stop_security = None
        if gate.token_of(ws) is None and gate.print_pass_of(ws) is None:
            loop = asyncio.get_running_loop()

            def push(entry: dict) -> None:
                loop.call_soon_threadsafe(q.put_nowait, {"type": "security", "entry": entry})

            ops.security.listeners.add(push)
            stop_security = push

        async def send() -> None:
            await ws.send_json(
                {
                    "type": "hello",
                    "log": list(log.entries),
                    "queue": runs.summaries(),
                    "offline": ops.online.down,
                }
            )
            while True:
                await ws.send_json(await q.get())

        try:
            await watching.while_watching(ops, ws, send())
        finally:
            hub.clients.discard(q)
            if stop_security is not None:
                ops.security.listeners.discard(stop_security)

    # ── Preferences ──────────────────────────────────────────────────────────

    def shown(request: Request, variable: dict) -> dict:
        """A secret's values are a session's alone: a token, which a script keeps, is told it's
        set (`hidden`) but not what it is (docs/architecture/sign-in/sessions.md#api-tokens), nor
        Preferences' under a project's (`preferences`). Nor is the print page's pass, which the
        gate keeps from this anyway."""
        held = gate.token_of(request) is not None or gate.print_pass_of(request) is not None
        if not variable.get("secret") or not held:
            return variable
        blank = [k for k in ("value", "system", "preferences") if k in variable]
        return {**variable, **dict.fromkeys(blank), "hidden": True}

    # `project`: the project Preferences edits, a key; without one, Preferences' own.

    @app.get("/api/environment")
    def get_environment(request: Request, project: str = "") -> dict:
        # `sealing`: there's an account whose key seals the secrets; without one (sign-in off
        # from the first start) they're kept plain
        # (docs/architecture/sign-in/account.md#turning-it-off). `secret_name`: the rule for a name
        # that looks secret, for one not saved yet.
        variables = [shown(request, v) for v in op(ops.list_variables, project or None)]
        return {
            "variables": variables,
            "sealing": ops.environment.sealing(),
            "secret_name": SECRET_NAME.pattern,
        }

    @app.put("/api/environment/{name}")
    def set_variable(request: Request, name: str, body: VariableValue, project: str = "") -> dict:
        done = op(ops.set_variable, name, body.value, secret=body.secret, project=project or None)
        return shown(request, done)

    @app.delete("/api/environment/{name}")
    def remove_variable(request: Request, name: str, project: str = "") -> dict:
        return shown(request, op(ops.remove_variable, name, project=project or None))

    @app.post("/api/environment/{name}/reset")
    def reset_variable(request: Request, name: str, project: str = "") -> dict:
        return shown(request, op(ops.reset_variable, name, project=project or None))

    @app.post("/api/backgrounds")
    def add_background_picture(body: BackgroundPicture) -> dict:
        return op(ops.add_background_picture, body.path)

    @app.get("/api/backgrounds/{name}")
    def background_picture(name: str) -> Response:
        path = op(ops.background_picture, name)
        return Response(
            path.read_bytes(),
            media_type=PICTURE_TYPES.get(path.suffix.lower(), "application/octet-stream"),
            headers={"cache-control": "private, max-age=31536000, immutable"},
        )

    # ── Terminal (docs/editors/terminal.md) ──────────────────────────────────

    @app.get("/api/terminals")
    def list_terminals() -> dict:
        return ops.list_terminals()

    @app.post("/api/terminals")
    async def open_terminal(body: NewTerminal) -> dict:
        return op(ops.open_terminal, body.folder, body.cols, body.rows)

    @app.delete("/api/terminals/{term_id}")
    async def close_terminal(term_id: str) -> dict:
        try:
            await ops.close_terminal(term_id)
        except NotFound as e:
            raise refusal(e) from e
        return {"ok": True}

    @app.websocket("/api/terminals/{term_id}")
    async def terminal_socket(ws: WebSocket, term_id: str) -> None:
        """A session's output (binary frames: the backlog, then as it comes) and events (JSON:
        `hello`, `replayed` after the backlog, `cwd`, `exit`, `clear`, `closed`). The area sends
        JSON: `input` (text), `binary` (bytes as characters 0–255, for some mouse reports),
        `resize` and `clear`."""
        term = ops.terminals.get(term_id)
        # Other sites' pages were refused before this (access.py): only JIG's editor gets here.
        await ws.accept()
        if term is None:
            await ws.close(code=4404, reason="terminal not found")
            return
        queue, backlog = term.subscribe()

        async def send() -> None:
            await ws.send_json({"type": "hello", **term.describe()})
            if backlog:
                await ws.send_bytes(backlog)
            # The backlog's end: until it's drawn, the area answers none of its queries.
            await ws.send_json({"type": "replayed"})
            if not term.running:
                await ws.send_json({"type": "exit", "code": term.exit_code})
            while True:
                message = await queue.get()
                if isinstance(message, bytes):
                    await ws.send_bytes(message)
                else:
                    await ws.send_json(message)
                    if message["type"] == "closed":
                        await ws.close()
                        return

        def received(text: str) -> None:
            try:
                message = dict(json.loads(text))
            except (ValueError, TypeError):  # not JSON, or not an object
                return
            kind = message.get("type")
            data = message.get("data")
            if kind == "input" and isinstance(data, str):
                term.write(data.encode())
            elif kind == "binary" and isinstance(data, str):  # bytes as characters 0–255
                term.write(data.encode("latin-1", errors="replace"))
            elif kind == "resize":
                term.resize(message.get("cols", 80), message.get("rows", 24))
            elif kind == "clear":
                term.clear()

        try:
            await while_open(ws, send(), received)
        finally:
            term.subscribers.discard(queue)
