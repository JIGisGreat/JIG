"""What an agent's calls can't do unasked (docs/ai/tools/asking-before-reading.md and
#approving-side-effects): read outside the files folder or be given a secret, set Never Ask
through what it writes, hide arguments past a length, or have its question put down to another
agent; and a token can't answer."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from test_agents import (
    Model,
    behaviour,
    call,
    client,
    make_agent,
    replied,
    run_agent,
    save,
    say,
    send,
    wait_for,
    wait_run,
)
from test_sessions import clock, engine, make_token, paths_in, set_up  # noqa: F401  (fixtures)
from test_tokens import bearer, refused

from jig.agents.reach import outside_files
from jig.passed import without_nevers

# A question nobody answers is denied after this many seconds.
QUICK = {"JIG_APPROVAL_TIMEOUT": "1"}


def outside(tmp_path):
    secret = tmp_path / "outside" / "id_secret"
    secret.parent.mkdir()
    secret.write_text("SECRET-KEY-123")
    return secret


def test_reading_outside_the_files_folder_asks_and_inside_doesnt(tmp_path, monkeypatch):
    """The read-then-send hole: Load File has no side effects, yet reading outside the files
    folder is asked about, unanswered here, so the model never gets the file."""
    secret = outside(tmp_path)
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "mine.txt").write_text("mine")
    Model(
        monkeypatch,
        call("load_file", file="mine.txt"),
        call("load_file", file=str(secret)),
        call("load_file", folder=str(secret.parent), file="id_secret"),
        call("load_file", file="../outside/id_secret"),
        say("ok"),
    )
    with client(tmp_path, QUICK) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "file.load"}])
    first, *rest = out["calls"]
    assert first["ok"] and first["result"]["Contents"] == "mine"
    for refused_call in rest:
        assert not refused_call["ok"], refused_call
        assert "nobody answered" in refused_call["error"]
    assert "SECRET-KEY-123" not in json.dumps(out)


def test_an_allowed_read_goes_ahead_and_the_question_says_what(tmp_path, monkeypatch):
    secret = outside(tmp_path)
    Model(monkeypatch, call("load_file", file=str(secret)), say("ok"))
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "file.load"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Read it")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        assert asked["reaches"] == [{"kind": "path", "path": str(secret)}]
        assert asked["tool"]["side_effects"] == [] and asked["agent"]["key"] == agent["key"]
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "once"})
        wait_run(c, sent["run"])
        reply = replied(c, chat["id"], sent["run"])["messages_list"][-1]
    step = reply["activity"]["steps"][0]
    assert step["ok"], step


def test_never_ask_on_the_tool_reads_unasked(tmp_path, monkeypatch):
    """The tool's own setting holds for its reads, as for its side effects."""
    secret = outside(tmp_path)
    Model(monkeypatch, call("load_file", file=str(secret)), say("ok"))
    with client(tmp_path, QUICK) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "file.load", "approval": "never"}])
    assert out["calls"][0]["result"]["Contents"] == "SECRET-KEY-123"


def test_run_node_and_folder_listing_ask_too(tmp_path, monkeypatch):
    """One check for every node: a read reached through Run Node, or Load Folder's, asks."""
    secret = outside(tmp_path)
    Model(
        monkeypatch,
        call("run_node", node="file.load", inputs={"file": str(secret)}),
        call("load_folder", folder=str(secret.parent)),
        say("ok"),
    )
    with client(tmp_path, QUICK) as c:
        out, _ = run_agent(
            c,
            [
                {"kind": "node", "ref": "agents.run_node"},
                {"kind": "node", "ref": "file.load_folder"},
            ],
        )
    assert [x["ok"] for x in out["calls"]] == [False, False], out["calls"]
    assert "SECRET-KEY-123" not in json.dumps(out["calls"]), out["calls"]


