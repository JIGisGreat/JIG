"""Engine settings (docs/architecture/deployment/settings.md#settings). For now they come from
environment variables only."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import urlsplit

OLLAMA_DEFAULT_PORT = 11434


def ollama_url(value: str | None) -> str:
    """Read OLLAMA_HOST the way Ollama does: `host`, `host:port` or a URL. Without a scheme
    the port defaults to 11434; with one, to the scheme's own port."""
    value = (value or "").strip() or "127.0.0.1"
    has_scheme = "://" in value
    parts = urlsplit(value if has_scheme else f"http://{value}")
    host = parts.hostname or "127.0.0.1"
    if host == "0.0.0.0":  # a listen address: connect to this machine
        host = "127.0.0.1"
    if ":" in host:
        host = f"[{host}]"
    port = parts.port or (None if has_scheme else OLLAMA_DEFAULT_PORT)
    path = parts.path.rstrip("/")
    return f"{parts.scheme}://{host}{f':{port}' if port else ''}{path}"


def _number(value: str | None, default: float, low: float = 0) -> float:
    try:
        n = float(value) if value not in (None, "") else default
    except ValueError:
        return default
    return max(low, n)


@dataclass(frozen=True)
class Settings:
    ollama_host: str
    # The run queue (docs/graph/execution/run-queue.md#run-priority): seconds a background run may
    # wait before it goes ahead of interactive ones, times a slow run may be passed by quick ones,
    # and light runs allowed beside a slow one.
    run_max_wait: float = 300.0
    run_pass_limit: int = 3
    light_runs: int = 1
    # The database (docs/architecture/database/README.md): empty for JIG's own server over
    # `data/database`, or a SurrealDB server's address, with a user and password.
    database_url: str = ""
    database_user: str = ""
    database_password: str = ""
    # Where JIG's own server's program is installed, empty for `data/runtimes/surrealdb`
    # (docs/architecture/database/server.md#jigs-own-server): the image's, and tests' shared one.
    surrealdb_dir: str = ""
    # Agents' tool calls with side effects (docs/ai/tools/approving.md): the setting
    # for tools that don't choose their own (ask | once | never), and how long an unanswered
    # question waits before it counts as denied.
    tool_approval: str = "ask"
    approval_timeout: float = 3600.0
    # Ollama runs on the engine's machine, so its GPU memory is that machine's
    # (docs/editors/agents.md#sidebar-n). Unset: when OLLAMA_HOST is this machine.
    ollama_local: bool = True
    # What something marked as an asset gets for the metadata its mark doesn't give
    # (docs/library/assets.md#defaults): Preferences › Save & Load's Author, Licence and Copyright.
    asset_author: str = ""
    asset_licence: str = ""
    asset_copyright: str = ""
    # Web Search's provider (docs/nodes/web.md#search-providers): searxng, tavily or duckduckgo,
    # empty for the one set up (`search.provider`); a SearXNG server, and a Tavily API key.
    search_provider: str = ""
    searxng_url: str = ""
    tavily_api_key: str = ""
    # Seconds a model on this machine stays loaded once unused, 0 until another needs its room
    # (docs/ai/models/runtime.md#loading-by-demand): Preferences' Keep Models Loaded.
    keep_loaded: float = 300.0
    # The most context a model on this machine is loaded with when no call sets one, 0 for the
    # most that fits (docs/ai/context.md#the-context-window): Preferences' Context When Not Set.
    default_context: int = 0
    # Days a chat's branch is kept once it stops being shown, 0 until the chat is deleted
    # (docs/ai/context.md#branches): Preferences' Keep Old Branches.
    keep_branches: float = 30.0
    # Watched files and folders looked at every second rather than notified, read once as the
    # engine starts (docs/architecture/file-watching.md#how).
    watch_polling: bool = False
    # The longest timeout the Containers editor's Run tab takes, in seconds, 0 for no cap
    # (docs/editors/containers/logs-and-console.md#the-run-tab): Preferences' Longest Run Timeout.
    container_run_most: float = 86400.0

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        return cls(
            ollama_host=ollama_url(env.get("OLLAMA_HOST")),
            run_max_wait=_number(env.get("JIG_RUN_MAX_WAIT"), 300.0),
            run_pass_limit=int(_number(env.get("JIG_RUN_PASS_LIMIT"), 3)),
            light_runs=int(_number(env.get("JIG_LIGHT_RUNS"), 1)),
            database_url=(env.get("JIG_DATABASE_URL") or "").strip(),
            database_user=(env.get("JIG_DATABASE_USER") or "").strip(),
            database_password=env.get("JIG_DATABASE_PASSWORD") or "",
            surrealdb_dir=(env.get("JIG_SURREALDB_DIR") or "").strip(),
            tool_approval=_approval(env.get("JIG_TOOL_APPROVAL")),
            approval_timeout=_number(env.get("JIG_APPROVAL_TIMEOUT"), 3600.0, 1),
            ollama_local=_local(env.get("JIG_OLLAMA_LOCAL"), ollama_url(env.get("OLLAMA_HOST"))),
            asset_author=(env.get("JIG_ASSET_AUTHOR") or "").strip(),
            asset_licence=(env.get("JIG_ASSET_LICENCE") or "").strip(),
            asset_copyright=(env.get("JIG_ASSET_COPYRIGHT") or "").strip(),
            search_provider=(env.get("JIG_SEARCH_PROVIDER") or "").strip().lower(),
            searxng_url=(env.get("JIG_SEARXNG_URL") or "").strip(),
            tavily_api_key=(env.get("JIG_TAVILY_API_KEY") or "").strip(),
            keep_loaded=_number(env.get("JIG_KEEP_LOADED"), 300.0),
            default_context=int(_number(env.get("JIG_DEFAULT_CONTEXT"), 0)),
            keep_branches=_number(env.get("JIG_KEEP_BRANCHES"), 30.0),
            watch_polling=_on(env.get("JIG_WATCH_POLLING")),
            container_run_most=_number(env.get("JIG_CONTAINER_RUN_MOST"), 86400.0),
        )


APPROVALS = ("ask", "once", "never")


def _approval(value: str | None) -> str:
    v = (value or "").strip().lower()
    return v if v in APPROVALS else "ask"


def _on(value: str | None) -> bool:
    return (value or "").strip().lower() in ("1", "true", "yes", "on")


def _local(value: str | None, host: str) -> bool:
    v = (value or "").strip().lower()
    if v in ("1", "true", "yes", "on"):
        return True
    if v in ("0", "false", "no", "off"):
        return False
    return is_loopback(urlsplit(host).hostname or "")


def is_loopback(hostname: str) -> bool:
    """Whether a host name is this machine's."""
    return hostname in ("127.0.0.1", "localhost", "::1")
