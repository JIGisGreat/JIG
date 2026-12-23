"""Translation's template (docs/architecture/i18n/keys.md#the-template): the engine's strings, and
the committed template keeping up with them, which `npm run check` can't see without Python."""

from __future__ import annotations

import json
from pathlib import Path
from textwrap import dedent

from jig.i18n import SEPARATOR, messages, plurals, strings
from jig.node import Input, Node, Output, Property, node
from jig.registry import Registry, default_registry

TEMPLATE = Path(__file__).parents[2] / "src" / "lib" / "i18n" / "template.json"


def key(text: str) -> str:
    return f"node{SEPARATOR}{text}"


def test_a_nodes_text_is_found_with_the_context_node():
    @node("test.greet", label="Greet", category="Text", description="Say hello to {files}.")
    class Greet(Node):
        mode = Input("enum", options=["warm", ("cool", "Cool Down")], description="  How\n  warm")
        text = Output("string")

        def run(self, mode: str) -> dict:
            return {"text": mode}

    reg = Registry()
    reg.register(Greet)
    reg.menu = [("Say", ["test.greet"])]
    found = strings(reg)
    for text in ("Greet", "Text", "Mode", "Warm", "Cool Down", "How\nwarm"):
        assert "node:test.greet" in found[key(text)]
    # A description keeps its `{files}`, which the editor fills in.
    assert key("Say hello to {files}.") in found
    assert found[key("Say")] == ["menu"]
    assert "type:string" in found[key("String")]


def test_a_nodes_text_given_a_context_of_its_own_is_found_with_it():
    @node("test.tune", label="In", category="Text", label_context="compositing")
    class Tune(Node):
        key = Input("enum", options=[("", "Any", "music"), ("c", "C")], context="music")
        text = Output("string", name="Key")

        def run(self, key: str) -> dict:
            return {"text": key}

    reg = Registry()
    reg.register(Tune)
    found = strings(reg)
    for context, text in (("compositing", "In"), ("music", "Key"), ("music", "Any")):
        assert found[f"node-{context}{SEPARATOR}{text}"] == ["node:test.tune"]
    # The rest keep the context `node`, and the descriptor says which have one of their own.
    assert "node:test.tune" in found[key("Key")] and "node:test.tune" in found[key("C")]
    d = reg.described(reg.nodes["test.tune"])
    assert d["label_context"] == "compositing"
    assert d["inputs"][0]["context"] == "music"
    assert d["inputs"][0]["options"][0]["context"] == "music"
    assert "context" not in d["outputs"][0]


def test_a_property_s_context_reaches_its_descriptor():
    @node("test.mode", label="Mode", category="Text")
    class Mode(Node):
        mode = Property(options=[("a", "A"), ("b", "B")], context="music")
        text = Output("string")

        def run(self) -> dict:
            return {"text": ""}

    reg = Registry()
    reg.register(Mode)
    d = reg.described(reg.nodes["test.mode"])
    assert d["properties"][0]["context"] == "music"


def test_the_committed_template_has_the_engines_strings():
    """When this fails, run `npm run i18n:template` and commit the template."""
    template = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    committed = {
        k: used
        for k, e in template.items()
        if (used := [u for u in e["used"] if not u.startswith("src/")])
    }
    assert committed == {**strings(default_registry()), **messages()}
    engine = {k: e for k, e in template.items() if k.startswith("engine")}
    assert {k: e["plural"] for k, e in engine.items() if "plural" in e} == plurals()


