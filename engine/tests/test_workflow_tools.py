"""A workflow as an agent's tool: which of its inputs a model has to fill
(docs/ai/tools/workflows-as-tools.md)."""

from __future__ import annotations

import json
from pathlib import Path

from helpers import IN, OUT, link, node, sock
from test_agents import Model, call, client, run_agent, save, say

from jig.document import Workflow

DEFAULTS = Path(__file__).parents[1] / "jig/defaults/workflows"


def _shout(optional: bool) -> dict:
    """A workflow joining a Text, which has to be given, and a Suffix, empty by default."""
    suffix = {**sock("s", "string", "Suffix", ""), **({"optional": True} if optional else {})}
    return {
        "id": "shout",
        "name": "Shout",
        "root": "root",
        "groups": {
            "root": {
                "name": "Shout",
                "asset": {"description": "Make text loud"},
                "interface": {
                    "inputs": [sock("t", "string", "Text", ""), suffix],
                    "outputs": [sock("r", "string", "Loud")],
                },
                "nodes": [IN, node("j", "text.join"), OUT],
                "links": [
                    link("in", "t", "j", "strings"),
                    link("in", "s", "j", "strings"),
                    link("j", "string", "out", "r"),
                ],
            }
        },
    }


def _schema(c, ref: str) -> dict:
    found = c.post("/api/tools", json={"tools": [{"kind": "workflow", "ref": ref}]}).json()
    tool = found["tools"][0]
    assert tool["available"], tool.get("why")
    return tool["parameters"]


def test_an_optional_input_needn_t_be_filled_and_keeps_its_default(tmp_path, monkeypatch):
    """An input marked Optional isn't required of the model, even with an empty default; left
    out, it keeps its default. One that isn't marked, with an empty default, is required."""
    with client(tmp_path) as c:
        save(c, _shout(optional=False))
        assert _schema(c, "lib:shout:root")["required"] == ["text", "suffix"]
        save(c, _shout(optional=True))
        assert _schema(c, "lib:shout:root")["required"] == ["text"]
        Model(monkeypatch, call("shout", text="hi"), say("Done"))
        out, _ = run_agent(c, [{"kind": "workflow", "ref": "lib:shout:root"}])
        assert out["calls"][0]["ok"] is True
        assert out["h"][2]["content"] == '{"Loud": "hi"}'


def test_optional_is_saved_only_when_set():
    doc = Workflow.model_validate(_shout(optional=True)).dump()
    a, b = doc["groups"]["root"]["interface"]["inputs"]
    assert "optional" not in a and b["optional"] is True
    assert "optional" not in doc["groups"]["root"]["interface"]["outputs"][0]


def test_generate_image_s_model_files_needn_t_be_given_as_a_tool(tmp_path):
    """Its three model files, empty for the default image model's, are optional: only Prompt has
    to be given (E150)."""
    with client(tmp_path) as c:
        save(c, json.loads((DEFAULTS / "default-generate-image.json").read_text()))
        assert _schema(c, "lib:default-generate-image:root")["required"] == ["prompt"]


def test_generate_video_needs_only_its_prompt_as_a_tool(tmp_path):
    """Its Image, empty From Text, is optional, as its files are (E150)."""
    with client(tmp_path) as c:
        save(c, json.loads((DEFAULTS / "default-generate-video.json").read_text()))
        assert _schema(c, "lib:default-generate-video:root")["required"] == ["prompt"]
