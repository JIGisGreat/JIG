"""Media as references (docs/graph/images/image-values.md#media-as-references): a tool's Media given
to a model as `media:<id>`, taken back whole, kept by a chat and swept as images are. Trim and Speed
only add steps, so no FFmpeg is needed."""

import json

import pytest
from helpers import state
from test_agents import Model, call, client, run_agent, say
from test_images import aged

from jig import media, references
from jig.operations.base import NotFound

TOOLS = [{"kind": "node", "ref": "media.trim"}, {"kind": "node", "ref": "media.speed"}]


def test_a_recipe_is_kept_once_and_found_wherever_it_is_given(tmp_path):
    store = media.Recipes(tmp_path / "media")
    a = {"source": "/files/clip.mp4", "steps": [{"op": "trim", "start": 0, "end": 1}]}
    ref = store.put(a)
    # The same recipe, its keys in another order, is the same file.
    assert store.put(dict(reversed(list(a.items())))) == ref
    found = media.references.media_id(ref)
    assert found and store.get(found) == a

    def find(i):
        return store.get(i)

    assert media.resolved(ref, find) == a
    assert media.resolved(f"  {ref} ", find) == a
    # In a list, inside a recipe's parts or steps, and in JSON text.
    assert media.resolved([ref, "clip.mp4"], find) == [a, "clip.mp4"]
    inside = {"concat": [ref], "steps": [{"op": "mix_audio", "media": ref}]}
    mixed = {"concat": [a], "steps": [{"op": "mix_audio", "media": a}]}
    assert media.resolved(inside, find) == mixed
    assert media.resolved(json.dumps({"Media": ref}), find) == {"Media": a}
    # A path, or text that only looks like one, is left as it is.
    assert media.resolved("media:clip.mp4", find) == "media:clip.mp4"
    with pytest.raises(media.Invalid, match="is gone: run the tool that made it again"):
        media.resolved("media:0123456789abcdef", find)


def test_a_model_is_given_media_as_a_reference_and_passes_it_on_whole(tmp_path, monkeypatch):
    def speed(body):
        given = json.loads(body["messages"][-1]["content"])["Media"]
        return call("speed", media=given, factor=2)

    model = Model(monkeypatch, call("trim", media="clip.mp4", start=0, end=1), speed, say("Done"))
    with client(tmp_path) as c:
        ops = state(c).ops
        ops.paths.files.mkdir(parents=True, exist_ok=True)
        (ops.paths.files / "clip.mp4").write_bytes(b"")
        out, _ = run_agent(c, TOOLS)
        assert [x["ok"] for x in out["calls"]] == [True, True], out["calls"]
        trimmed = json.loads(model.requests[1]["messages"][-1]["content"])["Media"]
        faster = json.loads(model.requests[2]["messages"][-1]["content"])["Media"]
        assert media.references.media_id(trimmed) and media.references.media_id(faster)
        # The second has the first's steps: the model passed the recipe on, not the file.
        recipe = ops.recipes.get(media.references.media_id(faster))
        assert [s["op"] for s in recipe["steps"]] == ["trim", "speed"]
        assert recipe["source"] == str(ops.paths.files / "clip.mp4")

        # The kept run names them, so the sweep keeps them; once it's gone, they go.
        path = ops.recipes.find(media.references.media_id(faster))
        aged(path, references.KEEP_SECONDS + 60)
        assert c.portal is not None
        c.portal.call(ops.sweep_media)
        assert path.is_file()
        aged(path, references.KEEP_SECONDS + 60)
        ops.runs.clear_finished()
        c.portal.call(ops.sweep_media)
        assert not path.exists()


def test_a_chat_keeps_the_media_its_messages_name(tmp_path):
    c = client(tmp_path)
    ops = state(c).ops
    ref = ops.media_reference({"source": "/files/clip.mp4", "steps": []})
    found = media.references.media_id(ref)
    assert found
    ops.keep_chat_media("chat:abc", [json.dumps({"role": "tool", "content": {"Media": ref}})])
    ops.recipes.find(found).unlink()
    # Gone from the cache, the chat's copy is found for a run of that chat, and not for others.
    assert ops.media_from_references(ref, "chat:abc") == {"source": "/files/clip.mp4", "steps": []}
    with pytest.raises(NotFound, match="is gone"):
        ops.media_from_references(ref)
