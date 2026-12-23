"""Prompts in use (docs/ai/prompts.md): linked into workflows, as an agent's system prompt,
and through the prompt nodes."""

from __future__ import annotations

from pathlib import Path

from helpers import OUT, link, node, sock, state
from test_agents import Model, client, make_agent, replied, save, say, send
from test_assets import doc, grp, run
from test_prompts import make_prompt, user


def test_a_linked_prompt_runs_and_follows_the_saved_one(tmp_path):
    with client(tmp_path) as c:
        key = make_prompt(c)["key"]
        pid = key.removeprefix("prompt:")
        done = run(c, user(key, {"text": "Notes"}))
        assert done["status"] == "succeeded", done
        assert done["outputs"]["r"] == "Summarize in 50 words:\n\nNotes"

        res = c.patch(f"/api/prompts/{pid}", json={"template": "{text}!"})
        assert res.status_code == 200, res.text
        assert run(c, user(key, {"text": "Notes"}))["outputs"]["r"] == "Notes!"

        found = c.post("/api/links", json={"workflow": "user", "keys": [key]}).json()
        g = found["groups"][key]
        assert g["link"] == {"prompt": pid}
        assert [n["type"] for n in g["nodes"]] == [
            "core.group_input",
            "text.format",
            "core.group_output",
        ]

        c.delete(f"/api/prompts/{pid}")
        found = c.post("/api/links", json={"workflow": "user", "keys": [key]}).json()
        assert found["missing"] == {key: "the prompt is missing"}


def test_a_prompt_knows_the_workflows_that_use_it(tmp_path):
    with client(tmp_path) as c:
        key = make_prompt(c)["key"]
        save(c, user(key, {}))
        got = c.get(f"/api/prompts/{key}").json()
        assert got["used_by"] == [{"kind": "workflow", "id": "user", "name": "user"}]
        assert got["template"].startswith("Summarize")


def test_a_prompt_asset_as_an_agents_system_prompt(tmp_path, monkeypatch):
    """An agent can use a prompt asset as its System Prompt (5927), filled in with its
    variables' defaults each turn, so it follows the saved prompt; its own text is kept for
    going back. A prompt that's gone stops its turns with why."""
    model = Model(monkeypatch, say("Hi"), say("Hi"))
    with client(tmp_path) as c:
        key = make_prompt(c, template="Answer in {words} words.")["key"]
        agent = make_agent(c, agent_system="Be kind")
        aid = agent["id"]
        assert c.patch(f"/api/agents/{aid}", json={"prompt": "prompt:nope"}).status_code == 404
        got = c.patch(f"/api/agents/{aid}", json={"prompt": key.removeprefix("prompt:")}).json()
        assert got["prompt"] == key and got["values"]["agent_system"] == "Be kind"
        assert c.get(f"/api/agents/{aid}/size").json()["chars"]["system"] == 19
        used = c.get(f"/api/prompts/{key}").json()["used_by"]
        assert used == [{"kind": "agent", "id": agent["key"], "name": "Helper"}]
        c.patch(f"/api/prompts/{key}", json={"template": "Answer in {words} words, gently."})
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Hello")
        replied(c, chat["id"], sent["run"])
        # Back to its own text.
        assert c.patch(f"/api/agents/{aid}", json={"prompt": None}).json()["prompt"] is None
        sent = send(c, chat["id"], "Hello")
        replied(c, chat["id"], sent["run"])
        # An exported agent carries its prompt.
        c.patch(f"/api/agents/{aid}", json={"prompt": key})
        pkg = state(c).ops.export_package(items=[agent["key"]])
        assert key.removeprefix("prompt:") in pkg.contents["prompts"]
        # A prompt that's gone.
        c.delete(f"/api/prompts/{key}")
        assert c.get(f"/api/agents/{aid}/size").json()["chars"]["system"] == 0
        res = c.post(f"/api/chats/{chat['id']}/send", json={"text": "Hello"})
    systems = [model.sent(i)[0]["content"] for i in range(len(model.requests))]
    assert systems == ["Answer in 50 words, gently.", "Be kind"]
    assert res.status_code == 400 and "its system prompt is gone" in res.json()["detail"]


def test_prompts_are_assets_and_resources(tmp_path):
    with client(tmp_path) as c:
        key = make_prompt(c)["key"]
        cat = c.post("/api/catalogues", json={"path": "Writing"}).json()["catalogue"]["id"]
        res = c.put("/api/resources/catalogue", json={"key": key, "catalogue": cat})
        assert res.status_code == 200, res.text
        assets = {a["key"]: a for a in c.get("/api/assets").json()["assets"]}
        assert assets[key]["catalogue"] == cat
        resources = {r["key"]: r for r in c.get("/api/resources").json()["resources"]}
        assert resources[key]["asset"] is True
        assert "catalogue: " in Path(assets[key]["path"]).read_text()


def test_exported_workflows_carry_their_prompts(tmp_path):
    # A package carries the prompts its workflows link
    # (docs/library/sharing/exporting.md#links-and-dependencies); Make Local copies them in.
    with client(tmp_path) as c:
        key = make_prompt(c)["key"]
        save(c, user(key, {}))
        ops = state(c).ops
        pkg = ops.export_package(["user"])
        assert key.removeprefix("prompt:") in pkg.contents["prompts"]
        assert key in pkg.contents["workflows"]["user"]["groups"]
        alone = ops.export_package(["user"], local=True)
        groups = alone.contents["workflows"]["user"]["groups"]
        assert key not in groups
        local = next(g for k, g in groups.items() if k.startswith("local_"))
        assert local["name"] == "Summarize" and local["link"] is None


