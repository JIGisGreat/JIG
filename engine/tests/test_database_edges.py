"""Edges between records (docs/architecture/database/records.md#edges): related, unrelated and
followed, by the API and by nodes."""

from __future__ import annotations

from fastapi.testclient import TestClient
from helpers import state
from test_database import add, app_client
from test_operations import one


def relate(c: TestClient, frm: str, table: str, to: str, **body) -> dict:
    res = c.post("/api/database/relate", json={"from": frm, "table": table, "to": to, **body})
    assert res.status_code == 200, res.text
    return res.json()


def related(c: TestClient, rid: str | list[str], **body) -> dict:
    res = c.post("/api/database/related", json={"id": rid, **body})
    assert res.status_code == 200, res.text
    return res.json()


def ids(rows: list[dict]) -> list[str]:
    return [r["id"] for r in rows]


def people_and_notes(c: TestClient) -> None:
    for key in ("tim", "ada"):
        add(c, "people", {"name": key}, key)
    for key in ("a", "b", "c"):
        add(c, "notes", {"text": key}, key)


def test_records_are_related_with_fields_and_unrelated_and_put_back(tmp_path):
    with app_client(tmp_path) as c:
        people_and_notes(c)
        events = []
        state(c).ops.listeners.add(events.append)
        e = relate(
            c, "people:tim", "wrote", "notes:a", data={"at": {"$datetime": "2026-01-02T03:04:05Z"}}
        )
        assert (e["in"], e["out"], e["$kinds"]) == (
            "people:tim",
            "notes:a",
            {"in": "link", "out": "link", "at": "datetime"},
        )
        listed = c.get("/api/database").json()["tables"]["user"]
        assert next(t for t in listed if t["name"] == "wrote")["relation"]
        relate(c, "people:tim", "wrote", "notes:b")
        relate(c, "people:ada", "wrote", "notes:b")
        # Both ends must be there.
        missing = c.post(
            "/api/database/relate", json={"from": "people:tim", "table": "wrote", "to": "notes:zzz"}
        )
        assert missing.status_code == 404 and "notes:zzz" in missing.text
        # From and To: those edges; From alone: every one from it.
        gone = c.post(
            "/api/database/unrelate", json={"from": "people:tim", "table": "wrote", "to": "notes:a"}
        ).json()["edges"]
        assert ids(gone) == [e["id"]] and gone[0]["at"] == "2026-01-02T03:04:05Z"
        assert (
            len(
                c.post("/api/database/unrelate", json={"to": "notes:b", "table": "wrote"}).json()[
                    "edges"
                ]
            )
            == 2
        )
        assert c.post("/api/database/unrelate", json={"table": "wrote"}).status_code == 400
        # Undoing Unrelate puts the edge back with its id and its fields' types.
        back = relate(
            c, "people:tim", "", "notes:a", id=e["id"], data={"at": {"$datetime": gone[0]["at"]}}
        )
        assert back["id"] == e["id"] and back["$kinds"]["at"] == "datetime"
        assert [(x["action"], x["table"]) for x in events] == [
            ("related", "wrote"),
            ("related", "wrote"),
            ("related", "wrote"),
            ("unrelated", "wrote"),
            ("unrelated", "wrote"),
            ("related", "wrote"),
        ]
        # A record's edges go with it.
        c.delete("/api/database/record", params={"id": "notes:a"})
        assert related(c, "people:tim")["records"] == []


