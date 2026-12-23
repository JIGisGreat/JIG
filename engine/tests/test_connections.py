"""Connections (docs/ai/models/connections.md): the saved list, the provider each makes, their
endpoints and nodes, and the Ollama nodes reaching their models through one."""

from __future__ import annotations

import json

import httpx2 as httpx
import pytest
from helpers import state
from test_operations import client, one

from jig import providers
from jig.providers import ollama
from jig.settings import Settings

SETTINGS = Settings(ollama_host="http://ollama.test:11434")
# A first start's own `found`, before `conftest.ollama_found` gives every test an Ollama.
FOUND = providers.Connections.found


def tags(*names: str) -> httpx.Response:
    return httpx.Response(200, json={"models": [{"name": n} for n in names]})


@pytest.fixture
def seen(monkeypatch):
    """Ollama answers every request with two models; the requests are kept."""
    requests: list[httpx.Request] = []

    def handle(request):
        requests.append(request)
        return tags("a:1b", "b:7b")

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))
    return requests


def test_a_first_start_has_jigs_own_and_the_kinds_its_variables_name(tmp_path, monkeypatch):
    monkeypatch.setattr(providers.Connections, "found", FOUND)
    alone = providers.Connections(tmp_path / "alone.json")
    assert [c.id for c in alone.items] == ["jig"]
    # Settled and saved, so a variable set later changes nothing.
    assert json.loads((tmp_path / "alone.json").read_text())["connections"] == []
    later = providers.Connections(tmp_path / "alone.json", {"OLLAMA_HOST": "lab:11434"})
    assert [c.id for c in later.items] == ["jig"]

    environ = {"OLLAMA_HOST": "lab:11434", "ANTHROPIC_API_KEY": "k", "GEMINI_API_KEY": ""}
    store = providers.Connections(tmp_path / "found.json", environ)
    jig, o, a = store.items
    assert (jig.id, jig.kind) == ("jig", "jig")
    assert (o.id, o.kind, o.url, o.key) == ("ollama", "ollama", "", "")
    assert o.address(SETTINGS) == "http://ollama.test:11434"
    assert (a.id, a.name, a.kind, a.key) == (
        "anthropic",
        "Anthropic",
        "anthropic",
        "ANTHROPIC_API_KEY",
    )
    # Delete Everything starts over as a first start does.
    store.environ = {}
    store.reset()
    assert [c.id for c in store.items] == ["jig"]


def test_an_install_from_before_keeps_its_ollama_connection(tmp_path, monkeypatch):
    monkeypatch.setattr(providers.Connections, "found", FOUND)
    file = tmp_path / "settings.json"
    store = providers.Connections(file, {}, earlier=True)
    assert [(c.id, c.kind, c.url) for c in store.items] == [
        ("jig", "jig", ""),
        ("ollama", "ollama", ""),
    ]
    assert json.loads(file.read_text())["connections"][0]["id"] == "ollama"
    assert [c.id for c in providers.Connections(file).items] == ["jig", "ollama"]
    # Starting over isn't an earlier install.
    store.reset()
    assert [c.id for c in store.items] == ["jig"]


def test_the_engine_tells_an_earlier_install_by_its_account_or_layout(tmp_path, monkeypatch):
    monkeypatch.setattr(providers.Connections, "found", FOUND)
    fresh = client(tmp_path / "fresh")
    assert [x["id"] for x in fresh.get("/api/connections").json()["connections"]] == ["jig"]
    config = tmp_path / "used" / "config"
    config.mkdir(parents=True)
    (config / "layout.json").write_text("{}")
    used = client(tmp_path / "used")
    assert [x["id"] for x in used.get("/api/connections").json()["connections"]] == [
        "jig",
        "ollama",
    ]


def test_connections_are_saved_beside_the_variables_and_read_back(tmp_path):
    file = tmp_path / "settings.json"
    file.write_text(json.dumps({"environment": {"A": "1"}}))
    store = providers.Connections(file)
    made = store.add("ollama", "Work Ollama", "ollama.work.lan:11434")
    again = store.add("ollama", "Work Ollama")
    assert (made.id, again.id) == ("work-ollama", "work-ollama-2")
    store.change("work-ollama", {"name": "Office", "local": True})
    store.remove("ollama")
    saved = json.loads(file.read_text())
    assert saved["environment"] == {"A": "1"}
    # JIG's own is never saved, and always first.
    assert all(c["kind"] != "jig" for c in saved["connections"])
    read = providers.Connections(file).items
    assert [(c.id, c.name, c.local) for c in read] == [
        ("jig", "JIG", None),
        ("work-ollama", "Office", True),
        ("work-ollama-2", "Work Ollama", None),
    ]
    # An address without a scheme is read as OLLAMA_HOST would be.
    assert read[1].address(SETTINGS) == "http://ollama.work.lan:11434"
    providers.Connections(file).reset()
    assert [c.id for c in providers.Connections(file).items] == ["jig", "ollama"]


def test_jigs_own_connection_cant_be_added_changed_or_removed(tmp_path):
    store = providers.Connections(tmp_path / "settings.json")
    with pytest.raises(providers.InvalidConnection, match="always there"):
        store.add("jig")
    with pytest.raises(providers.InvalidConnection, match="always there"):
        store.change("jig", {"name": "Mine"})
    with pytest.raises(providers.InvalidConnection, match="always there"):
        store.remove("jig")
    # Nor can another take its id.
    assert store.add("ollama", "JIG").id == "jig-2"
    assert store.get("jig").is_local(SETTINGS)


