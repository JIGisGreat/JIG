"""The engine's app: builds the operations, the queue and the live events, registers the
endpoints (`api/`, a module per domain) and the access checks, and in production serves the built
editor (docs/architecture/deployment/running.md#deployment)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import shutil
import tempfile
from collections.abc import MutableMapping
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException
from starlette.types import Scope

from . import bodies, database, rendering, version
from .access import Access, framed, proxied, proxies_warning, untrusted_warning
from .account import (
    Account,
    Gate,
    Sessions,
    SetupCode,
    Tokens,
    TokenTries,
    gate,
    key_file,
    page_key,
)
from .activity import LogFiles
from .api import Engine, add_routes
from .cache import ResultCache
from .context import RunEnv
from .environment import Environment
from .hub import Hub
from .log import EngineLog
from .operations import CLIENT, PLACE, Operations
from .paths import Paths, resolve_paths
from .process import helpers
from .registry import Registry, default_registry
from .runs import QueueRules, RunManager
from .runs.outcome import flush_live
from .settings import Settings
from .version import BUILD, VERSION

# How often cached images and Media are swept (docs/graph/images/image-values.md#kept-while-used),
# and files dropped to import that were left (docs/library/sharing/importing.md).
IMAGE_SWEEP_SECONDS = 10 * 60
# How often `account.json` is looked at for a change made on the machine (`jig reset-password`).
ACCOUNT_LOOK_SECONDS = 2.0


class SPAStaticFiles(StaticFiles):
    """Static files with the SPA fallback: unknown routes serve index.html, missing files 404."""

    async def get_response(self, path: str, scope: Scope):
        try:
            return await super().get_response(path, scope)
        except HTTPException as e:
            if e.status_code != 404 or path.startswith("pdfjs/") or "." in path.rsplit("/", 1)[-1]:
                raise  # not missing, or a file rather than a page route
            return await super().get_response("index.html", scope)


# Host names allowed besides loopback names and JIG_ALLOWED_HOSTS. Tests add the test
# client's "testserver" (tests/conftest.py).
EXTRA_HOSTS: tuple[str, ...] = ()
# Whether sign-in is on, when not from JIG_AUTHENTICATION: the engine's tests turn it off unless
# they're testing it (tests/conftest.py).
AUTHENTICATION: bool | None = None


def create_app(
    registry: Registry | None = None,
    static_dir: Path | None = None,
    paths: Paths | None = None,
    settings: Settings | None = None,
    environ: MutableMapping[str, str] | None = None,
    log_stderr: bool = True,
) -> FastAPI:
    """`settings` fixes the settings (tests); otherwise they're read from the environment
    each time they're needed, so changes made in Preferences apply. `environ` is the
    environment Preferences edits (default: the process's own). `log_stderr` copies the engine
    log to standard error (docs/architecture/logging.md#log-files)."""
    page_key.hide_key_in_log()
    registry = registry or default_registry()
    paths = paths or resolve_paths()
    # First start: no data folder yet, so the default content is copied in
    # (docs/library/sharing/defaults.md).
    first_start = not paths.data.exists()
    paths.prepare()
    environment = Environment(paths.settings, environ)
    log = EngineLog()
    log.files = LogFiles.from_env(paths.logs, environment.environ, stderr=log_stderr)

    def current_settings() -> Settings:
        return settings or Settings.from_env(environment.environ)

    ops = Operations(paths, environment, log, current_settings)
    # Render Layout's print page (docs/editors/layout-editor/running-and-rendering.md#rendering).
    ops.print_base, ops.print_port = rendering.print_address(os.environ)
    ops.registry = registry
    # Descriptions say where relative paths start (docs/graph/nodes/input-widgets.md#paths).
    registry.files = str(paths.files)
    library = ops.library
    ops.seed_defaults(first_start)

    def run_env() -> RunEnv:
        return RunEnv(
            files=paths.files,
            settings=ops.settings(),
            tmp_root=getattr(app.state, "tmp", None),
            ops=ops,
        )

    cache = ResultCache(file_size=ops.kept_size)

    def queue_rules() -> QueueRules:
        s = current_settings()
        return QueueRules(s.run_max_wait, s.run_pass_limit, s.light_runs)

    runs = RunManager(run_env, cache, log, queue_rules)
    ops.runs, ops.cache = runs, cache
    hub = Hub(runs.summaries)
    log.listeners.add(lambda entry: hub.publish({"type": "log", "entry": entry}))
    runs.listeners.add(hub.queue_changed)
    ops.listeners.add(hub.publish)
    # The account (docs/architecture/sign-in/README.md). Its setup code goes to the machine's log
    # alone: only someone who can read it there can make the account.
    account = Account(paths.account)
    setup_code = SetupCode(
        lambda code: log.machine(
            f"JIG's setup code is {code}: enter it in the editor to make JIG's account"
        )
    )

    def account_changed() -> None:
        # `jig reset-password --authenticator`: the next sign-in sets one up, with a new code.
        if account.needs_setup():
            setup_code.renew()

    account.listeners.add(account_changed)

    # The secrets are sealed with the account's data key, and opened with it once the password
    # is given after a start (docs/architecture/sign-in/secrets.md#secrets).
    def keyed(key: bytes | None) -> None:
        for name in environment.use_key(key):
            log.warning(
                f"The secret {name} couldn't be opened with this account's key, and was removed: "
                "enter it again in Preferences › Environment",
                source="jig",
            )
        ops.ssh_keys_keyed(key)  # after: the agent is brought in step once the key is here

    environment.sealing = lambda: account.exists
    account.keyed.add(keyed)
    # A new recovery key makes a new data key, and the secrets are sealed again with it.
    resealing = (environment.reseal, ops.reseal_projects, ops.reseal_accounts, ops.reseal_mcp)
    account.resealing.update((*resealing, ops.reseal_ssh_keys))
    # Sign-in (docs/architecture/sign-in/sessions.md#sessions), read at start: the system's
    # environment alone sets it, so no workflow can turn it off.
    authentication = (
        AUTHENTICATION if AUTHENTICATION is not None else gate.turned_on(environment.inherited)
    )
    sessions = Sessions(paths.sessions)
    # `jig reset-password` changed it: everyone signs in again.
    account.listeners.add(sessions.end_all)
    tokens = Tokens(account)

    async def sweep_images() -> None:
        while True:
            try:
                sweeps = (ops.sweep_images, ops.sweep_media, ops.sweep_mcp_audio, ops.sweep_spoken)
                sweeps += (ops.sweep_music, ops.sweep_tensors, ops.sweep_geometry)
                sweeps += (ops.sweep_materials, ops.sweep_deleted_kept, ops.sweep_trash)
                for sweep in sweeps:
                    await sweep()
                ops.sweep_uploads()
            except Exception as e:  # a sweep that fails is tried again next time
                log.warning(
                    f"Sweeping the cache's references and uploads failed: {e}",
                    source="jig",
                )
            await asyncio.sleep(IMAGE_SWEEP_SECONDS)

    async def watch_account() -> None:
        """A reset on the machine seen within moments, not at the next request: a look is a stat
        while nothing changed, and a change ends the sessions, closing their sockets."""
        while True:
            with contextlib.suppress(Exception):
                account.data()
            await asyncio.sleep(ACCOUNT_LOOK_SECONDS)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # This process's scratch folder; others sharing the cache keep theirs.
        app.state.tmp = Path(tempfile.mkdtemp(prefix=f"{os.getpid()}-", dir=paths.tmp))
        handler = log.handler()
        logging.getLogger().addHandler(handler)
        log.info(
            f"JIG {VERSION} ({BUILD}) started" if BUILD else f"JIG {VERSION} started", source="jig"
        )
        if not authentication and AUTHENTICATION is None:  # tests' own aside
            log.warning(
                "Sign-in is off (JIG_AUTHENTICATION=0): anyone who reaches JIG can use it",
                source="jig",
            )
        if warning := proxies_warning(environment.environ):
            log.warning(warning, source="jig")
        # With no account, the code setup asks for, written to the log at each start.
        if account.needs_setup():
            setup_code.renew()
        # The key file unlocks the secrets before start-up triggers and schedules need them.
        if unlocked := key_file.unlock(account, environment.inherited):
            if unlocked[0]:
                ops.security.note("secrets_unlocked", unlocked[1])
            else:
                log.warning(unlocked[1], source="jig")
        # Helpers a killed engine left running (on macOS) end before the database's server starts.
        await helpers.setup(paths.helpers)
        # The database's lock first: a second engine finds it busy; start-up triggers can use it.
        await ops.database.open()
        # Chats' pictures nothing shows any more go, as agents' and dashboards' did above.
        with contextlib.suppress(database.DatabaseError):
            await ops.chats.sweep()
        # Chats from before branches get theirs, once (docs/ai/context.md#history-as-a-graph).
        with contextlib.suppress(database.DatabaseError):
            await ops.chats.link()
        await ops.sweep_zone_state()  # of workflows deleted while it couldn't be dropped
        await ops.start_ssh_agent()  # the SSH keys lent, once unlocked (ssh-keys.md#the-agent)
        # Start-up triggers fire and missed schedules are handled, then the schedules run.
        ops.automations.start()
        # The cache's images and Media nothing uses go after an hour; at start-up, nothing does.
        sweeping = asyncio.create_task(sweep_images())
        watching = asyncio.create_task(watch_account())
        # Chats are embedded for search as they're saved, and the rest while nothing runs.
        embedding = asyncio.create_task(ops.embed_chats())
        # Subscribed calendars are fetched when they're due (docs/communication/calendar/README.md).
        refreshing = asyncio.create_task(ops.refresh_calendars())
        # Reminders and Calendar event triggers fire as they come, missed ones found first.
        reminding = asyncio.create_task(ops.watch_calendars())
        # Tasks coming due are announced for the tray (docs/editors/window/tray.md).
        noticing = asyncio.create_task(ops.watch_notifications())
        # Accounts' calendars are synced when due, and a change made in JIG sent at once.
        syncing = asyncio.create_task(ops.sync_account_calendars())
        # Accounts' mail is indexed, the Inbox watched, and Mail received triggers know when the
        # engine started (docs/communication/mail/servers-and-syncing.md#syncing).
        ops.mail_triggers  # noqa: B018
        mailing = asyncio.create_task(ops.sync_mail_accounts())
        # Things are linked in the database as they change (docs/architecture/database/README.md).
        linking = asyncio.create_task(ops.link_things())
        ops.start_watching()  # changes made outside JIG: docs/architecture/file-watching.md
        # File changed triggers find what changed while JIG was down, then watch their folders.
        await ops.start_file_triggers()
        await ops.start_public(environment.environ)  # docs/library/sites/public-server.md
        posting = asyncio.create_task(ops.watch_posts())  # docs/library/sites/posts.md
        taking = asyncio.create_task(ops.watch_forms())  # docs/library/sites/forms.md#forms
        try:
            yield
        finally:
            tasks = (sweeping, embedding, refreshing, reminding, noticing, syncing, mailing)
            for task in (*tasks, linking, posting, taking, watching):
                task.cancel()
                # One that failed doesn't stop the rest shutting down.
                with contextlib.suppress(asyncio.CancelledError, Exception):
                    await task
            await ops.automations.stop()
            await ops.deleted_kept_written()  # a deletion's copy, so it can be undone after this
            await ops.stop_file_triggers()
            await asyncio.to_thread(ops.stop_watching)
            await ops.database.close()
            await ops.terminals.close_all()
            await ops.stop_model_downloads()
            await ops.stop_containers()
            await ops.stop_runtimes()
            await ops.stop_public()
            await ops.stop_mcp()
            await ops.stop_ssh_agent()
            flush_live()  # a Live run's line still waiting for its area to settle
            ops.untrusted.flush()  # what chats read, still waiting to be written
            ops.counts.flush()  # mail and paid services' use, likewise
            log.info("JIG stopped", source="jig")
            logging.getLogger().removeHandler(handler)
            shutil.rmtree(app.state.tmp, ignore_errors=True)
            if log.files:
                log.files.close()

    dev_editor = (os.environ.get("JIG_DEV_EDITOR") or "").rstrip("/")
    # The API's page loads Swagger UI from a CDN, so it's there only while developing, and Redoc
    # not at all (docs/architecture/api.md); the description it reads stays, signed in.
    app = FastAPI(
        title="JIG",
        docs_url="/api/docs" if dev_editor else None,
        redoc_url=None,
        swagger_ui_oauth2_redirect_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.paths = paths
    app.state.cache = cache
    app.state.log = log
    app.state.runs = runs
    app.state.environment = environment
    app.state.library = library
    app.state.ops = ops
    app.state.account = account

    add_routes(
        app,
        Engine(
            ops=ops,
            paths=paths,
            runs=runs,
            log=log,
            hub=hub,
            library=library,
            registry=registry,
            current_settings=current_settings,
            account=account,
            setup_code=setup_code,
            sessions=sessions,
            tokens=tokens,
            authentication=authentication,
        ),
    )

    def client_header(inner):
        """Note which editor tab a request came from (`CLIENT`), and its window's project and
        collection (`PLACE`), for the causes of changes."""

        async def asgi(scope, receive, send):
            if scope["type"] == "http":
                headers = dict(scope.get("headers") or [])
                client = headers.get(b"x-jig-client", b"").decode("latin-1")[:64] or None
                place = {
                    k: v
                    for k in ("project", "collection")
                    if (v := headers.get(b"x-jig-" + k.encode(), b"").decode("latin-1")[:64])
                }
                token, placed = CLIENT.set(client), PLACE.set(place or None)
                try:
                    return await inner(scope, receive, send)
                finally:
                    CLIENT.reset(token)
                    PLACE.reset(placed)
            return await inner(scope, receive, send)

        return asgi

    app.add_middleware(lambda inner: client_header(inner))
    # Then a session, after the checks below (docs/architecture/sign-in/sessions.md#sessions).
    # Wrong API tokens refused by address, and a request over plain HTTP from another machine
    # told of once (docs/architecture/safeguards/automated-attacks.md).
    security = ops.security
    token_tries = TokenTries(on_wrong=security.wrong_tokens, on_flood=security.tokens_flood)
    app.state.gate = Gate(
        account,
        sessions,
        tokens,
        authentication,
        ops.passes,
        token_tries,
        security.plain_http,
        files=paths.files,
    )
    app.add_middleware(lambda inner: app.state.gate.middleware(inner))
    # Bodies counted as they come, before the gate lets setup and sign-in through.
    app.add_middleware(lambda inner: bodies.limited(inner))
    # Refuse requests for names JIG doesn't answer to, and changes from other sites' pages
    # (docs/architecture/deployment/access.md#access).
    app.state.access = Access(environment.environ, EXTRA_HOSTS)
    app.add_middleware(lambda inner: app.state.access.middleware(inner))

    # A peer that sent a proxy's headers JIG doesn't believe from it, for Preferences › Account.
    app.state.untrusted_proxy = None

    def untrusted(peer: str) -> None:
        app.state.untrusted_proxy = peer
        log.warning(untrusted_warning(peer), source="jig")

    # Then the client's address and scheme from a proxy in front, if it's trusted; the log says
    # once when one that isn't sends them.
    app.add_middleware(lambda inner: proxied(inner, environment.environ, untrusted))
    # Around everything: what's sent can't be framed by another site, nor read as another type.
    app.add_middleware(lambda inner: framed(inner))

    if dev_editor:
        # Developing: send pages to the dev server, which has the editor as it is now, rather
        # than serving a build from before the last change.
        @app.get("/{path:path}", include_in_schema=False)
        def to_dev_editor(path: str, request: Request) -> Response:
            if path == "api" or path.startswith("api/"):
                raise APIError(404, "Not Found")
            query = f"?{request.url.query}" if request.url.query else ""
            return RedirectResponse(f"{dev_editor}/{path}{query}", status_code=307)

        return app

    if static_dir is None:
        static_dir = version.editor()
    if (static_dir / "index.html").is_file():
        app.mount("/", SPAStaticFiles(directory=static_dir, html=True), name="editor")

    return app