def test_an_error_that_is_said_written_out_is_a_message_with_the_context_engine(tmp_path):
    def write(path: str, text: str) -> None:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(dedent(text), encoding="utf-8")

    write("messages.py", "class Said(Exception): ...\n")
    write("operations/__init__.py", "")
    write(
        "operations/errors.py",
        """
        from ..messages import Said

        class Invalid(Said, ValueError): ...
        class NotFound(Said, LookupError): ...
    """,
    )
    write("operations/base.py", "from .errors import Invalid, NotFound\n")
    write(
        "operations/things.py",
        """
        from .base import Invalid, NotFound

        def f(name):
            raise NotFound("no thing {name}", name=name)

        def g(e):
            raise Invalid(str(e))
    """,
    )
    # Another module's error, through its package, and a node's, its text after its path.
    write("git/__init__.py", "from .running import GitError\n")
    write(
        "git/running.py",
        """
        from .. import messages

        class GitError(messages.Said): ...
        class Invalid(GitError): ...
    """,
    )
    write(
        "calls.py",
        """
        from .messages import Said

        class NodeError(Said): ...
    """,
    )
    write(
        "uses.py",
        """
        from . import git
        from .calls import NodeError
        from .git import running

        raise git.GitError("no repository at {path}", path=".")
        raise running.Invalid("no remote {name}", name="origin")
        raise NodeError(node.path, "List is {type}, not a list", type="str")
    """,
    )
    # A message chosen before it's raised is marked, in a table or as an argument.
    write(
        "tables.py",
        """
        from .messages import msg

        WHY = {"SAFETY": msg("{model} stopped for safety")}
        run(call, msg("{url} wouldn't make the folder"))
    """,
    )
    # What the engine says that isn't an error.
    write(
        "words.py",
        """
        from .messages import Message

        said = Message("every {n} days", n=2)
    """,
    )
    # An error of the same name that isn't one isn't a message.
    write(
        "web.py",
        """
        class Invalid(Exception): ...

        raise Invalid("not ours")
    """,
    )
    # A message with plural forms, said or chosen before it's said.
    write(
        "counts.py",
        """
        from .messages import counted, plural

        EVERY = plural("every hour", "every {n} hours")
        said = counted("{n} folder", "{n} folders", n=2)
    """,
    )
    assert plurals(tmp_path) == {
        f"engine{SEPARATOR}every hour": "every {n} hours",
        f"engine{SEPARATOR}{{n}} folder": "{n} folders",
    }
    assert messages(tmp_path) == {
        f"engine{SEPARATOR}List is {{type}}, not a list": ["engine/jig/uses.py"],
        f"engine{SEPARATOR}no remote {{name}}": ["engine/jig/uses.py"],
        f"engine{SEPARATOR}no repository at {{path}}": ["engine/jig/uses.py"],
        f"engine{SEPARATOR}no thing {{name}}": ["engine/jig/operations/things.py"],
        f"engine{SEPARATOR}{{model}} stopped for safety": ["engine/jig/tables.py"],
        f"engine{SEPARATOR}{{url}} wouldn't make the folder": ["engine/jig/tables.py"],
        f"engine{SEPARATOR}every {{n}} days": ["engine/jig/words.py"],
        f"engine{SEPARATOR}every hour": ["engine/jig/counts.py"],
        f"engine{SEPARATOR}{{n}} folder": ["engine/jig/counts.py"],
    }


def test_a_counted_message_says_its_form_and_sends_its_plural():
    from jig.messages import Message, counted

    one, many = counted("{n} hour", "{n} hours", n=1), counted("{n} hour", "{n} hours", n=3)
    assert (str(one), str(many)) == ("1 hour", "3 hours")
    assert many.said() == {"id": "{n} hour", "plural": "{n} hours", "values": {"n": "3"}}
    assert Message.taken(str(many), many.said()) == many


def test_a_run_that_ended_without_a_reason_doesn_t_repeat_its_status():
    from types import SimpleNamespace

    from jig.operations import Invalid
    from jig.operations.agent_sends import AgentSendOps

    def ended(status, error=None):
        return SimpleNamespace(status=status, error=error)

    for status, said in (("held", "the agent was held"), ("cancelled", "the agent was cancelled")):
        try:
            AgentSendOps._reply(ended(status))  # type: ignore[arg-type]
        except Invalid as e:
            assert str(e) == said
    try:
        AgentSendOps._reply(ended("failed", {"message": "boom"}))  # type: ignore[arg-type]
    except Invalid as e:
        assert str(e) == "the agent failed: boom"


def test_an_error_raised_with_a_counted_message_keeps_its_plural():
    from jig.messages import counted
    from jig.operations import Invalid

    e = Invalid(counted("{n} hour", "{n} hours", n=3))
    assert str(e) == "3 hours"
    assert e.said() == {"id": "{n} hour", "plural": "{n} hours", "values": {"n": "3"}}
    assert str(Invalid(counted("{n} hour", "{n} hours", n=1))) == "1 hour"
    assert "plural" not in Invalid("No {name}", name="x").said()


def test_an_error_keeps_its_english_and_carries_its_id_and_values():
    from jig.messages import message_of
    from jig.operations import Invalid, NotFound

    e = NotFound("no task {task}: {why} {kind, label}", task="'a'", why=3)
    assert str(e) == "no task 'a': 3 {kind, label}"
    assert message_of(e) == {
        "id": "no task {task}: {why} {kind, label}",
        "values": {"task": "'a'", "why": "3"},
    }
    # Raised with another's text, it carries that one's message.
    try:
        try:
            raise e
        except NotFound as inner:
            raise Invalid(str(inner)) from inner
    except Invalid as outer:
        assert message_of(outer) == message_of(e)
    assert message_of(ValueError("plain")) is None


