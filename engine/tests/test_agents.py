"""The helpers the agent, chat and model tests share: a scripted model, a behaviour and an
agent made, a turn sent and waited for (docs/ai/agents/README.md)."""

from __future__ import annotations

import json
import queue
import re
import threading
import time
from typing import Any

import httpx2 as httpx
from fastapi.testclient import TestClient
from helpers import OUT, link, node, sock

from jig.app import create_app
from jig.compiler import compile_workflow
from jig.document import Workflow
from jig.paths import Paths
from jig.providers import ollama
from jig.registry import default_registry


def client(tmp_path, environ: dict | None = None) -> TestClient:
    return TestClient(
        create_app(
            static_dir=tmp_path / "none",
            paths=Paths.under(tmp_path),
            environ={} if environ is None else environ,
            log_stderr=False,
        )
    )


def ndjson(*chunks) -> httpx.Response:
    return httpx.Response(200, content="".join(json.dumps(c) + "\n" for c in chunks).encode())


def say(text: str) -> list[dict]:
    return [{"message": {"content": text}}, {"message": {"content": ""}, "done": True}]


def call(name: str, /, **arguments) -> list[dict]:
    return [
        {
            "message": {
                "content": "",
                "tool_calls": [{"function": {"name": name, "arguments": arguments}}],
            }
        },
        {"message": {"content": ""}, "done": True},
    ]


# How Name Chat's prompt starts, and the title the mock answers it with (docs/ai/agents/chats.md).
NAMING = "Name this conversation"
TITLE = "A Named Chat"


class Model:
    """Answers each /api/chat with the next scripted reply, and keeps what it was sent. Name
    Chat's request for a title is answered apart, with TITLE, and kept in `named`."""

    def __init__(self, monkeypatch, *replies, window: int | None = None):
        self.replies: list[Any] = list(replies)
        self.requests: list[dict] = []
        self.named: list[dict] = []
        self.title = f'"{TITLE}."'  # what Name Chat is answered with
        self.window = window  # the context window /api/ps says it's loaded with
        self.asked_window = 0
        monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(self.handle))

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/ps":
            self.asked_window += 1
            loaded = [{"name": "tiny:latest", "context_length": self.window}]
            return httpx.Response(200, json={"models": loaded if self.window else []})
        if request.url.path == "/api/tags":  # its trained context isn't known
            return httpx.Response(200, json={"models": []})
        body = json.loads(request.content)
        if body["messages"][-1]["content"].startswith(NAMING):
            self.named.append(body)
            return ndjson(*say(self.title))
        self.requests.append(body)
        if not self.replies:
            return ndjson(*say("(no more replies)"))
        reply: Any = self.replies.pop(0)
        if callable(reply):
            reply = reply(body)
        if isinstance(reply, httpx.Response):
            return reply
        return ndjson(*reply)

    def tools(self, i: int = 0) -> list[str]:
        return [t["function"]["name"] for t in self.requests[i].get("tools") or []]

    def sent(self, i: int = 0) -> list[dict]:
        """The messages of request i without the date the Agent node adds (Tell It the Date)."""
        return undated(self.requests[i]["messages"])


DATED = re.compile(r"(?:\n\n)?Today is \w+day, \d{4}-\d\d-\d\d\.$")


def undated(messages: list[dict]) -> list[dict]:
    out = []
    for m in messages:
        if m["role"] == "system":
            m = {**m, "content": DATED.sub("", m["content"])}
            if not m["content"]:
                continue
        out.append(m)
    return out


AGENT_LINKS = [
    link("in", "agent_message", "agent", "message"),
    link("in", "agent_images", "agent", "images"),
    link("in", "agent_history", "agent", "history"),
    link("in", "agent_model", "agent", "model"),
    link("in", "agent_system", "agent", "system"),
    link("in", "agent_tools", "agent", "tools"),
    link("in", "agent_skills", "agent", "skills"),
    link("in", "agent_max_steps", "agent", "max_steps"),
    link("in", "agent_thinking", "agent", "thinking"),
    link("in", "agent_temperature", "agent", "temperature"),
    link("in", "agent_context", "agent", "context_length"),
    link("agent", "reply", "out", "agent_reply"),
    link("agent", "history", "out", "agent_history"),
]


