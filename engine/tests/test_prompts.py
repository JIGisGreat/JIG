"""Prompt assets (docs/ai/prompts.md): the file, filling, names, export and import, and
placeholders read as the editor reads them."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from helpers import OUT, link, node, sock
from test_agents import client
from test_assets import doc, grp, run

from jig import automations, prompts

SUMMARIZE = {
    "name": "Summarize",
    "description": "A short summary",
    "template": "Summarize in {words} words:\n\n{text}",
    "variables": [{"name": "words", "type": "int", "default": 50}],
}


def make_prompt(c, **fields) -> dict:
    res = c.post("/api/prompts", json={**SUMMARIZE, **fields})
    assert res.status_code == 200, res.text
    return res.json()


def user(key: str, values: dict) -> dict:
    """A workflow whose root runs a linked prompt with `values` on its sockets."""
    return doc(
        "user",
        {
            "root": grp(
                [node("p", "core.group", group=key, values=values), OUT],
                [link("p", "text", "out", "r")],
                outputs=[sock("r", "string", "R")],
            ),
            key: {"name": "Linked", "nodes": [], "links": [], "link": {"prompt": key[7:]}},
        },
    )


def test_a_prompt_file_is_markdown_with_front_matter(tmp_path):
    with client(tmp_path) as c:
        made = make_prompt(c)
        # Named by an id, which its front matter holds too.
        pid = made["key"].removeprefix("prompt:")
        assert len(pid) == 32 and made["name"] == "Summarize"
        path = tmp_path / "data" / "prompts" / f"{pid}.md"
        text = path.read_text()
        assert text.startswith(f"---\nid: {pid}\nname: Summarize\n")
        assert text.endswith("---\nSummarize in {words} words:\n\n{text}\n")
        # Declared variables first; a placeholder that isn't declared is a string variable.
        names = [(v["name"], v["type"], v["found"]) for v in made["variables"]]
        assert names == [("words", "int", False), ("text", "string", True)]
        assert [s["id"] for s in made["interface"]["inputs"]] == ["words", "text"]
        assert made["interface"]["outputs"][0]["id"] == "text"


def test_a_prompt_written_by_hand_is_read_as_it_reads(tmp_path):
    folder = tmp_path / "prompts"
    folder.mkdir()
    (folder / "hi.md").write_text("Hello {name}, {{literally}}!")
    (folder / "broken.md").write_text("---\nname: Broken\n---\nA { here")
    store = prompts.PromptStore(folder)
    hi = store.get("hi")
    assert hi is not None and hi.name == "hi" and [v.name for v in hi.variables] == ["name"]
    assert prompts.fill(hi, {"name": "Sam"}) == "Hello Sam, {literally}!"
    broken = store.get("prompt:broken")
    assert broken is not None and broken.problem
    assert store.get("../x") is None


def test_prompts_and_skills_are_read_again_only_when_their_files_change(tmp_path, monkeypatch):
    from jig import agents

    folder = tmp_path / "prompts"
    folder.mkdir()
    for n in range(3):
        (folder / f"p{n}.md").write_text(f"Prompt {n}")
    (tmp_path / "skills" / "s").mkdir(parents=True)
    (tmp_path / "skills" / "s" / "SKILL.md").write_text("---\nname: S\n---\nDo it.")
    read: list[str] = []

    def counted(original):
        def read_one(path: Path):
            read.append(path.name)
            return original(path)

        return read_one

    monkeypatch.setattr(prompts.store, "read_prompt", counted(prompts.store.read_prompt))
    monkeypatch.setattr(agents.skills, "read_skill", counted(agents.skills.read_skill))
    store = prompts.PromptStore(folder)
    skills = agents.SkillStore(tmp_path / "skills")
    assert len(store.list()) == 3 and len(skills.list()) == 1
    assert len(read) == 4
    for _ in range(2):
        _ = (store.list(), skills.list(), store.get("p1"), skills.get("s"))
    assert len(read) == 4
    # Changed by hand: read again, and only that one.
    (folder / "p1.md").write_text("Prompt one, changed by hand")
    (tmp_path / "skills" / "s" / "SKILL.md").write_text("---\nname: Renamed\n---\nDo it.")
    p1 = store.get("p1")
    assert p1 is not None and p1.template == "Prompt one, changed by hand"
    assert [s.name for s in skills.list()] == ["Renamed"]
    assert read[4:] == ["p1.md", "SKILL.md"]
    # Deleted by hand: gone from the list.
    (folder / "p2.md").unlink()
    assert [p.id for p in store.list()] == ["p0", "p1"]


def test_filling_takes_values_then_defaults_then_empty(tmp_path):
    with client(tmp_path) as c:
        key = make_prompt(c)["key"]
        res = c.post(f"/api/prompts/{key}/fill", json={"values": {"text": "Long."}})
        assert res.json()["text"] == "Summarize in 50 words:\n\nLong."
        res = c.post(f"/api/prompts/{key}/fill", json={"values": {"words": "7"}})
        assert res.json()["text"] == "Summarize in 7 words:\n\n"
        assert c.post("/api/prompts/nope/fill", json={}).status_code == 404


def test_a_json_variable_is_filled_in_as_json():
    # As Format String (test_format_string_writes_lists_and_objects_as_json) and automations fill.
    v = {"rows": [{"a": 1}], "none": None, "n": 2, "on": True}
    assert prompts.format_text("{rows} {none} {n:.1f} {on}", v) == '[{"a": 1}] null 2.0 true'
    assert automations.fill("{rows} {none} {on} {nope} {", v) == "{rows} {none} {on} {nope} {"
    assert automations.fill("{rows} {none} {on} {nope}", v) == '[{"a": 1}] null true {nope}'


def test_placeholders_are_names_and_specs_are_capped():
    # QA-23: an attribute reached Python's objects, and a width allocated what it said.
    v = {"name": "x", "user": {"tags": ["a", "b"]}, "n": 3.14159}
    assert prompts.format_text("{user[tags][1]} {n:>8.2f} {name:_^5} {n:03.0f}", v) == (
        "b     3.14 __x__ 003"
    )
    for template in ("{name.__class__}", "{name.__class__.__mro__}", "{name[0]}"):
        with pytest.raises(ValueError):
            prompts.format_text(template, v)
    for template in ("{name:>1500000000}", "{n:.100000f}", "{name:{name}}"):
        with pytest.raises(ValueError):
            prompts.format_text(template, v)
    assert prompts.format_text("{name:>1000}", v) == " " * 999 + "x"
    with pytest.raises(ValueError, match="1000 at most"):
        prompts.format_text("{name:>{w}}", {**v, "w": 10**9})
    # An automation's message is sent as written rather than filled so.
    assert automations.fill("{name.__class__}", v) == "{name.__class__}"


def test_variables_are_checked(tmp_path):
    with client(tmp_path) as c:
        for bad in (
            [{"name": "two words"}],
            [{"name": "a"}, {"name": "a"}],
            [{"name": "a", "type": "image"}],
        ):
            res = c.post("/api/prompts", json={"name": "X", "variables": bad})
            assert res.status_code == 400, bad
        assert c.post("/api/prompts", json={"name": " "}).status_code == 400


def test_prompt_names_are_unique_as_in_blender(tmp_path):
    # Three New Prompts once failed: the third was given the second's name-based id.
    with client(tmp_path) as c:
        made = [make_prompt(c, name="New Prompt") for _ in range(3)]
        assert len({m["key"] for m in made}) == 3
        assert [m["name"] for m in made] == ["New Prompt", "New Prompt.001", "New Prompt.002"]
        # Renaming to a taken name takes the next free number; its own name isn't taken.
        res = c.patch(f"/api/prompts/{made[2]['key']}", json={"name": "New Prompt.001"})
        assert res.json()["name"] == "New Prompt.002"
        res = c.patch(f"/api/prompts/{made[0]['key']}", json={"name": "Greeting"})
        assert res.json()["name"] == "Greeting"
        res = c.patch(f"/api/prompts/{made[1]['key']}", json={"name": "Greeting"})
        assert res.json()["name"] == "Greeting.001"


def test_a_prompt_is_found_by_the_id_in_its_front_matter(tmp_path):
    folder = tmp_path / "prompts"
    store = prompts.PromptStore(folder)
    made = store.create("abc123", {"name": "Greet"}, "Hi {who}")
    # Renamed by hand: the id goes with the file.
    made.path.rename(folder / "greeting.md")
    found = store.get("prompt:abc123")
    assert found is not None and found.path.name == "greeting.md"
    assert [p.id for p in store.list()] == ["abc123"]
    store.update("abc123", {"description": "Says hi"})
    assert "description: Says hi" in (folder / "greeting.md").read_text()
    # A file written by hand without one is known by its name, and gets one when saved.
    (folder / "hand.md").write_text("Hello {name}")
    assert store.get("hand") is not None
    store.update("hand", {"name": "Hand"})
    assert (folder / "hand.md").read_text().startswith("---\nid: hand\nname: Hand\n")


def test_a_prompt_exports_as_its_file_and_imports_under_its_id(tmp_path):
    with client(tmp_path) as c:
        made = make_prompt(c)
        res = c.post(f"/api/prompts/{made['key']}/export", json={"path": "out/Summarize.md"})
        assert res.status_code == 200, res.text
        written = Path(res.json()["path"])
        assert written.name == "Summarize.md"
        assert written.read_text() == Path(made["path"]).read_text()

        # Here as it is: nothing to ask. Changed here, it's another version: importing asks, and
        # Keep Both gives the copy a new id in its file.
        same = c.post("/api/import", json={"allow_untrusted": True, "path": str(written)}).json()
        assert same["conflicts"] == [] and len(same["unchanged"]) == 1
        res = c.patch(f"/api/prompts/{made['key']}", json={"description": "Changed"})
        assert res.status_code == 200, res.text
        asked = c.post("/api/import", json={"allow_untrusted": True, "path": str(written)}).json()
        assert asked["conflicts"] == [
            {"kind": "prompt", "id": made["key"].removeprefix("prompt:"), "name": "Summarize"}
        ]
        both = c.post(
            "/api/import",
            json={"allow_untrusted": True, "path": str(written), "conflict": "keep_both"},
        ).json()
        copy = both["imported"]["prompts"][0]
        assert copy["name"] == "Summarize.001" and copy["id"] != made["key"]
        got = c.get(f"/api/prompts/{copy['id']}").json()
        assert Path(got["path"]).read_text().startswith(f"---\nid: {copy['id']}\n")

        # Replacing it keeps its name: it frees the one it replaces.
        done = c.post(
            "/api/import",
            json={"allow_untrusted": True, "path": str(written), "conflict": "replace"},
        ).json()
        assert done["imported"]["prompts"][0]["name"] == "Summarize"

        # Somewhere new, it keeps its id, so workflows that link it find it.
        c.delete(f"/api/prompts/{made['key']}")
        c.delete(f"/api/prompts/{copy['id']}")
        done = c.post("/api/import", json={"allow_untrusted": True, "path": str(written)}).json()
        assert done["imported"]["prompts"] == [
            {"id": made["key"].removeprefix("prompt:"), "name": "Summarize"}
        ]


def test_a_dropped_markdown_file_is_a_prompt(tmp_path):
    with client(tmp_path) as c:
        text = "Hello {name}"
        info = c.post("/api/import/inspect", json={"text": text, "name": "Hello.md"}).json()
        assert [(i["kind"], i["name"]) for i in info["items"]] == [("prompt", "Hello")]
        done = c.post(
            "/api/import", json={"allow_untrusted": True, "text": text, "name": "Hello.md"}
        ).json()
        pid = done["imported"]["prompts"][0]["id"]
        # Another prompt with a name that's here gets ".001".
        other = c.post(
            "/api/import", json={"allow_untrusted": True, "text": "Bye {name}", "name": "Hello.md"}
        ).json()
        assert other["imported"]["prompts"][0]["name"] == "Hello.001"
        # The same file again is the same prompt (its id comes from its content), here already.
        again = c.post(
            "/api/import", json={"allow_untrusted": True, "text": text, "name": "Hello.md"}
        ).json()
        assert again["unchanged"][0]["id"] == pid and not again["imported"]


def test_export_prompt_node(tmp_path):
    with client(tmp_path) as c:
        key = make_prompt(c)["key"]
        made = doc(
            "exporter",
            {
                "root": grp(
                    [
                        node(
                            "x",
                            "prompts.export",
                            values={"prompt": key, "path": "exports/Summarize.md"},
                        ),
                        OUT,
                    ],
                    [link("x", "path", "out", "r")],
                    outputs=[sock("r", "string", "R")],
                )
            },
        )
        done = run(c, made)
        assert done["status"] == "succeeded", done
        assert Path(done["outputs"]["r"]).read_text().startswith("---\nid: ")


# Templates Format String and prompts may hold, the awkward ones too.
TEMPLATES = [
    "",
    "plain",
    "Hello {name}!",
    "{a}{b}{a}",
    "{a.b} {c[0]} {d[x:y]} {e[{f}]} {g.h.i} {j[0][1]}",
    "{a!r} {b!r:>5} {c:.2f} {d:} {e:b:c}",
    "{a:{w}} {b:{w}.{p}f} {c:{x:{y}}}",
    "{{a}} {{{b}}}",
    "{",
    "}",
    "{}",
    "{0}",
    'Answer as JSON: {"answer": {text}}',
    "{name",
    "{a!}",
    "{a!rr}",
    "{a{b}c}",
    "{ a }",
    "{a b}",
    "x}y",
    "{a}}",
    "{{a}",
    "{a[}",
    "{a.}",
    "{_x1} {X}",
    "{1a}",
    "{é}",
    "{a[0].b!s:{c}}",
    "{a:{}}",
    "{a:{0}}",
    "{a!r!s}",
    "{weekday}, {name} on {date}",
]


def test_the_editor_reads_placeholders_as_the_engine_does():
    """Format String's sockets follow its text in the editor, by `format_string.ts`, which must
    read a template as `prompts.placeholders` does (docs/graph/nodes/item-lists.md)."""
    node_js = shutil.which("node")
    if node_js is None:
        pytest.skip("Node.js isn't installed")
    module = Path(__file__).parents[2] / "src" / "lib" / "utils" / "format_string.ts"
    script = (
        "import { readFileSync } from 'node:fs';"
        f"import {{ placeholders }} from {json.dumps(module.as_uri())};"
        "const templates = JSON.parse(readFileSync(0, 'utf8'));"
        "console.log(JSON.stringify(templates.map(placeholders)));"
    )
    done = subprocess.run(
        [node_js, "--input-type=module", "-e", script],
        input=json.dumps(TEMPLATES),
        capture_output=True,
        text=True,
        check=True,
    )
    editor = json.loads(done.stdout)

    def engine(template: str) -> list[str] | None:
        try:
            return prompts.placeholders(template)
        except ValueError:
            return None

    assert dict(zip(TEMPLATES, editor, strict=True)) == {t: engine(t) for t in TEMPLATES}
    assert engine("{a:{w}} {b}") == ["a", "w", "b"]