def test_related_records_are_followed_out_in_or_both_to_a_depth(tmp_path):
    with app_client(tmp_path) as c:
        people_and_notes(c)
        relate(c, "people:tim", "wrote", "notes:a")
        relate(c, "people:ada", "wrote", "notes:b")
        relate(c, "notes:a", "cites", "notes:b")
        relate(c, "notes:b", "cites", "notes:c")
        out = related(c, "people:tim")
        assert ids(out["records"]) == ["notes:a"] and out["records"][0]["text"] == "a"
        assert [(x["in"], x["out"]) for x in out["edges"]] == [("people:tim", "notes:a")]
        assert ids(related(c, "people:tim", depth=3)["records"]) == [
            "notes:a",
            "notes:b",
            "notes:c",
        ]
        assert ids(related(c, "people:tim", depth=3, table="wrote")["records"]) == ["notes:a"]
        assert set(ids(related(c, "notes:b", direction="in")["records"])) == {
            "people:ada",
            "notes:a",
        }
        both = related(c, "notes:b", direction="both", depth=2)
        assert set(ids(both["records"])) == {"notes:c", "people:ada", "notes:a", "people:tim"}
        assert len(both["edges"]) == 4 and not both["more"]
        capped = related(c, "notes:b", direction="both", depth=2, limit=2)
        assert len(capped["records"]) == 2 and capped["more"] and capped["left"] == 2
        assert both["left"] == 0
        # Every edge given joins two records given, or the one it started from.
        given = {"notes:b", *ids(capped["records"])}
        assert all(x["in"] in given and x["out"] in given for x in capped["edges"])
        # Cycles end; a record with no edges, or none at all, reaches nothing.
        relate(c, "notes:c", "cites", "notes:a")
        assert len(related(c, "notes:a", depth=10)["records"]) == 2
        assert related(c, "notes:nothing", direction="both")["records"] == []
        assert (
            c.post("/api/database/related", json={"id": "notes:a", "direction": "up"}).status_code
            == 400
        )


def test_related_records_start_from_several(tmp_path):
    with app_client(tmp_path) as c:
        people_and_notes(c)
        relate(c, "people:tim", "wrote", "notes:a")
        relate(c, "people:ada", "wrote", "notes:b")
        relate(c, "notes:a", "cites", "notes:b")
        found = related(c, ["people:tim", "people:ada"])
        # The records started from aren't given; every edge between them and those reached is.
        assert set(ids(found["records"])) == {"notes:a", "notes:b"}
        assert len(found["edges"]) == 2 and found["left"] == 0
        notes = related(c, ["notes:a", "notes:b"], direction="both")
        assert set(ids(notes["records"])) == {"people:tim", "people:ada"}
        assert len(notes["edges"]) == 3
        capped = related(c, ["notes:a", "notes:b"], direction="both", limit=1)
        assert len(capped["records"]) == 1 and capped["left"] == 1
        # Brief, as the editor asks: embeddings left out, a short list of numbers kept.
        add(c, "memory", {"text": "m", "embedding": [0.5] * 384, "few": [1, 2]}, "m")
        relate(c, "memory:m", "about", "people:tim")
        whole = related(c, "people:tim", direction="in")["records"][0]
        brief = related(c, "people:tim", direction="in", brief=True)["records"][0]
        assert len(whole["embedding"]) == 384
        assert "embedding" not in brief and brief["few"] == [1, 2] and brief["text"] == "m"
        got = one(
            c,
            "database.get_related",
            {"id": "people:tim", "also": ["people:ada"]},
            "ids",
            "json",
        )
        assert set(got["outputs"]["r"]) == {"notes:a", "notes:b"}
        nothing = c.post("/api/database/related", json={"id": []})
        assert nothing.status_code == 400 and "start from" in nothing.text


def test_system_records_edges_are_followed_too(tmp_path):
    with app_client(tmp_path) as c:
        r = c.post("/api/database/related", json={"id": "chat:none", "database": "system"})
        assert r.status_code == 200 and r.json()["records"] == []