# The Agent node's options an agent's settings feed (docs/ai/agents/behaviours.md).
TUNED = {
    "options": [
        {"id": "temperature", "name": "Temperature", "type": "float"},
        {"id": "context_length", "name": "Context Length", "type": "int"},
    ]
}


def behaviour(wf_id: str = "agentwf", name: str = "Behaviour", **agent_values) -> dict:
    return {
        "id": wf_id,
        "name": name,
        "root": "root",
        "groups": {
            "root": {
                "name": name,
                "usage": "behaviour",
                "interface": {"inputs": [], "outputs": []},
                "asset": {"description": "An agent"},
                "nodes": [
                    node("in", "agent.input"),
                    node("agent", "ai.agent", values=agent_values, items=TUNED),
                    node("out", "agent.output"),
                ],
                "links": AGENT_LINKS,
            }
        },
    }


def own_output(doc: dict) -> dict:
    """A behaviour with a Group Output beside its Agent Output, giving its reply in capitals
    as an output of its own, Loud (docs/ai/agents/behaviours.md)."""
    doc = json.loads(json.dumps(doc))
    g = doc["groups"]["root"]
    g["interface"]["outputs"].append(sock("loud", "string", "Loud"))
    g["nodes"] += [node("u", "text.case", values={"case": "upper"}), node("gout", OUT["type"])]
    g["links"] += [link("agent", "reply", "u", "string"), link("u", "string", "gout", "loud")]
    return doc


def save(c: TestClient, doc: dict) -> None:
    res = c.put(f"/api/workflows/{doc['id']}", json=doc)
    assert res.status_code == 200, res.text


def make_agent(c: TestClient, tools: list | None = None, **values) -> dict:
    save(c, behaviour())
    res = c.post(
        "/api/agents",
        json={
            "name": "Helper",
            "behaviour": "lib:agentwf:root",
            "values": {"agent_model": "tiny", "agent_tools": tools or [], **values},
        },
    )
    assert res.status_code == 200, res.text
    return res.json()


# How long a test waits for a run before taking it as stuck, in seconds.
RUN_TIMEOUT = 30.0


def wait_run(c: TestClient, run_id: str, timeout: float = RUN_TIMEOUT) -> list[dict]:
    """The run's events, once it's done. One not done within `timeout` seconds fails the test
    with the events it sent, rather than hanging the suite (B47)."""
    events: list[dict] = []
    got: queue.Queue = queue.Queue()
    end = time.monotonic() + timeout
    with c.websocket_connect(f"/api/runs/{run_id}") as ws:

        def receive() -> None:
            # The test client's receive can't time out, so it's waited on from a thread.
            while True:
                try:
                    e = ws.receive_json()
                except Exception as error:  # the socket closed
                    got.put(error)
                    return
                got.put(e)
                if e["type"] == "done":
                    return

        threading.Thread(target=receive, daemon=True).start()
        while True:
            try:
                e = got.get(timeout=max(0.0, end - time.monotonic()))
            except queue.Empty:
                seen = [x["type"] for x in events]
                stuck = f"run {run_id} not done in {timeout}s; it sent {seen}"
                raise AssertionError(stuck) from None
            if isinstance(e, Exception):
                raise e
            events.append(e)
            if e["type"] == "done":
                return events


def reply_of(c: TestClient, chat_id: str, count: int, timeout: float = 5.0) -> dict:
    """The chat once it has `count` messages (a reply is saved just after its run ends)."""
    end = time.time() + timeout
    while True:
        chat = c.get(f"/api/chats/{chat_id}").json()
        if len(chat["messages_list"]) >= count or time.time() > end:
            return chat
        time.sleep(0.02)


def replied(c: TestClient, chat_id: str, run_id: str, timeout: float = 5.0) -> dict:
    """The chat once the reply from a run is saved in it."""
    end = time.time() + timeout
    while True:
        chat = c.get(f"/api/chats/{chat_id}").json()
        if any(m.get("run") == run_id for m in chat["messages_list"]) or time.time() > end:
            return chat
        time.sleep(0.02)


