"""Tests start with no default content unless they ask for it (docs/library/sharing/README.md)."""

from pathlib import Path

import pytest

from jig import sharing
from jig.themes import store


@pytest.fixture(autouse=True)
def no_defaults(tmp_path_factory, monkeypatch):
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", tmp_path_factory.mktemp("no-defaults"))
    # The built-in themes are the app's, but a test that lists assets expects its own alone;
    # test_themes.py puts them back.
    monkeypatch.setattr(store, "BUILT_IN", tmp_path_factory.mktemp("no-themes"))


@pytest.fixture(autouse=True)
def protect_home(monkeypatch):
    """Tests run on the developer's machine: nothing they do removes its home folder
    (files.protecting_home)."""
    monkeypatch.setenv("JIG_PROTECT_HOME", "1")


@pytest.fixture(autouse=True)
def agent_places(monkeypatch):
    """JIG's ssh-agent keeps its socket, and the start-up sweep looks, only in a folder of the
    test's own, never the user's runtime folder or the system's temporary folder: a new one in
    the temporary folder, whose path stays short enough for a socket (`ssh/agent.py`)."""
    import shutil
    import tempfile

    from jig.ssh import agent

    place = tempfile.mkdtemp(prefix="jig-test-")
    monkeypatch.setattr(agent, "places", lambda: [place])
    yield
    shutil.rmtree(place, ignore_errors=True)


@pytest.fixture(autouse=True)
def no_docker(monkeypatch):
    """No test sees the machine's own Docker or Podman: every place a socket may be is empty,
    JIG isn't in a container, and a request that got past them reaches a stand-in that fails
    rather than a socket. Tests of containers give their own (test_containers.py)."""
    import httpx2

    from jig.containers import client, discovery, own

    def unreached(request):
        raise AssertionError(f"a test reached for Docker's socket: {request.url}")

    monkeypatch.setattr(discovery, "probe", lambda path: "missing")
    monkeypatch.setattr(own, "hints", lambda: own.Hints(None, "test-host", False))
    monkeypatch.setattr(client, "TRANSPORT", httpx2.MockTransport(unreached))


@pytest.fixture(autouse=True)
def accounts_offline(monkeypatch):
    """No test reaches a service's server through the accounts' client: a Standard account's
    servers aren't looked for on the network (example.com, Thunderbird's ISPDB), as each request
    fails as if nothing answered. Tests of discovery, CalDAV, Graph and JMAP give their own
    transport (test_accounts.py, test_mail_accounts.py)."""
    import httpx2

    from jig.accounts import http

    def refused(request):
        raise httpx2.ConnectError(f"a test reached for the network: {request.url}", request=request)

    monkeypatch.setattr(http, "TRANSPORT", httpx2.MockTransport(refused))


@pytest.fixture(autouse=True)
def mail_held(monkeypatch):
    """Mail's loop never reaches an account's server in a test: tests sync by calling
    `_mail_due` or `sync_mail` (test_mail_sync.py)."""
    import asyncio

    from jig.operations.mail_sync import MailSyncOps

    async def held(self) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(MailSyncOps, "sync_mail_accounts", held)


@pytest.fixture(autouse=True)
def docs_not_embedded(monkeypatch):
    """JIG's docs aren't embedded by the embedding loop in a test, which would embed every page
    once a test sets an embedding model; test_doc_search.py embeds a small set of its own."""
    from jig.operations.doc_search import DocSearchOps

    async def none(self) -> int:
        return 0

    monkeypatch.setattr(DocSearchOps, "_embed_docs", none)


@pytest.fixture(autouse=True)
def quick_passwords(monkeypatch):
    """The account's scrypt at a cost a test can afford: 1 MiB rather than 128."""
    from jig.account import keys

    monkeypatch.setattr(keys, "WORK_FACTOR", 10)


@pytest.fixture(autouse=True)
def test_client_host(monkeypatch):
    """The test client sends `Host: testserver`; the engine answers only names it knows
    (docs/architecture/deployment/access.md#access)."""
    from jig import app

    monkeypatch.setattr(app, "EXTRA_HOSTS", ("testserver",))


@pytest.fixture(autouse=True)
def signed_in(monkeypatch):
    """Sign-in is off for tests of everything else; test_sessions.py turns it on
    (docs/architecture/sign-in/README.md)."""
    from jig import app

    monkeypatch.setattr(app, "AUTHENTICATION", False)


@pytest.fixture(autouse=True)
def ollama_found(monkeypatch):
    """Every test starts as an install with an Ollama connection, which the tests mock
    (`providers.ollama.TRANSPORT`): a first start finds it, as one with OLLAMA_HOST set does.
    `test_connections.py` tries a real first start, with `found` as it was imported."""
    from jig.providers import connections

    monkeypatch.setattr(connections.Connections, "found", lambda self: list(connections.EARLIER))


@pytest.fixture(autouse=True)
def no_gpu(monkeypatch):
    """Tests run on the developer's machine: its GPU, driver and memory aren't read (no
    `nvidia-smi`), so what loads and fits is the same anywhere: no GPU, and 32 GB of system
    memory free. A test that wants others patches `hardware.gpus` (test_demand.py),
    `hardware.nvidia` or `hardware.memory`."""
    from jig import hardware

    gb = 1 << 30
    monkeypatch.setattr(hardware, "gpus", lambda: [])
    monkeypatch.setattr(hardware, "nvidia", lambda: None)
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 64 * gb, "available": 32 * gb})
    monkeypatch.setattr(hardware, "gpu_processes", lambda: {})


@pytest.fixture(autouse=True)
def entered():
    """The test clients a test entered by hand (`helpers.ENTERED`) left once it's done, so their
    apps stop and close what they opened: file watchers, the database, threads."""
    yield
    from helpers import ENTERED

    while ENTERED:
        ENTERED.pop().__exit__(None, None, None)


SURREALDB = Path(__file__).resolve().parents[2] / ".surrealdb"
# The last 2.x, for moving data 2.x wrote (`database/moving.py`).
SURREALDB_2 = SURREALDB.with_name(".surrealdb-2")


@pytest.fixture(autouse=True)
def shared_surrealdb(monkeypatch):
    """JIG's own database server installed once, in the repository's ignored `.surrealdb/`, for
    every test (and scratch engine, `scripts/scratch-env.mjs`) rather than in each scratch
    folder, and the last 2.x in `.surrealdb-2/`: the first run that needs one downloads it
    (docs/architecture/database/server.md#jigs-own-server)."""
    from jig.database import releases

    def shared(release):
        return SURREALDB if release is releases.CURRENT else SURREALDB_2

    def installed(_folder, release=releases.CURRENT):
        return INSTALLED(shared(release), release)

    def install(_folder, release=releases.CURRENT):
        return INSTALL(shared(release), release)

    monkeypatch.setattr(releases, "installed", installed)
    monkeypatch.setattr(releases, "install", install)


def _installers():
    from jig.database import releases

    return releases.installed, releases.install


# The releases' own, for the tests of installing (test_database_server.py).
INSTALLED, INSTALL = _installers()