def test_prompt_nodes_use_the_operations(tmp_path):
    with client(tmp_path) as c:
        made = doc(
            "maker",
            {
                "root": grp(
                    [
                        node(
                            "make",
                            "prompts.create",
                            values={"name": "Greet", "template": "Hi {who}"},
                        ),
                        node("fill", "prompts.fill", values={"values": {"who": "Ada"}}),
                        OUT,
                    ],
                    [link("make", "prompt", "fill", "prompt"), link("fill", "text", "out", "r")],
                    outputs=[sock("r", "string", "R")],
                )
            },
        )
        done = run(c, made)
        assert done["status"] == "succeeded", done
        assert done["outputs"]["r"] == "Hi Ada"
        assert [p.name for p in state(c).ops.prompts.list()] == ["Greet"]


def test_an_agent_sets_its_prompts_variables(tmp_path, monkeypatch):
    """An agent sets its prompt's variables (found after E4b): kept by id while they differ
    from the prompt's defaults, the rest following the prompt, and kept when the prompt
    changes; Create Agent has a socket per variable."""
    model = Model(monkeypatch, say("Hi"))
    with client(tmp_path) as c:
        key = make_prompt(
            c,
            template="Answer in {words} words as {who}.",
            variables=[
                {"name": "words", "id": "w", "type": "int", "default": 50},
                {"name": "who", "default": "a friend"},
            ],
        )["key"]
        aid = make_agent(c)["id"]
        bad = c.patch(f"/api/agents/{aid}", json={"prompt_variables": {"words": 9}})
        assert bad.status_code == 400 and "only a prompt asset" in bad.json()["detail"]
        c.patch(f"/api/agents/{aid}", json={"prompt": key})
        got = c.patch(
            f"/api/agents/{aid}", json={"prompt_variables": {"words": "20", "who": "a friend"}}
        ).json()
        assert got["prompt_variables"] == {"w": 20}
        bad = c.patch(f"/api/agents/{aid}", json={"prompt_variables": {"nope": 1}})
        assert bad.status_code == 400 and "no variable 'nope'" in bad.json()["detail"]
        # Renamed in the prompt, it keeps its value by id.
        variables = [
            {"name": "count", "id": "w", "type": "int", "default": 50},
            {"name": "who", "default": "a friend"},
        ]
        c.patch(
            f"/api/prompts/{key}",
            json={"template": "Answer in {count} words as {who}.", "variables": variables},
        )
        chat = c.post("/api/chats", json={"agent": f"agent:{aid}"}).json()
        sent = send(c, chat["id"], "Hello")
        replied(c, chat["id"], sent["run"])

        # Back to the prompt's default; kept when the prompt changes.
        def change(**changes) -> dict:
            return c.patch(f"/api/agents/{aid}", json=changes).json()["prompt_variables"]

        assert change(prompt_variables={"count": None}) == {}
        change(prompt_variables={"who": "Ada"})
        assert change(prompt=None) == {"who": "Ada"}

        # Create Agent: a socket per variable.
        made = node(
            "make",
            "agents.create",
            values={
                "name": "Made",
                "behaviour": "lib:agentwf:root",
                "prompt": key,
                "it1": 7,
                "it2": "a friend",
            },
            items={
                "variables": [
                    {"id": "it1", "name": "count", "type": "int"},
                    {"id": "it2", "name": "who", "type": "string"},
                ]
            },
        )
        wf = doc(
            "maker",
            {
                "root": grp(
                    [made, OUT],
                    [link("make", "agent", "out", "r")],
                    outputs=[sock("r", "string", "R")],
                )
            },
        )
        done = run(c, wf)
        assert done["status"] == "succeeded", done
        assert c.get(f"/api/agents/{done['outputs']['r']}").json()["prompt_variables"] == {"w": 7}
    assert model.sent(0)[0]["content"] == "Answer in 20 words as a friend."


def test_fill_prompt_takes_a_socket_per_variable_beside_values(tmp_path):
    """Fill Prompt's Variables are a socket each, named as the variable, with Values for the
    rest; a socket wins over Values (79e3)."""
    with client(tmp_path) as c:
        key = make_prompt(c, template="{greeting}, {who}! In {words} words:")["key"]
        fill = node(
            "fill",
            "prompts.fill",
            values={"prompt": key, "values": {"who": "Ada", "greeting": "Hi"}, "it1": "Hello"},
            items={"variables": [{"id": "it1", "name": "greeting", "type": "string"}]},
        )
        made = doc(
            "filler",
            {
                "root": grp(
                    [fill, OUT],
                    [link("fill", "text", "out", "r")],
                    outputs=[sock("r", "string", "R")],
                )
            },
        )
        done = run(c, made)
        assert done["status"] == "succeeded", done
        assert done["outputs"]["r"] == "Hello, Ada! In 50 words:"


def test_braces_that_arent_placeholders_are_a_problem(tmp_path):
    with client(tmp_path) as c:
        made = make_prompt(c, template='Answer as JSON: {"answer": {text}}')
        key = made["key"]
        assert "isn't a variable" in made["problem"]
        # A stray brace doesn't take the variables (a workflow's sockets) away.
        assert [v["name"] for v in made["variables"]] == ["words", "text"]
        assert c.post(f"/api/prompts/{key}/fill", json={}).status_code == 400
        res = c.patch(
            f"/api/prompts/{key}", json={"template": 'Answer as JSON: {{"answer": {text}}}'}
        )
        assert res.json()["problem"] == ""
        filled = c.post(f"/api/prompts/{key}/fill", json={"values": {"text": "hi"}}).json()
        assert filled["text"] == 'Answer as JSON: {"answer": hi}'