def send(c: TestClient, chat_id: str, text: str, **kw) -> dict:
    res = c.post(f"/api/chats/{chat_id}/send", json={"text": text, **kw})
    assert res.status_code == 200, res.text
    return res.json()


def issues(doc: dict) -> list[str]:
    plan = compile_workflow(Workflow.model_validate(doc), default_registry())
    return [i.message for i in plan.issues if i.severity == "error"]


def run_agent(c: TestClient, tools: list, message: str = "Go", **values) -> tuple[dict, list]:
    """Run an Agent node on its own, with tools; returns its outputs and the run's events."""
    doc = {
        "id": "solo",
        "name": "Solo",
        "root": "root",
        "groups": {
            "root": {
                "name": "Solo",
                "interface": {
                    "inputs": [],
                    "outputs": [
                        sock("reply", "string"),
                        sock("calls", "json"),
                        sock("h", "messages"),
                    ],
                },
                "nodes": [
                    node(
                        "agent",
                        "ai.agent",
                        values={"model": "tiny", "message": message, "tools": tools, **values},
                        items=TUNED,
                    ),
                    OUT,
                ],
                "links": [
                    link("agent", "reply", "out", "reply"),
                    link("agent", "calls", "out", "calls"),
                    link("agent", "history", "out", "h"),
                ],
            }
        },
    }
    body = c.post("/api/run", json={"workflow": doc}).json()
    assert body["ok"], body
    events = wait_run(c, body["run"])
    result = next((e for e in events if e["type"] == "result"), {"outputs": {}})
    return result["outputs"], events


def wait_for(fn, timeout: float = 5.0):
    end = time.time() + timeout
    while time.time() < end:
        got = fn()
        if got:
            return got
        time.sleep(0.02)
    raise AssertionError("timed out")


def chats_titled(c: TestClient, title: str, timeout: float = 5.0) -> list[dict]:
    end = time.time() + timeout
    while True:
        found = [x for x in c.get("/api/chats").json()["chats"] if x["title"] == title]
        if found or time.time() > end:
            return found
        time.sleep(0.02)


def catalogue(c, path: str) -> str:
    res = c.post("/api/catalogues", json={"path": path})
    assert res.status_code == 200, res.text
    return res.json()["catalogue"]["id"]


def resources(c) -> dict[str, dict]:
    return {r["key"]: r for r in c.get("/api/resources").json()["resources"]}


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_an_agents_icon_takes_a_colour(tmp_path):
    """An agent's icon is drawn in the theme's primary or accent, or a colour of the user's own
    (E45); empty is the text's, and nothing else goes into a style."""
    with client(tmp_path) as c:
        agent = make_agent(c)
        url = f"/api/agents/{agent['id']}"
        done = c.patch(url, json={"icon": "lucide:rocket", "icon_colour": "#ff8800"}).json()
        assert (done["icon"], done["icon_colour"]) == ("lucide:rocket", "#ff8800")
        listed = c.get("/api/agents").json()
        assert listed["agents"][0]["icon_colour"] == "#ff8800"
        assert c.patch(url, json={"icon_colour": "red; x: y"}).status_code == 400
        assert c.patch(url, json={"icon_colour": ""}).json()["icon_colour"] is None


def test_an_agents_replies_are_read_in_its_voice(tmp_path):
    """An agent's Voice is one of Speak Text's, empty for Phonon's default
    (docs/editors/chat/composer.md#reading-aloud)."""
    with client(tmp_path) as c:
        agent = make_agent(c)
        assert agent["voice"] == ""
        url = f"/api/agents/{agent['id']}"
        assert c.patch(url, json={"voice": "freya"}).json()["voice"] == "freya"
        refused = c.patch(url, json={"voice": "hal"})
        assert refused.status_code == 400 and "Voice is one of Phonon's" in refused.text
        assert c.get(url).json()["voice"] == "freya"
        assert c.patch(url, json={"voice": ""}).json()["voice"] == ""
