"""What every part of `Operations` shares: causes and errors, the stores and services it
holds, and recording and announcing a change (docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Collection, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from .. import (
    accounts,
    agents,
    automations,
    chats,
    dashboards,
    database,
    files,
    fonts,
    layouts,
    media,
    old_names,
    process,
    projects,
    prompts,
    providers,
    rendering,
    runtimes,
    saved_workspaces,
    sharing,
    sites,
    themes,
)
from ..asset_libraries import Shelves
from ..chats.titles import chat_title
from ..context import CLIENT as CLIENT
from ..context import PLACE
from ..environment import Environment
from ..images import Images
from ..library import Library
from ..log import EngineLog
from ..messages import Value
from ..paths import Paths
from ..runtimes import pytorch
from ..security import SecurityLog
from ..settings import Settings
from ..storage import ReadCache, WorkflowStore, pictures_named
from ..tasks import TaskStore
from ..tensors import Tensors
from ..zone_state import ZoneStateStore

# The parts raise operations' errors from here.
from . import own_files
from .errors import Failed as Failed
from .errors import Invalid as Invalid
from .errors import Locked as Locked
from .errors import NotFound as NotFound
from .errors import Taken as Taken
from .errors import Unavailable as Unavailable
from .errors import Unsent as Unsent
from .errors import WrongPassphrase as WrongPassphrase
from .errors import WrongType as WrongType

if TYPE_CHECKING:
    from ..cache import ResultCache
    from ..registry import Registry
    from ..runs import RunManager

# Who or what asked for an operation. The user (through the UI or the API), or a run's node:
# {"kind": "run", "run": id, "workflow": {"id", "name"}, "node": path, "label": node name}.
Cause = dict[str, Any]


def user() -> Cause:
    client = CLIENT.get()
    return {"kind": "user", **({"client": client} if client else {}), **(PLACE.get() or {})}


def by_run_or_agent(cause: Cause | None) -> bool:
    """Whether a run or an agent asked rather than the user, for what only the user may do
    (docs/architecture/sign-in/account.md#operations). No cause is the engine itself."""
    return cause is not None and cause.get("kind") != "user"


def describe(cause: Cause) -> Cause:
    """The cause with a `text` for Info and the engine log."""
    if cause.get("kind") != "run":
        texts = {"jig": "JIG", "outside": "outside JIG", "visitor": "a visitor to a site"}
        return {**cause, "text": texts.get(str(cause.get("kind")), "you")}
    wf = (cause.get("workflow") or {}).get("name") or "a workflow"
    label = cause.get("label")
    return {**cause, "text": f"“{wf}” › {label}" if label else f"“{wf}”"}


ChangeListener = Callable[[dict[str, Any]], None]


# ── Helpers for agents and chats ──────────────────────────────────────────────

# What an agent is sent when it's asked to do a task assigned to it
# (docs/automation/tasks.md#doing-a-task).
TASK_MESSAGE = (
    "Please do this task: {title}\n\n{notes}\n\nIts id is {task}. When it's done, mark it "
    "complete with Complete Task, and tell me what you did."
)
# How deep agents may ask other agents (an Agent Tool inside an Agent Tool…).
MAX_AGENT_DEPTH = 4


def _first_error(e: ValidationError) -> Value:
    return automations.validation_message(e)


def _title(text: str) -> str:
    """A new chat's title: its first message, as a title is kept (`chat_title`) and cut short."""
    line = chat_title(text, suggested=True)
    return line if len(line) <= 60 else line[:59].rstrip() + "…"


def _os_message(e: Exception) -> str:
    """`[Errno 2] No such file or directory: 'x'` → `No such file or directory: x`."""
    if isinstance(e, OSError) and e.strerror and e.filename:
        return f"{e.strerror}: {e.filename}"
    return str(e)


class OperationsBase:
    """The state every part reaches through `self`, and `_done` / `_changed`. Each domain's
    operations are a class over this one; `Operations` joins them."""

    def __init__(
        self,
        paths: Paths,
        environment: Environment,
        log: EngineLog,
        settings: Callable[[], Settings],
    ):
        self.paths = paths
        self.environment = environment
        self.log = log
        # Preferences' settings, the engine's own: what a project can't override (the queue,
        # the database, models loaded on this machine). Everything a run reads is `settings()`.
        self.engine_settings = settings
        # The security log (docs/architecture/safeguards/automated-attacks.md#the-security-log),
        # written by the account's endpoints and `trust_signer` alone, never by an operation.
        self.security = SecurityLog(log, paths.logs)
        self.store = WorkflowStore(paths.workflows)
        # Prompts (docs/ai/prompts.md): the library links them like groups.
        self.prompts = prompts.PromptStore(paths.prompts)
        self.library = Library(self.store, paths.catalogues, self.prompts)
        # References (docs/graph/images/image-values.md#references) and Media's browser proxies.
        self.images = Images(paths.images, paths.image_resources)
        self.recipes = media.Recipes(paths.media)
        self.tensors = Tensors(paths.tensors)
        self.proxies = media.Proxies(paths.proxies)
        # The keys each workflow, prompt or skill file names (`resource_users`), until it changes.
        self.file_keys: ReadCache[set[str]] = ReadCache()
        # Set once the queue and the cache exist (they need the operations for their runs).
        self.runs: RunManager | None = None
        self.cache: ResultCache | None = None
        self.listeners: set[ChangeListener] = set()
        self.defaults = sharing.Defaults(sharing.DEFAULTS_DIR, paths.defaults_state)
        where = (paths.settings, sharing.DEFAULTS_DIR, paths.cache / "library-copies")
        self.library.shelves = Shelves(*where, paths.trusted_signers, self._shelf_vet)
        # Shell sessions for the Terminal (docs/editors/terminal.md).
        self.terminals = process.Terminals(environment.environ, lambda: self._changed("terminals"))
        # The node types, for compiling runs; set by the app.
        self.registry: Registry | None = None
        # Automations and their schedules (docs/automation/automations.md); started by the app.
        self.automations = automations.Scheduler(
            paths.automations,
            paths.automation_state,
            lambda a, t, event, **kw: self.fire_automation(a, t, event, **kw),
            on_missed=self.missed_schedule,
        )
        # Task lists (docs/automation/tasks.md).
        self.tasks = TaskStore(paths.tasks)
        # The database (docs/architecture/database/README.md); opened by the app.
        self.database = database.Database(
            paths.database,
            paths.database_lock,
            self.engine_settings,
            paths.runtimes / "surrealdb",
            paths.database_password,
        )
        # JIG's own server installed, or not, in the background: the editors read it again.
        self.database.settled = lambda: self._changed(
            "database", database=database.USER, action="settled"
        )
        # Agents, skills and chats (docs/ai/agents/README.md, docs/ai/skills/README.md).
        self.agents = agents.AgentStore(paths.agents)
        self.agents.sweep()
        # Widgets' folder from before F20d is layouts' (`old_names.py`).
        old_names.moved(paths.data / old_names.OLD_KIND, paths.layouts)
        # Dashboards (docs/editors/dashboard/README.md).
        self.dashboards = dashboards.DashboardStore(paths.dashboards)
        self.dashboards.sweep()
        # The window's background pictures (docs/editors/window/backgrounds.md), and assets'
        # previews (docs/library/assets.md#previews), kept for undo until nothing names them.
        self._sweep_backgrounds()
        self._sweep_previews()
        # Layouts (docs/editors/layout-editor/README.md), saved workspaces (docs/library/assets.md).
        self.layouts = layouts.LayoutStore(paths.layouts)
        self.workspaces = saved_workspaces.WorkspaceStore(paths.workspaces)
        # Themes (docs/library/themes.md), the built-in ones besides.
        self.themes = themes.ThemeStore(paths.themes)
        # Fonts (docs/library/fonts.md), files beside them; sites (docs/library/sites/README.md).
        self.fonts = fonts.FontStore(paths.fonts)
        self.sites = sites.SiteStore(paths.sites, paths.public)
        # Projects and collections (docs/library/projects.md).
        self.projects = projects.ProjectStore(paths.projects)
        # Their settings, laid over Preferences' for whoever asks in one (`environ`, `settings`).
        self.overrides = projects.Overrides(self.projects, environment)
        # The services models run on and the user's accounts on others, saved with the variables.
        self.connections = providers.Connections(paths.settings, environment.environ)
        self.accounts = accounts.Accounts(paths.settings, environment)
        # JIG's own runtimes (docs/ai/models/runtime.md): llama.cpp and its workers, and
        # PyTorch's for image models, each over its folder and the models it runs.
        environ, changed = (lambda: environment.environ), (lambda: self._changed("runtimes"))
        self.runtime = runtimes.Runtime(
            paths.runtimes / runtimes.NAME, paths.language_models, environ, changed
        )
        self.pytorch = pytorch.PyTorch(
            paths.runtimes / pytorch.NAME, paths.models, environ, changed
        )
        # Chromium, kept open between renders to draw layouts, and the print page's one-time passes
        # (docs/editors/layout-editor/running-and-rendering.md#rendering).
        self.chromium = rendering.Chromium(paths.runtimes / rendering.NAME, environ)
        self.renderer = rendering.Renderer(self.chromium.executable)
        self.chromium.on_replace = self.renderer.stop
        self.passes = rendering.Passes()
        # The model store's downloads under way or stopped this session, by model (`store.py`).
        self._downloads: dict[str, Any] = {}
        # What a provider says of each model version's shape, by digest (`model_info`).
        self._model_shapes: dict[str, dict[str, Any]] = {}
        # Each connection's models as last listed, by id: what it was listed as (its address and
        # key), when, and the models or the error (`_listed`).
        self._model_lists: dict[str, tuple[Any, float, Any]] = {}
        self.skills = agents.SkillStore(paths.skills)
        self.chats = chats.ChatStore(self.database, paths.chats)
        # Zone state, kept between runs (docs/graph/zones/kinds.md#state).
        self.zone_state = ZoneStateStore(self.database)
        # The turn running in each chat: {"run", "reply_node", "message"}, by chat id.
        self.turns: dict[str, dict[str, Any]] = {}
        # Tool calls waiting for the user, by id; and the tools allowed for the rest of a chat
        # (Ask Once Per Chat), as (scope, tool key), while the engine runs.
        self.approvals: dict[str, agents.Approval] = {}
        self.allowed: set[tuple[str, str]] = set()
        # What each chat or run has read from outside, the places each agent has sent to, the
        # files fetched from outside; and an Allow for This Chat given after reading, with how
        # much had been read then (docs/architecture/safeguards/untrusted-content.md).
        self.untrusted = agents.Untrusted(paths.untrusted)
        self.allowed_read: dict[tuple[str, str], int] = {}
        self.likeness_given: set[str] = set()  # pictures whose person agreed (`ask_likeness`)
        # When the newest run of each form with Keep Results to end was queued, by (dashboard,
        # placement): an older one ending after it changes nothing (`board_runs._results_of`).
        self.results_as_of: dict[tuple[str, str], float] = {}
        # Work that finishes after a run (saving a chat's reply).
        self.background: set[asyncio.Task] = set()

    if TYPE_CHECKING:
        # A part calls other parts' operations (a workflow's save updates the agents that use
        # it); they're on `self` once `Operations` joins the parts, which a type checker reading
        # one part can't see.
        def __getattr__(self, name: str) -> Any: ...

    # ── Shared ───────────────────────────────────────────────────────────────

    # Paths may be relative (to the files folder) or absolute, and `~` works: the same rules as
    # nodes' `ctx.path()` (docs/architecture/deployment/running.md#files-and-storage).

    def path(self, p: str | Path) -> Path:
        try:
            return files.resolve(self.paths.files, p)
        except ValueError as e:
            raise Invalid(str(e)) from e

    def _folder(self, folder: str | Path | None) -> Path | None:
        """A folder given as a path, None when it's empty."""
        return self.path(folder) if folder and str(folder).strip() else None

    def _keep_out(
        self, cause: Cause | None, *paths: Path | None, holding: bool = False, reading: bool = False
    ) -> None:
        """Refuse a run, an agent, an API token or the print page JIG's own files
        (`own_files.py`, docs/architecture/sign-in/account.md#operations). `holding`: a folder
        they're in too, for an operation that takes a folder whole. `reading`: only read, so the
        values JIG keeps for runs may be."""
        if own_files.held(cause):
            own_files.refuse(self.paths, self.environment.inherited, paths, holding, reading)

    # ── Settings, per project (docs/library/projects.md#settings) ────────────────
    # Read for whoever asks: a run in its project, a request in its window's. Never read a
    # setting from `os.environ` or `self.environment.environ`, which would ignore the project
    # (`test_project_settings.py` checks).

    def scope(self) -> str | None:
        """The key of the project settings are read in: the run's, or the window's."""
        return self.overrides.scope(PLACE.get())

    @contextmanager
    def scoped(self, project: str | None) -> Iterator[None]:
        """Read settings in `project`, or with None in none, whatever the window's is."""
        token = PLACE.set({"project": project} if project else {})
        try:
            yield
        finally:
            PLACE.reset(token)

    def environ(self) -> Mapping[str, str]:
        """The variables in the current project: Preferences', with the project's over them."""
        return self.overrides.environ(self.scope())

    def settings(self) -> Settings:
        """The settings in the current project, read from `environ()`."""
        found = self.overrides.get(self.scope())
        if found is None or not (found.variables or found.locked):
            return self.engine_settings()
        return Settings.from_env(self.environ())

    def _program_env(self) -> dict[str, str]:
        """What the programs nodes run get (Run Command, Python Script, Git, FFmpeg): the engine's,
        Preferences' and the project's variables, JIG's `SSH_AUTH_SOCK`, and its own ssh."""
        env = {**self.environ(), **self.ssh_agent_env()}
        return {**env, **self.ssh_config_env(env)}

    def _locked(self, name: str) -> bool:
        """A secret sealed until the password is given: the project's, or Preferences'."""
        found = self.overrides.get(self.scope())
        if found is not None and (name in found.locked or name in found.variables):
            return name in found.locked
        return self.environment.locked(name)

    def unlocked(self, name: str) -> None:
        """Refuse to read a sealed secret (docs/architecture/sign-in/secrets.md#secrets)."""
        if self._locked(name):
            raise Invalid(
                "The secrets are locked until someone signs in, so {name} can't be read yet",
                name=name,
            )

    def _changed(self, what: str, **fields: Any) -> None:
        event = {"type": "changed", "what": what, **fields}
        for listener in list(self.listeners):
            listener(event)

    def _sweep_backgrounds(self) -> None:
        """Delete the window's background pictures that neither the layout, a dashboard (an
        area widget's Editor Settings) nor a saved workspace names any more; they were kept only
        for undo."""
        folder = self.paths.backgrounds
        texts = [self.paths.layout, *sorted(self.paths.dashboards.glob("*.json"))]
        texts += sorted(self.paths.workspaces.glob("*.json"))
        used = pictures_named(folder, texts)
        if folder.is_dir():
            for f in folder.iterdir():
                if f.is_file() and f.name not in used:
                    f.unlink(missing_ok=True)

    @staticmethod
    def _by(cause: Cause | None) -> dict[str, Any]:
        """Who made a change, as a task's history records it."""
        return {k: v for k, v in describe(cause or user()).items() if k != "client"}

    def _window_of(self, cause: Cause) -> str | None:
        """The editor tab `cause` came from (docs/architecture/operations/window.md#show): the
        user's request's, or the run's, which is the request's that started it. None for an
        automation's run or a script's request."""
        if cause.get("kind") == "run":
            run = self.runs.get(str(cause.get("run") or "")) if self.runs else None
            return run.window if run is not None else None
        client = cause.get("client")
        return client if isinstance(client, str) and client else None

    def _done(self, message: str, cause: Cause | None, **fields: Any) -> None:
        """Record an operation in the log (and so in the files)."""
        self.log.info(message, by=describe(cause or user()), operation=True, **fields)

    def _asset_defaults(self, given: Collection[str] = ()) -> dict[str, str]:
        """Preferences' Author, Licence and Copyright for something being marked as an asset,
        for those its mark doesn't give (docs/library/assets.md#defaults). Only what's given
        counts, not what's empty: undoing Clear Asset gives every field, so it comes back as
        it was."""
        s = self.settings()
        found = {
            "author": s.asset_author,
            "licence": s.asset_licence,
            "copyright": s.asset_copyright,
        }
        return {k: v for k, v in found.items() if v and k not in given}

    def _marked(self, was: dict[str, Any] | None, mark: Any) -> dict[str, Any] | None:
        """An agent's, dashboard's or layout's asset metadata once `asset` is set to `mark`:
        false or None clears it, True marks it, an object marks it with that metadata
        (docs/library/assets.md#kinds). Becoming an asset, it gets the defaults."""
        if not mark:
            return None
        given = mark if isinstance(mark, dict) else {}
        fresh = self._asset_defaults(given) if was is None else {}
        return {**fresh, **(was or {}), **given}