def test_what_the_engine_says_carries_words_of_its_own_in_their_place():
    from datetime import datetime

    from jig.messages import Dated, Listed, Message, message_of
    from jig.operations import Invalid

    when = Message("once, on {when}", when=Dated(datetime(2026, 11, 3, 9, 0)))
    said = Message(
        "{mail} from {senders}",
        mail=Message("when mail comes to “{folder}”", folder="Bills"),
        senders=Listed(["a@b.ca", "c@d.ca"], either=True),
    )
    assert str(when) == "once, on Tue 3 Nov 2026 at 09:00"
    assert str(said) == "when mail comes to “Bills” from a@b.ca or c@d.ca"
    assert said.said() == {
        "id": "{mail} from {senders}",
        "values": {
            "mail": {"id": "when mail comes to “{folder}”", "values": {"folder": "Bills"}},
            "senders": {"list": ["a@b.ca", "c@d.ca"], "or": True},
        },
    }
    assert when.said()["values"]["when"] == {"date": "2026-11-03T09:00"}
    # Taken back from what was sent, as a task's history keeps a run's error.
    assert Message.taken(str(said), said.said()) == said
    assert Message.taken("plain", None) == "plain"
    # An error raised with one says it, and another error's message is a value in its place.
    e = Invalid(when)
    assert str(e) == str(when) and message_of(e) == when.said()
    inner = Invalid("no thing {name}", name="x")
    outer = Invalid("Couldn't: {error}", error=inner)
    assert message_of(outer) == {
        "id": "Couldn't: {error}",
        "values": {"error": {"id": "no thing {name}", "values": {"name": "x"}}},
    }


def test_a_refusal_sends_its_message_beside_its_detail(tmp_path):
    from fastapi.testclient import TestClient

    from jig.app import create_app
    from jig.paths import Paths

    c = TestClient(create_app(paths=Paths.under(tmp_path), log_stderr=False))
    r = c.get("/api/tasks/nope")
    assert r.status_code == 404
    assert r.json() == {
        "detail": "no task 'nope'",
        "message": {"id": "no task {task_id}", "values": {"task_id": "'nope'"}},
    }


def test_a_failed_run_sends_its_node_s_message(tmp_path):
    from test_operations import client, one

    c = client(tmp_path)
    done = one(c, "file.load", {"folder": "", "file": "gone.txt"}, "contents")
    assert done["status"] == "failed"
    error = done["error"]
    assert error["node"] == "n" and error["message"].startswith("No file at ")
    assert error["said"] == {"id": "No file at {path}", "values": {"path": error["message"][11:]}}


def test_a_document_s_validator_and_the_queue_say_messages():
    import pytest
    from pydantic import ValidationError

    from jig import tasks
    from jig.messages import Message, said_of
    from jig.runs.choosing import _waited

    with pytest.raises(ValidationError) as caught:
        tasks.TaskList.model_validate({"id": "no good", "name": "x"})
    said = tasks.message(caught.value)
    assert str(said) == "id: invalid list id 'no good'"
    assert said_of(said) == {
        "id": "{where}: {error}",
        "values": {
            "where": "id",
            "error": {"id": "invalid list id {id}", "values": {"id": "'no good'"}},
        },
    }
    assert _waited(300) == Message("has waited {n} min", n=5)


def test_a_message_with_a_context_and_a_time_of_day_are_sent_for_the_editor_to_look_up():
    from jig.automations.documents import Trigger
    from jig.automations.words import describe
    from jig.messages import Clocked, Message, contextual

    said = contextual("Open", "task").said()
    assert said == {"id": "Open", "values": {}, "context": "task"}
    assert Message.taken("Open", said) == contextual("Open", "task")
    assert f"engine-task{SEPARATOR}Open" in messages()
    assert f"engine{SEPARATOR}Open" in messages()

    words = describe(
        Trigger(kind="schedule", repeat="days", days=[0, 1, 2, 3, 4, 5, 6], times=["01:00"])
    )
    assert str(words) == "every day at 01:00"
    assert words.said()["values"]["times"] == {"list": [{"time": "01:00"}], "or": False}
    assert Message.taken("", words.said()) == words
    taken = Message.taken("", {"id": "x", "values": {"t": {"time": "01:00"}}})
    assert isinstance(taken, Message) and taken.values["t"] == Clocked("01:00")
