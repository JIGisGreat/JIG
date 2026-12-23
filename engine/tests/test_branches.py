"""Chats as a graph with branches: edits and regenerated replies as versions, switching between
them, and chats from before branches (docs/ai/context.md#history-as-a-graph)."""

from __future__ import annotations

from helpers import state
from test_agents import Model, client, make_agent, replied, reply_of, say, send, wait_run
from test_resources import one_node, run_outputs


def said(chat: dict) -> list[str]:
    return [m["content"] for m in chat["messages_list"]]


def on_loop(c, fn, *args):
    """An async operation called from a test, on the client's event loop."""
    assert c.portal is not None
    return c.portal.call(fn, *args)


def query(c, text: str, **variables):
    """SurrealQL in `system`, as JIG's own operations run it."""
    return on_loop(c, state(c).ops.chats._run, text, variables)


def test_edit_and_regenerate_start_branches_beside_the_old(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("A"), say("B"), say("C"), say("D"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        sent = send(c, cid, "first")
        wait_run(c, sent["run"])
        first = replied(c, cid, sent["run"])
        assert said(first) == ["first", "A"] and first["messages"] == 2
        assert not any("versions" in m for m in first["messages_list"])

        # Regenerating answers the same message again, the old reply kept beside the new.
        again = c.post(f"/api/chats/{cid}/regenerate").json()
        wait_run(c, again["run"])
        done = replied(c, cid, again["run"])
        assert said(done) == ["first", "B"] and done["messages"] == 2
        user, reply = done["messages_list"]
        assert user["id"] == first["messages_list"][0]["id"]
        assert len(reply["versions"]) == 2 and reply["versions"][-1] == done["branch"]

        # Editing makes a version of the message, the replies following each.
        edited = send(c, cid, "edited", edit=user["id"])
        wait_run(c, edited["run"])
        done = replied(c, cid, edited["run"])
        assert said(done) == ["edited", "C"]
        assert len(done["messages_list"][0]["versions"]) == 2

        # Update Chat shows the first version again, with the reply it was last shown with.
        shown = c.patch(
            f"/api/chats/{cid}", json={"branch": done["messages_list"][0]["versions"][0]}
        ).json()
        back = c.get(f"/api/chats/{cid}").json()
        assert back["branch"] == shown["branch"] and said(back) == ["first", "B"]
        older = back["messages_list"][1]["versions"][0]
        c.patch(f"/api/chats/{cid}", json={"branch": older})
        assert said(c.get(f"/api/chats/{cid}").json()) == ["first", "A"]

        # The next turn's History is the branch shown, ids and all.
        wait_run(c, send(c, cid, "more")["run"])
        done = reply_of(c, cid, 4)
        assert said(done) == ["first", "A", "more", "D"]
        assert model.sent(3) == [
            {"role": "user", "content": "first"},
            {"role": "assistant", "content": "A"},
            {"role": "user", "content": "more"},
        ]

        # Every message follows the one before it; the versions follow the same one.
        ids = [m["id"] for m in done["messages_list"]]
        edges = query(c, "SELECT VALUE [<string>in, <string>out] FROM follows")
        pairs = {(i.removeprefix("message:"), o.removeprefix("message:")) for i, o in edges}
        assert {(ids[1], ids[0]), (ids[2], ids[1]), (ids[3], ids[2])} <= pairs
        assert len(edges) == 5  # A and B, C, "more" and D: the edit is first, following none
        # Branches not shown know since when.
        branches = on_loop(c, state(c).ops.chats.branches, cid)
        assert {b["id"] for b in branches if not b["left"]} == {
            b["id"] for b in branches if b["id"] == done["branch"] or not b["parent"]
        } | {next(b["parent"] for b in branches if b["id"] == done["branch"])}
        assert c.patch(f"/api/chats/{cid}", json={"branch": "nope"}).status_code == 404


def test_old_branches_are_cleared_after_keep_old_branches(tmp_path, monkeypatch):
    Model(monkeypatch, say("A"), say("B"), say("C"))
    environ = {"JIG_KEEP_BRANCHES": "0"}
    with client(tmp_path, environ) as c:
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        wait_run(c, send(c, cid, "first")["run"])
        first = reply_of(c, cid, 2)
        wait_run(c, c.post(f"/api/chats/{cid}/regenerate").json()["run"])
        b = reply_of(c, cid, 2)
        user = first["messages_list"][0]
        wait_run(c, send(c, cid, "edited", edit=user["id"])["run"])
        shown = reply_of(c, cid, 2)
        assert said(shown) == ["edited", "C"] and "versions" in shown["messages_list"][0]
        clear = one_node("chats.clear_old_branches", {}, "deleted", "int")
        long_ago = "UPDATE branch SET left = time::now() - 40d WHERE left != NONE"

        # At 0 they're kept until the chat is deleted.
        query(c, long_ago)
        assert run_outputs(c, clear) == {"o": 0}

        # A branch is kept while one leaving it is: B's keeps what A and B both left.
        environ["JIG_KEEP_BRANCHES"] = "30"
        query(
            c,
            "UPDATE branch SET left = time::now() WHERE id = type::record('branch', $b)",
            b=b["branch"],
        )
        assert run_outputs(c, clear) == {"o": 1}
        c.patch(f"/api/chats/{cid}", json={"branch": user_versions(c, cid)[0]})
        assert said(c.get(f"/api/chats/{cid}").json()) == ["first", "B"]
        c.patch(f"/api/chats/{cid}", json={"branch": shown["branch"]})

        # Then those go too, with their messages; the shown conversation stays as it was.
        query(c, long_ago)
        assert run_outputs(c, clear) == {"o": 2}
        after = c.get(f"/api/chats/{cid}").json()
        assert said(after) == ["edited", "C"] and "versions" not in after["messages_list"][0]
        assert len(query(c, "SELECT * FROM message")) == 2
        assert len(query(c, "SELECT * FROM follows")) == 1


def user_versions(c, cid: str) -> list[str]:
    return c.get(f"/api/chats/{cid}").json()["messages_list"][0]["versions"]


def test_chats_from_before_branches_get_theirs_at_start_up(tmp_path, monkeypatch):
    Model(monkeypatch, say("A"), say("B"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        wait_run(c, send(c, cid, "one")["run"])
        reply_of(c, cid, 2)
        wait_run(c, send(c, cid, "two")["run"])
        before = reply_of(c, cid, 4)
        # As they were: no branches, nothing following anything.
        query(
            c,
            "DELETE follows; DELETE branch; UPDATE message UNSET branch; UPDATE chat UNSET branch",
        )
    with client(tmp_path) as c:
        after = c.get(f"/api/chats/{cid}").json()
        assert said(after) == said(before) and after["messages"] == 4 and after["branch"]
        assert len(query(c, "SELECT * FROM follows")) == 3
        assert on_loop(c, state(c).ops.chats.link) == 0  # once
