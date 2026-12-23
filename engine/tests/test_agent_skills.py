"""Skills listed and loaded, their files and their front matter (docs/ai/skills/README.md)."""

from __future__ import annotations

from test_agents import Model, call, client, make_agent, run_agent, say


def test_skills_are_listed_and_loaded_on_demand(tmp_path, monkeypatch):
    model = Model(monkeypatch, call("load_skill", name="Haiku"), say("Leaves fall"))
    with client(tmp_path) as c:
        made = c.post(
            "/api/skills",
            json={"name": "Haiku", "description": "Write haiku", "instructions": "Use 5-7-5."},
        ).json()
        assert made["key"].startswith("skill:")
        out, _ = run_agent(c, [], skills=[{"kind": "skill", "ref": made["key"]}])
        assert out["reply"] == "Leaves fall"
        system = model.requests[0]["messages"][0]
        assert system["role"] == "system" and "- Haiku: Write haiku" in system["content"]
        assert model.tools(0) == ["load_skill"]
        assert model.requests[1]["messages"][-1]["content"] == "Use 5-7-5."
        assert c.delete(f"/api/skills/{made['key']}").status_code == 200


def test_a_skill_s_details_change_and_its_instructions_stay(tmp_path):
    with client(tmp_path) as c:
        made = c.post(
            "/api/skills",
            json={"name": "Notes: tidy", "description": "Tidy notes", "instructions": "Step 1."},
        ).json()
        sid = made["key"].removeprefix("skill:")
        done = c.patch(
            f"/api/skills/{sid}", json={"catalogue": "abc", "tags": ["a", "b"], "description": None}
        ).json()
        assert (done["name"], done["catalogue"], done["tags"], done["description"]) == (
            "Notes: tidy",
            "abc",
            ["a", "b"],
            "",
        )
        text = (tmp_path / "data" / "skills" / sid / "SKILL.md").read_text()
        assert text.endswith("Step 1.\n") and "  - a" in text
        assert c.patch(f"/api/skills/{sid}", json={"nope": 1}).status_code == 400

        # Its licence is Agent Skills' own `license` field, spelled as they spell it.
        done = c.patch(f"/api/skills/{sid}", json={"licence": "MIT"}).json()
        assert done["licence"] == "MIT"
        text = (tmp_path / "data" / "skills" / sid / "SKILL.md").read_text()
        assert "\nlicense: MIT\n" in text and "licence" not in text


def test_skills_instructions_files_and_users(tmp_path):
    with client(tmp_path) as c:
        made = c.post(
            "/api/skills",
            json={"name": "Notes", "description": "Taking notes", "instructions": "Be brief."},
        ).json()
        sid = made["key"].removeprefix("skill:")
        res = c.patch(f"/api/skills/{sid}", json={"instructions": "Be very brief.\n\nUse lists."})
        assert res.status_code == 200, res.text
        (tmp_path / "data" / "skills" / sid / "scripts").mkdir()
        (tmp_path / "data" / "skills" / sid / "scripts" / "go.sh").write_text("echo hi")
        agent = make_agent(c, agent_skills=[{"kind": "skill", "ref": made["key"]}])
        got = c.get(f"/api/skills/{sid}").json()
        assert got["instructions"] == "Be very brief.\n\nUse lists."
        assert got["description"] == "Taking notes"
        assert got["files"] == ["scripts/go.sh"]
        assert got["used_by"] == [{"key": agent["key"], "name": "Helper"}]
        assert c.get("/api/skills/nope").status_code == 404


def test_skills_are_named_by_id_and_keep_it_in_their_front_matter(tmp_path):
    with client(tmp_path) as c:
        made = [c.post("/api/skills", json={"name": "Notes"}).json() for _ in range(3)]
        keys = [m["key"] for m in made]
        assert len(set(keys)) == 3
        # Names are unique, as Blender's.
        assert [m["name"] for m in made] == ["Notes", "Notes.001", "Notes.002"]
        res = c.patch(f"/api/skills/{keys[2]}", json={"name": "Notes"})
        assert res.json()["name"] == "Notes.002"
        sid = keys[0].removeprefix("skill:")
        folder = tmp_path / "data" / "skills"
        assert (folder / sid / "SKILL.md").read_text().startswith(f"---\nid: {sid}\nname: Notes\n")
        # Renamed by hand, the folder is still the skill: the id went with it.
        (folder / sid).rename(folder / "notes")
        got = c.get(f"/api/skills/{sid}").json()
        assert got["folder"].endswith("/notes")
        # One copied in from elsewhere, without an id, is known by its folder's name.
        (folder / "pdf-tools").mkdir()
        (folder / "pdf-tools" / "SKILL.md").write_text("---\nname: pdf-tools\n---\nUse it.")
        assert c.patch("/api/skills/pdf-tools", json={"description": "PDFs"}).status_code == 200
        text = (folder / "pdf-tools" / "SKILL.md").read_text()
        assert text.startswith("---\nid: pdf-tools\nname: pdf-tools\ndescription: PDFs\n")


def test_a_skills_front_matter_reads_back_as_it_was_written():
    """Quotes in a value survive saving: they once gained a backslash each time."""
    from jig.agents import front_matter, parse_skill

    meta = {"id": "x", "name": "X", "description": 'Use even without the word "skill": it\'s fine'}
    text = f"{front_matter(meta)}\nBody\n"
    for _ in range(3):
        got, body = parse_skill(text)
        assert got == meta
        text = f"{front_matter(got)}\n{body.lstrip()}"
    assert parse_skill("---\nname: 'It''s'\n---\n")[0] == {"name": "It's"}