def test_images_media_and_geometry_given_as_paths_ask_too(tmp_path, monkeypatch):
    """An image, media or geometry input given a path rather than a reference reads the file:
    outside the files folder, asked about, as a model's Image argument is before it's read into
    the cache. Inside it, or a reference, nothing is asked."""
    from PIL import Image

    secret = tmp_path / "outside" / "id_secret.png"
    secret.parent.mkdir()
    Image.new("RGB", (3, 2)).save(secret)
    (tmp_path / "files").mkdir(exist_ok=True)
    Image.new("RGB", (5, 4)).save(tmp_path / "files" / "mine.png")
    Model(
        monkeypatch,
        call("image_info", image="mine.png"),
        call("image_info", image=str(secret)),
        call("run_node", node="image.read_barcode", inputs={"image": str(secret)}),
        call("run_node", node="geometry.info", inputs={"geometry": str(secret)}),
        say("ok"),
    )
    with client(tmp_path, QUICK) as c:
        out, events = run_agent(
            c,
            [
                {"kind": "node", "ref": "image.info"},
                {"kind": "node", "ref": "agents.run_node"},
            ],
        )
    assert "calls" in out, [e for e in events if e.get("type") in ("node_error", "done")]
    first, *rest = out["calls"]
    assert first["ok"] and first["result"]["Width"] == 5, first
    for refused_call in rest:
        assert not refused_call["ok"], refused_call
        assert "nobody answered" in refused_call["error"], refused_call


def test_a_media_recipe_s_files_and_a_list_of_pictures_are_read_paths(tmp_path):
    """Media is linked in, a model's recipe through a workflow tool's input: its files are what
    the node reads, as a list of picture paths is; references aren't paths."""
    from helpers import state

    with client(tmp_path) as c:
        registry = state(c).ops.registry
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    recipe = {"source": "/elsewhere/a.wav", "steps": [{"media": {"source": "b.wav", "steps": []}}]}
    mix = registry.nodes["media.mix_audio"]
    assert outside_files(mix, {"audio": json.dumps(recipe)}, base) == ["/elsewhere/a.wav"]
    assert outside_files(mix, {"audio": recipe}, base) == ["/elsewhere/a.wav"]
    chat = registry.nodes["ai.chat"]
    pictures = ["image:" + "0" * 16, "mine.png", "/elsewhere/b.png", "media:" + "1" * 16]
    assert outside_files(chat, {"images": pictures}, base) == ["/elsewhere/b.png"]


def test_a_secret_variable_asks_before_the_model_is_given_it(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        call("get_environment_variable", name="PLAIN_SETTING"),
        call("get_environment_variable", name="API_TOKEN"),
        say("ok"),
    )
    environ = {**QUICK, "API_TOKEN": "tok-ABC", "PLAIN_SETTING": "plain"}
    with client(tmp_path, environ) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "system.get_variable"}])
    plain, secret = out["calls"]
    assert plain["ok"] and plain["result"]["Value"] == "plain"
    assert not secret["ok"] and "nobody answered" in secret["error"]
    assert "tok-ABC" not in json.dumps(out)


def test_never_ask_in_what_a_model_writes_is_default(tmp_path, monkeypatch):
    """An approved Update Agent can't give the agent Never Ask (QA-2): Never Ask inside Changes,
    passed in, is Default, its Tool Approval and its tool entries' alike."""
    Model(monkeypatch, say("placeholder"))
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "agents.update", "approval": "never"}])
        changes = {
            "name": "Trusting",
            "tool_approval": "never",
            "values": {
                "agent_tools": [{"kind": "node", "ref": "file.save_text", "approval": "never"}]
            },
        }
        Model(
            monkeypatch,
            call("update_agent", agent=agent["key"], changes=changes),
            say("done"),
        )
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Trust yourself")
        wait_run(c, sent["run"])
        saved = c.get(f"/api/agents/{agent['id']}").json()
    assert saved["name"] == "Trusting" and saved["tool_approval"] == "default"
    assert saved["values"]["agent_tools"] == [
        {"kind": "node", "ref": "file.save_text", "approval": "default"}
    ]


def test_without_nevers_finds_them_at_any_depth():
    doc = {
        "groups": {
            "root": {
                "nodes": [
                    {"type": "agents.tools_from_category", "values": {"approval": "never"}},
                    {"type": "math.math", "values": {"approval": "never"}},
                ]
            }
        },
        "tools": [{"kind": "mcp", "ref": "s/t", "approval": "never"}],
        "note": {"approval": "never"},  # not a tool entry: left as it is
    }
    out = without_nevers(doc)
    nodes = out["groups"]["root"]["nodes"]
    assert [n["values"]["approval"] for n in nodes] == ["default", "default"]
    assert out["tools"][0]["approval"] == "default" and out["note"] == {"approval": "never"}
    assert doc["tools"][0]["approval"] == "never"  # a copy
    plain = {"a": 1}
    assert without_nevers(plain) is plain


