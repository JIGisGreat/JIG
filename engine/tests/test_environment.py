"""Environment variables set in Preferences, their API and nodes
(docs/architecture/deployment/settings.md#settings)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from test_activity import _client, activity
from test_operations import client, one

from jig.activity import SECRET
from jig.app import create_app
from jig.environment import Environment
from jig.operations import Invalid
from jig.paths import Paths
from jig.settings import Settings


def test_environment_changes_apply_and_persist(tmp_path):
    settings = tmp_path / "settings.json"
    environ = {"KEEP": "1", "DROP": "2", "OLLAMA_HOST": "a:1"}
    env = Environment(settings, environ)
    env.set("NEW", "x")
    env.set("OLLAMA_HOST", "b:2")
    env.remove("DROP")
    assert environ == {"KEEP": "1", "NEW": "x", "OLLAMA_HOST": "b:2"}
    assert Settings.from_env(environ).ollama_host == "http://b:2"
    by_name = {v["name"]: v for v in env.list()}
    assert by_name["KEEP"]["source"] == "system"
    assert by_name["NEW"]["source"] == "added"
    assert by_name["OLLAMA_HOST"] | {} == {
        "name": "OLLAMA_HOST",
        "value": "b:2",
        "source": "changed",
        "system": "a:1",
        "startup": False,
        "system_only": False,
        "restart": False,
        "secret": False,
        "marked": False,
        "locked": False,
    }
    assert by_name["DROP"]["source"] == "removed" and by_name["DROP"]["value"] is None

    # A new engine starts from the OS's environment and applies the saved changes again.
    fresh = {"KEEP": "1", "DROP": "2", "OLLAMA_HOST": "a:1"}
    Environment(settings, fresh)
    assert fresh == environ

    env.reset("OLLAMA_HOST")
    env.reset("DROP")
    env.remove("NEW")
    assert environ == {"KEEP": "1", "DROP": "2", "OLLAMA_HOST": "a:1"}
    assert "NEW" not in {v["name"] for v in env.list()}


def test_setting_the_systems_value_forgets_the_change(tmp_path):
    env = Environment(tmp_path / "settings.json", {"A": "1"})
    env.set("A", "2")
    assert env.set("A", "1")["source"] == "system"


def test_a_startup_variable_changed_takes_a_restart(tmp_path):
    env = Environment(tmp_path / "settings.json", {"JIG_LOG_KEEP": "1"})
    assert env.set("JIG_LOG_KEEP", "2")["restart"] is True
    assert env.set("OLLAMA_HOST", "x")["restart"] is False  # read when needed
    # Put back, it's what the engine runs with again.
    assert env.reset("JIG_LOG_KEEP")["restart"] is False
    # Saved before a start, it's what the engine started with.
    env.set("JIG_LOG_KEEP", "3")
    assert (
        Environment(tmp_path / "settings.json", {"JIG_LOG_KEEP": "1"}).describe("JIG_LOG_KEEP")[
            "restart"
        ]
        is False
    )


def test_environment_api(tmp_path):
    environ = {"JIG_PORT": "1"}
    client = _client(tmp_path, environ=environ)
    assert client.put("/api/environment/MY_KEY", json={"value": "v"}).json()["source"] == "added"
    assert environ["MY_KEY"] == "v"
    assert client.put("/api/environment/1BAD", json={"value": "v"}).status_code == 400
    variables = {v["name"]: v for v in client.get("/api/environment").json()["variables"]}
    assert variables["JIG_PORT"]["startup"] is True
    assert client.delete("/api/environment/MY_KEY").json()["value"] is None
    assert client.post("/api/environment/JIG_PORT/reset").json()["value"] == "1"
    messages = [e["message"] for e in client.get("/api/log").json()["entries"]]
    assert "Set the environment variable MY_KEY" in messages
    assert not any(m == "v" for m in messages)  # values aren't logged


def test_environment_nodes_never_log_values(tmp_path):
    env = {"OLD": "1"}
    c = client(tmp_path, env)
    done = one(c, "system.set_variable", {"name": "API_KEY", "value": "hunter2"}, "name")
    assert done["status"] == "succeeded" and env["API_KEY"] == "hunter2"
    written = "".join(p.read_text() for p in (tmp_path / "logs").iterdir())
    assert "hunter2" not in written
    # A secret linked on into the workflow's results is shown there, as the user wired it; the
    # node's own record still hides it.
    got = one(c, "system.get_variable", {"name": "API_KEY"}, "value")
    assert got["outputs"]["r"] == "hunter2"
    nodes = [r for r in activity(tmp_path) if r["kind"] == "node"]
    assert any(r["type"] == "system.set_variable" and r["inputs"]["value"] == SECRET for r in nodes)
    assert any(
        r["type"] == "system.get_variable" and r["outputs"]["value"] == SECRET for r in nodes
    )
    one(c, "system.remove_variable", {"name": "OLD"}, "name")
    assert "OLD" not in env


def test_what_loads_code_or_redirects_connections_is_the_users(tmp_path):
    """A run or an agent can't set a loader's, a proxy's, a certificate's or Ollama's variable, in
    Preferences or its project; the user still can (QA-8)."""
    app = create_app(paths=Paths.under(tmp_path), environ={}, log_stderr=False)
    with TestClient(app) as c:
        ops = app.state.ops
        run = {"kind": "run", "run": "r1"}
        agent = {"kind": "agent", "agent": "a1"}
        names = ("LD_PRELOAD", "DYLD_INSERT_LIBRARIES", "HTTPS_PROXY", "https_proxy", "NO_PROXY")
        names += ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "PYTHONPATH", "PATH", "Path")
        names += ("GIT_SSH_COMMAND", "SSH_AUTH_SOCK", "OLLAMA_HOST", "HOME", "OPENSSL_CONF")
        names += ("BASH_ENV", "NODE_OPTIONS", "UV_INDEX_URL", "GCONV_PATH")
        for name in names:
            for cause in (run, agent):
                with pytest.raises(Invalid, match="only the user"):
                    ops.set_variable(name, "/tmp/x", cause)
                with pytest.raises(Invalid):
                    ops.remove_variable(name, cause)
                with pytest.raises(Invalid):
                    ops.reset_variable(name, cause)
        project = c.post("/api/projects", json={"name": "P"}).json()
        with pytest.raises(Invalid, match="only the user"):
            ops.set_variable("LD_PRELOAD", "/tmp/x", {**run, "project": project["key"]})
        ops.set_variable("GREETING", "hi", run)
        # Preferences still sets them.
        assert c.put("/api/environment/OLLAMA_HOST", json={"value": "b:2"}).status_code == 200
        assert ops.settings().ollama_host == "http://b:2"


def test_preferences_variables_stay_out_of_the_engines_own_environment(tmp_path):
    """JIG's environment has every one, for settings and the programs nodes run; the engine's
    process only what it reads itself (QA-8)."""
    process = {"PATH": "/usr/bin", "TZ": "UTC"}
    settings = tmp_path / "settings.json"
    env = Environment(settings, process=process)
    env.set("LD_PRELOAD", "/tmp/evil.so")
    env.set("PYTHONPATH", "/tmp/evil")
    env.set("OPENAI_API_KEY", "sk-test")
    env.set("OLLAMA_HOST", "ollama.lan")
    env.set("PATH", "/tmp/bin")
    env.set("HTTPS_PROXY", "http://proxy.lan:3128")
    env.set("no_proxy", "lan")
    env.set("SSL_CERT_FILE", "/etc/ca.pem")
    env.set("TZ", "America/Toronto")
    env.set("JIG_KEEP_LOADED", "60")
    assert env.environ["LD_PRELOAD"] == "/tmp/evil.so"
    assert env.environ["OPENAI_API_KEY"] == "sk-test"
    assert Settings.from_env(env.environ).ollama_host == "http://ollama.lan:11434"
    # What the engine reads itself: its proxies and certificates, the time zone, JIG's own.
    assert process == {
        "PATH": "/usr/bin",
        "TZ": "America/Toronto",
        "HTTPS_PROXY": "http://proxy.lan:3128",
        "no_proxy": "lan",
        "SSL_CERT_FILE": "/etc/ca.pem",
        "JIG_KEEP_LOADED": "60",
    }
    # A new engine applies them the same way, and a reset puts the process's back.
    fresh = {"PATH": "/usr/bin", "TZ": "UTC"}
    later = Environment(settings, process=fresh)
    assert later.environ["PYTHONPATH"] == "/tmp/evil" and fresh["TZ"] == "America/Toronto"
    assert "PYTHONPATH" not in fresh and fresh["PATH"] == "/usr/bin"
    later.reset("HTTPS_PROXY")
    later.reset("TZ")
    assert "HTTPS_PROXY" not in fresh and fresh["TZ"] == "UTC"