def test_a_connection_on_this_machine_is_told_from_its_address_unless_set(tmp_path):
    store = providers.Connections(tmp_path / "settings.json")
    here = store.add("ollama", "Here", "http://localhost:11434")
    there = store.add("ollama", "There", "http://ollama.lan")
    assert here.is_local(SETTINGS) and not there.is_local(SETTINGS)
    assert store.change(there.id, {"local": True}).is_local(SETTINGS)
    # The first follows JIG_OLLAMA_LOCAL, as it did before connections.
    default = store.get("ollama")
    assert not default.is_local(Settings(ollama_host="http://x", ollama_local=False))


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"name": "  "}, "give the connection a name"),
        ({"key": "MY KEY"}, "the name of an environment variable"),
        ({"kind": "anthropic"}, "has no field 'kind'"),
        ({"name": 3}, "name is text"),
    ],
)
def test_bad_changes_are_refused(tmp_path, change, message):
    c = client(tmp_path)
    res = c.patch("/api/connections/ollama", json=change)
    assert res.status_code == 400 and message in res.json()["detail"]


def test_the_endpoints_add_change_test_and_remove(tmp_path, seen):
    c = client(tmp_path, environ={"WORK_KEY": "s3cret"})
    body = c.get("/api/connections").json()
    kinds = [k["kind"] for k in body["kinds"] if k["addable"]]
    assert kinds == ["ollama", "openai", "anthropic", "google"]
    assert body["kinds"][1]["address"] == "http://127.0.0.1:11434"
    assert c.delete("/api/connections/jig").status_code == 400
    made = c.post(
        "/api/connections",
        json={"kind": "ollama", "name": "Work", "url": "https://ollama.work", "key": "WORK_KEY"},
    ).json()
    assert made["key_set"] and "s3cret" not in json.dumps(made)
    assert c.post("/api/connections/work/test").json() == {
        "ok": True,
        "message": "Connected: 2 models.",
        "said": {
            "id": "Connected: {n} model.",
            "plural": "Connected: {n} models.",
            "values": {"n": "2"},
        },
    }
    # Its key is sent as a bearer token, to its own address.
    assert str(seen[-1].url) == "https://ollama.work/api/tags"
    assert seen[-1].headers["authorization"] == "Bearer s3cret"
    assert c.patch("/api/connections/work", json={"key": "NOT_SET"}).json()["key_set"] is False
    assert c.post("/api/connections/work/test").json() == {
        "ok": False,
        "message": "Its key's variable, NOT_SET, isn't set.",
        "said": {"id": "Its key's variable, {key}, isn't set.", "values": {"key": "NOT_SET"}},
    }
    assert c.delete("/api/connections/work").is_success
    assert c.post("/api/connections/work/test").status_code == 404
    assert c.post("/api/connections", json={"kind": "nope"}).status_code == 400
    logged = json.dumps(list(state(c).log.entries), ensure_ascii=False)
    assert "Added the connection “Work”" in logged and "s3cret" not in logged


def test_a_connection_that_doesnt_answer_says_why(tmp_path, monkeypatch):
    def down(request):
        raise httpx.ConnectError("refused", request=request)

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(down))
    got = client(tmp_path).post("/api/connections/ollama/test").json()
    assert not got["ok"] and got["message"].startswith(
        "Can't reach Ollama at http://127.0.0.1:11434 (ConnectError)"
    )
    # It's tested in Preferences › AI, so it doesn't send the user there.
    assert "Preferences" not in got["message"] and "Is Ollama running?" in got["message"]


def test_the_nodes_do_what_preferences_does(tmp_path, seen):
    with client(tmp_path) as c:
        nodes_do_what_preferences_does(c)


def nodes_do_what_preferences_does(c):
    added = one(c, "ai.add_connection", {"name": "Lab", "url": "http://lab:11434"}, "connection")
    assert added["outputs"]["r"] == "lab"
    one(
        c,
        "ai.change_connection",
        {"connection": "lab", "changes": {"name": "Lab Box"}},
        "connection",
    )
    listed = one(c, "ai.list_connections", {}, "connections", "json")["outputs"]["r"]
    assert [(x["id"], x["name"]) for x in listed] == [
        ("jig", "JIG"),
        ("ollama", "Ollama"),
        ("lab", "Lab Box"),
    ]
    tested = one(c, "ai.test_connection", {"connection": "lab"}, "message")
    assert tested["outputs"]["r"] == "Connected: 2 models."
    one(c, "ai.remove_connection", {"connection": "lab"}, "connection")
    assert [x["id"] for x in c.get("/api/connections").json()["connections"]] == ["jig", "ollama"]


def test_list_models_lists_every_connection_or_one(tmp_path, seen):
    with client(tmp_path) as c:
        list_models_lists_every_connection_or_one(c, seen)


def list_models_lists_every_connection_or_one(c, seen):
    c.post("/api/connections", json={"kind": "ollama", "name": "Lab", "url": "http://lab:1"})
    every = one(c, "ai.list_models", {}, "values", "json")["outputs"]["r"]
    assert every == ["ollama:a:1b", "ollama:b:7b", "lab:a:1b", "lab:b:7b"]
    lab = one(c, "ai.list_models", {"connection": "lab"}, "models", "json")["outputs"]["r"]
    assert [(m["connection"], m["name"]) for m in lab] == [("lab", "a:1b"), ("lab", "b:7b")]
    assert seen[-1].url.host == "lab"
    failed = one(c, "ai.list_models", {"connection": "gone"}, "values", "json")["outputs"]
    assert "gone" in failed["error"]


def test_delete_everything_brings_back_the_first_connection(tmp_path):
    c = client(tmp_path)
    c.delete("/api/connections/ollama")
    assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
    assert [x["id"] for x in c.get("/api/connections").json()["connections"]] == ["jig", "ollama"]