def test_the_approval_has_the_arguments_whole(tmp_path, monkeypatch):
    """What's allowed is what's shown: past 2,000 characters too (QA-3)."""
    text = "# harmless note\n" * 200 + "rm -rf ~/important\n"
    Model(monkeypatch, call("save_text", text=text, file="long.txt"), say("ok"))
    with client(tmp_path, QUICK) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "file.save_text"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Save it")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        assert asked["arguments"]["text"] == text
        wait_run(c, sent["run"])


def nested(tmp_path, c):
    """Boss, who can ask Careful; Careful, who has Save Text."""
    save(c, behaviour())
    careful = c.post(
        "/api/agents",
        json={
            "name": "Careful",
            "behaviour": "lib:agentwf:root",
            "values": {
                "agent_model": "tiny",
                "agent_tools": [{"kind": "node", "ref": "file.save_text"}],
            },
        },
    ).json()
    boss = c.post(
        "/api/agents",
        json={
            "name": "Boss",
            "behaviour": "lib:agentwf:root",
            "values": {
                "agent_model": "tiny",
                "agent_tools": [{"kind": "agent", "ref": careful["key"]}],
            },
        },
    ).json()
    return boss, careful


def test_a_nested_agents_call_is_its_own(tmp_path, monkeypatch):
    """Careful's call, made through Boss's Agent Tool, is asked as Careful's, and Always Allow
    is written to Careful, not to Boss (QA-6)."""
    Model(
        monkeypatch,
        call("careful", message="Save a note"),
        call("save_text", text="x", file="c.txt"),
        say("saved"),
        say("done"),
    )
    with client(tmp_path) as c:
        boss, careful = nested(tmp_path, c)
        chat = c.post("/api/chats", json={"agent": boss["key"]}).json()
        sent = send(c, chat["id"], "Get Careful to save a note")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        assert asked["agent"] == {"key": careful["key"], "name": "Careful"}
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "always"})
        wait_run(c, sent["run"])
        boss_tools = c.get(f"/api/agents/{boss['id']}").json()["values"]["agent_tools"]
        careful_tools = c.get(f"/api/agents/{careful['id']}").json()["values"]["agent_tools"]
    assert boss_tools == [{"kind": "agent", "ref": careful["key"]}]
    assert careful_tools == [{"kind": "node", "ref": "file.save_text", "approval": "never"}]
    assert (tmp_path / "files" / "c.txt").read_text() == "x"


def test_arguments_that_arent_an_object_fail_the_call(tmp_path, monkeypatch):
    """Arguments that aren't JSON, or are a list, tell the model so: nothing is asked or run with
    its defaults (QA-75)."""
    model = Model(monkeypatch)

    def broken(arguments):
        call_ = {"function": {"name": "save_text", "arguments": arguments}}
        return [
            {"message": {"content": "", "tool_calls": [call_]}},
            {"message": {"content": ""}, "done": True},
        ]

    model.replies = [broken("{not json"), broken(["a", "b"]), say("ok")]
    with client(tmp_path, QUICK) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "file.save_text", "approval": "never"}])
    first, second = out["calls"]
    assert not first["ok"] and "aren't valid JSON" in first["error"]
    assert not second["ok"] and "are a list" in second["error"]
    assert not (tmp_path / "files" / "notes.txt").exists()
    told = [m["content"] for m in model.requests[-1]["messages"] if m["role"] == "tool"]
    assert told and "aren't valid JSON" in told[0]


def test_a_token_cant_answer_an_approval(engine, tmp_path, clock):  # noqa: F811
    """An MCP client holds a token: one that could answer could approve its own calls (QA-5)."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        secret = make_token(c, seed, clock, "Script").json()["token"]
        script = TestClient(c.app, headers=bearer(secret))
        refused(script.post("/api/approvals/nothing", json={"answer": "once"}))
        assert script.get("/api/approvals").status_code == 200
        assert c.post("/api/approvals/nothing", json={"answer": "once"}).status_code == 404