def test_nodes_relate_follow_and_unrelate(tmp_path):
    with app_client(tmp_path) as c:
        people_and_notes(c)
        made = one(
            c,
            "database.relate",
            {"from": "people:tim", "table": "wrote", "to": "notes:a", "data": {"n": 1}},
            "edge",
            "json",
        )
        assert made["outputs"]["r"]["n"] == 1
        got = one(c, "database.get_related", {"id": "people:tim"}, "ids", "json")
        assert got["outputs"]["r"] == ["notes:a"]
        edges = one(
            c, "database.get_related", {"id": "notes:a", "direction": "in"}, "edges", "json"
        )
        assert edges["outputs"]["r"][0]["in"] == "people:tim"
        n = one(c, "database.unrelate", {"from": "people:tim", "table": "wrote"}, "count", "int")
        assert n["outputs"]["r"] == 1
        assert related(c, "people:tim")["records"] == []


def test_the_database_skill_lends_the_graph_nodes_and_its_queries_run(tmp_path, monkeypatch):
    """The shipped Database skill (docs/ai/skills/documents-and-data.md#the-database-skill): loading
    it lends List Tables, Query, Search Records by text, Create Record and the edge nodes; every
    query it shows runs as written; a model makes a record and links it from a chat; and JIG's
    Assistant has it."""
    import re
    from pathlib import Path

    from test_agents import Model, call, make_agent, replied, say, send, wait_run

    from jig import sharing

    defaults = Path(sharing.__file__).parents[1] / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", defaults)
    text = (defaults / "skills" / "database" / "SKILL.md").read_text()
    examples = re.findall(r"```surql\n(.*?)\n```", text, re.S)
    model = Model(
        monkeypatch,
        call("load_skill", name="Database"),
        call("create_record", table="notes", key="roses", data={"text": "Roses by the fence"}),
        call(
            "relate_records", **{"from": "people:ada", "edge_table": "wrote", "to": "notes:roses"}
        ),
        call("get_related", id="people:ada", direction="out", edge_table="wrote"),
        say("Linked."),
    )
    lent = [
        "list_tables",
        "list_records",
        "get_record",
        "query",
        "search",
        "create_record",
        "get_related",
        "relate",
        "unrelate",
    ]
    with app_client(tmp_path) as c:
        skill = c.get("/api/skills/database").json()
        assert [t["ref"] for t in skill["tools"]] == [f"database.{n}" for n in lent]
        assert skill["tools"][4]["properties"] == {"by": "string"}
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:database" in [s["ref"] for s in assistant["values"]["agent_skills"]]

        people_and_notes(c)
        relate(c, "people:ada", "wrote", "notes:a")
        for example in examples:
            res = c.post(
                "/api/database/query", json={"query": example, "variables": {"words": "a"}}
            )
            assert res.status_code == 200, res.text
            statements = res.json()["statements"]
            assert all(s["ok"] for s in statements), statements
        ada = c.post("/api/database/query", json={"query": examples[1].splitlines()[0]}).json()
        assert ada["statements"][0]["result"][0]["wrote"] == ["a"]

        agent = make_agent(c, [], agent_skills=[{"kind": "skill", "ref": "skill:database"}])
        c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "never"})
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run_id = send(c, chat["id"], "Ada wrote a note about the roses; keep it.")["run"]
        wait_run(c, run_id)
        assert replied(c, chat["id"], run_id)["messages_list"][-1]["content"] == "Linked."
        wrote = related(c, "people:ada", table="wrote")["records"]
        assert sorted(ids(wrote)) == ["notes:a", "notes:roses"]
    names = {"list_tables", "query", "search_records", "create_record", "get_related"}
    assert names | {"relate_records", "unrelate"} <= set(model.tools(1))
    schema = next(
        t for t in model.requests[1]["tools"] if t["function"]["name"] == "search_records"
    )
    assert schema["function"]["parameters"]["properties"]["query"]["type"] == "string"


def test_statements_are_split_outside_quotes_comments_and_blocks():
    from jig.database import statements

    text = (
        "SELECT * FROM a WHERE t = 'x;y'; -- DELETE a;\n"
        'IF true { DELETE b; CREATE c }; /* ; */ update d SET e = "; ";;'
    )
    said = statements.statements(text)
    assert len(said) == 3
    assert [statements.changes_records(s) for s in said] == [False, False, True]
