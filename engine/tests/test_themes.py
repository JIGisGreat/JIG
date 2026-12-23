"""Themes (docs/library/themes.md): the kind, its values checked as they're set, the built-in
ones read-only, as assets and in packages."""

import json

import pytest
from helpers import OUT, link, node, sock, state, unzipped, uploaded
from test_agents import client
from test_assets import doc, grp, run

from jig.sharing.kinds import JSON_VERSION


@pytest.fixture(autouse=True)
def built_in_themes(monkeypatch):
    """The built-in themes, which `conftest.py` leaves out of every other test."""
    from jig import themes

    monkeypatch.setattr(themes.store, "BUILT_IN", themes.BUILT_IN)


def make_theme(c, **fields) -> dict:
    res = c.post("/api/themes", json={"name": "Harbour", **fields})
    assert res.status_code == 200, res.text
    return res.json()


def test_the_built_in_themes_are_listed_first_and_read_only(tmp_path):
    with client(tmp_path) as c:
        listed = c.get("/api/themes").json()["themes"]
        assert [t["id"] for t in listed][:2] == ["jig-default", "jig-classic"]
        assert {"high-contrast", "slate", "warm"} <= {t["id"] for t in listed}
        assert all(t["built_in"] and t["updated"] is None for t in listed)
        default = c.get("/api/themes/jig-default").json()
        assert (default["palettes"], default["light"], default["dark"], default["tokens"]) == (
            {},
            {},
            {},
            {},
        )
        # Nobody changes or deletes one: Duplicate makes one to change.
        assert c.patch("/api/themes/slate", json={"name": "Mine"}).status_code == 423
        assert c.delete("/api/themes/theme:slate").status_code == 423
        assert not (tmp_path / "data" / "themes").exists()
        copy = make_theme(c, **{"from": "theme:slate", "name": ""})
        assert (copy["name"], copy["built_in"]) == ("Slate.001", False)
        assert copy["palettes"] == {"primary": "sky", "accent": "rose", "neutral": "slate"}
        assert (tmp_path / "data" / "themes" / f"{copy['id']}.json").is_file()


def test_a_theme_holds_only_what_differs_from_jig_default(tmp_path):
    with client(tmp_path) as c:
        t = make_theme(c, palettes={"primary": "teal", "accent": "orange"})
        assert t["key"] == f"theme:{t['id']}" and t["palettes"] == {"primary": "teal"}
        url = f"/api/themes/{t['id']}"
        got = c.patch(
            url,
            json={
                "light": {
                    "bg-base": "slate-100",
                    "text-link": "#0b6e79",
                    "bg-overlay": "neutral-900/50",
                },
                "dark": {"bg-overlay": "neutral-1000/60"},
                "tokens": {
                    "radius-base": 0.375,
                    "space-factor": 1.25,
                    "font-family-body": "Inter, Tahoma",
                    "shadow-md": {"x": 0, "y": 3, "blur": 6},
                },
            },
        ).json()
        # Hex in capitals; JIG Default's values dropped; a shadow's zeros too.
        assert got["light"] == {"bg-base": "slate-100", "text-link": "#0B6E79"}
        assert got["dark"] == {"bg-overlay": "neutral-1000/60"}
        assert got["tokens"] == {
            "radius-base": 0.375,
            "font-family-body": ["Inter", "Tahoma"],
            "shadow-md": {"y": 3, "blur": 6},
        }
        # A key's null puts it back; the section's null, every key.
        got = c.patch(url, json={"light": {"bg-base": None}, "tokens": None}).json()
        assert (got["light"], got["tokens"]) == ({"text-link": "#0B6E79"}, {})
        saved = json.loads((tmp_path / "data" / "themes" / f"{t['id']}.json").read_text())
        assert saved["format"] == "jig.theme" and saved["version"] == 2


@pytest.mark.parametrize(
    ("changes", "says"),
    [
        ({"light": {"bg-nope": "slate-100"}}, "has no 'bg-nope'"),
        ({"light": {"bg-base": "slate-120"}}, "slate has no step 120"),
        ({"light": {"bg-base": "slate-0"}}, "slate has no step 0"),
        ({"dark": {"bg-base": "plaid-100"}}, "neither a palette nor a role"),
        ({"dark": {"bg-base": "neutral-900/150"}}, "opacity is 0 to 100"),
        ({"dark": {"bg-base": "#12345"}}, "isn't a colour"),
        ({"palettes": {"primary": "plaid"}}, "isn't one of the palettes"),
        ({"palettes": {"chart": "teal"}}, "has no 'chart'"),
        ({"tokens": {"radius-base": "big"}}, "is a number"),
        ({"tokens": {"space-factor": 3}}, "is 1 to 2"),
        ({"tokens": {"font-family-body": ["Inter;}"]}}, "isn't a font's name"),
        ({"tokens": {"shadow-md": {"z": 1}}}, "is a shadow"),
        ({"tokens": {"size-icon": 1}}, "has no 'size-icon'"),
        ({"colour": {}}, "a theme has no colour"),
        ({"light": {"bg-base": "@bg-surface"}}, "only a kind of control's colour follows"),
        ({"light": {"field-inner": "@field-outline"}}, "isn't a colour a control's can follow"),
        ({"light": {"field-inner": "@bg-nope"}}, "isn't a colour a control's can follow"),
        ({"dark": {"field-inner": "@bg-base/120"}}, "opacity is 0 to 100"),
        ({"tokens": {"button-roundness": 5}}, "is 0 to 4"),
        # The browser draws a scroll bar's shape: it has no roundness (F29e3).
        ({"tokens": {"scrollbar-roundness": 2}}, "has no 'scrollbar-roundness'"),
    ],
)
def test_what_jig_cant_read_is_refused_naming_it(tmp_path, changes, says):
    with client(tmp_path) as c:
        t = make_theme(c)
        res = c.patch(f"/api/themes/{t['id']}", json=changes)
        assert res.status_code == 400 and says in res.json()["detail"], res.text
        assert c.post("/api/themes", json={"name": "X", **changes}).status_code == 400


def test_a_kind_of_controls_colours_follow_others_and_its_roundness_is_a_token(tmp_path):
    with client(tmp_path) as c:
        t = make_theme(c)
        got = c.patch(
            f"/api/themes/{t['id']}",
            json={
                "light": {"field-inner": "@bg-base", "button-inner": "#00000000"},
                "dark": {"number-item": "@accent/60", "button-text": "slate-100"},
                "tokens": {"button-roundness": 2, "field-roundness": 1},
            },
        ).json()
        # JIG Default's dropped: a transparent button and a roundness of 1.
        assert got["light"] == {"field-inner": "@bg-base"}
        assert got["dark"] == {"number-item": "@accent/60", "button-text": "slate-100"}
        assert got["tokens"] == {"button-roundness": 2}


def test_jig_classic_is_jig_defaults_look_before_version_2(tmp_path):
    from jig import themes

    with client(tmp_path) as c:
        classic = c.get("/api/themes/jig-classic").json()
        assert classic["built_in"] and classic["name"] == "JIG Classic"
        # Exactly what JIG Default had where it differs now, the same a version 1 theme is given.
        old = themes.store._VERSION_1_DEFAULTS
        assert (classic["palettes"], classic["light"]) == (old["palettes"], old["light"])
        assert (classic["dark"], classic["tokens"]) == ({}, {})
        for section, values in old.items():
            assert all(v != themes.values.default(section, k) for k, v in values.items())


def test_a_version_1_theme_keeps_its_look(tmp_path):
    with client(tmp_path) as c:
        t = make_theme(c)
        path = tmp_path / "data" / "themes" / f"{t['id']}.json"
        data = json.loads(path.read_text())
        own = {"palettes": {"primary": "teal"}, "light": {"text-link": "#0B6E79"}}
        path.write_text(json.dumps({**data, **own, "version": 1}))
        got = c.get(f"/api/themes/{t['id']}").json()
        # What JIG Default had then, for each it didn't set; what it set, as it was.
        assert got["palettes"] == {"primary": "teal", "accent": "rose", "neutral": "neutral"}
        assert got["light"] == {
            "text-on-primary": "neutral-0",
            "text-link": "#0B6E79",
            "text-link-hover": "primary-700",
        }
        assert (got["dark"], got["tokens"]) == ({}, {})
        # Saved as this version when it's next changed.
        c.patch(f"/api/themes/{t['id']}", json={"name": "Teal"})
        saved = json.loads(path.read_text())
        assert saved["version"] == 2 and saved["palettes"]["neutral"] == "neutral"


def test_a_later_jigs_keys_are_kept_and_left_alone(tmp_path):
    with client(tmp_path) as c:
        t = make_theme(c)
        path = tmp_path / "data" / "themes" / f"{t['id']}.json"
        data = json.loads(path.read_text())
        path.write_text(json.dumps({**data, "light": {"bg-later": "slate-100"}}))
        got = c.patch(f"/api/themes/{t['id']}", json={"light": {"bg-base": "slate-100"}}).json()
        assert got["light"] == {"bg-later": "slate-100", "bg-base": "slate-100"}


def test_themes_are_always_assets(tmp_path):
    with client(tmp_path) as c:
        t = make_theme(c)
        listed = {a["key"]: a for a in c.get("/api/assets").json()["assets"]}
        assert listed[t["key"]]["type"] == "theme" and "theme:jig-default" in listed
        resources = {r["key"]: r for r in c.get("/api/resources").json()["resources"]}
        assert resources[t["key"]]["asset"] is True
        # Its metadata is set as an asset's is, and Clear Asset is refused.
        from jig.document import Asset
        from jig.operations.errors import Invalid

        ops = state(c).ops
        ops.set_asset(t["key"], Asset(description="Teal", tags=["sea"]))
        got = c.get(f"/api/themes/{t['id']}").json()
        assert (got["description"], got["tags"]) == ("Teal", ["sea"])
        assert ops.asset_meta(t["key"]).tags == ["sea"]
        with pytest.raises(Invalid):
            ops.set_asset(t["key"], None)
        cat = c.post("/api/catalogues", json={"path": "Looks"}).json()["catalogue"]["id"]
        res = c.put("/api/resources/catalogue", json={"key": t["key"], "catalogue": cat})
        assert res.status_code == 200, res.text
        assert c.get(f"/api/themes/{t['id']}").json()["catalogue"] == cat
        assert c.delete(f"/api/themes/{t['id']}").json() == {"key": t["key"]}
        assert c.get(f"/api/themes/{t['id']}").status_code == 404


def test_a_package_carries_a_theme_but_never_a_built_in_one(tmp_path):
    with client(tmp_path / "a") as c:
        t = make_theme(c, palettes={"primary": "teal"}, author="Ada", licence="MIT")
        pkg = unzipped(c.post("/api/export", json={"items": [t["key"]]}))
        assert list(pkg["contents"]["themes"]) == [t["id"]]
        seen = c.post("/api/import/inspect", json=uploaded(c, pkg["zip"])).json()["items"]
        assert [(i["name"], i["author"], i["licence"]) for i in seen] == [("Harbour", "Ada", "MIT")]
        assert c.post("/api/export", json={"items": ["theme:slate"]}).status_code == 404
    with client(tmp_path / "b") as c:
        res = c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, pkg["zip"])})
        assert res.status_code == 200, res.text
        got = c.get(f"/api/themes/{t['id']}").json()
        assert (got["name"], got["palettes"]) == ("Harbour", {"primary": "teal"})
        # One given a built-in theme's id by hand is refused before anything is written.
        made = make_theme(c, name="Other")
        mine = {"slate": {"name": "Mine"}, made["id"]: {"name": "New"}}
        bad = {"format": "jig.package", "version": JSON_VERSION, "contents": {"themes": mine}}
        res = c.post(
            "/api/import", json={"allow_untrusted": True, "data": bad, "conflict": "replace"}
        )
        assert res.status_code == 400, res.text
        assert "JIG's own theme 'slate'" in res.json()["detail"]
        assert c.get(f"/api/themes/{made['id']}").json()["name"] == "Other"
        assert c.get("/api/themes/slate").json()["name"] == "Slate"


@pytest.mark.parametrize(
    ("light", "says", "why"),
    [
        (
            {"bg-base": "slate-1234"},
            "light's bg-base: slate has no step 1234",
            "{section}'s {key}: {why}",
        ),
        ({"bg-later": "x" * 300_000}, "at most 256000 bytes", "a theme holds at most {n} bytes"),
    ],
)
def test_a_packages_theme_is_checked_as_one_made_here(tmp_path, light, says, why):
    with client(tmp_path) as c:
        made = make_theme(c, name="Other")
        given = {"name": "Junk", "light": light}
        bad = {
            "format": "jig.package",
            "version": JSON_VERSION,
            "contents": {"themes": {"x1": given}},
        }
        res = c.post("/api/import", json={"allow_untrusted": True, "data": bad})
        assert res.status_code == 400 and says in res.json()["detail"]
        # Said as a message, its reason too, so each is shown in the language picked.
        assert res.json()["message"]["values"]["why"]["id"] == why
        assert [t["name"] for t in c.get("/api/themes").json()["themes"] if not t["built_in"]] == [
            made["name"]
        ]
        # What it knows is checked and JIG Default's values dropped; a later JIG's keys are kept.
        good = {"name": "Fine", "light": {"bg-base": "slate-100", "bg-later": "slate-100"}}
        good["tokens"] = {"radius-base": 0.25, "font-family-body": "Aileron, Tahoma"}
        ok = {**bad, "contents": {"themes": {"x2": good}}}
        assert c.post("/api/import", json={"allow_untrusted": True, "data": ok}).status_code == 200
        got = c.get("/api/themes/x2").json()
        assert got["light"] == {"bg-later": "slate-100", "bg-base": "slate-100"}
        assert got["tokens"] == {"font-family-body": ["Aileron", "Tahoma"]}


def test_the_nodes_make_change_and_delete_a_theme(tmp_path):
    with client(tmp_path) as c:
        made = run(
            c,
            doc(
                "mk",
                {
                    "root": grp(
                        [
                            node("n", "themes.create", values={"source": "theme:warm"}),
                            node(
                                "u",
                                "themes.update",
                                values={
                                    "changes": {"name": "Ember", "dark": {"bg-base": "stone-950"}}
                                },
                            ),
                            node("g", "themes.get"),
                            OUT,
                        ],
                        [
                            link("n", "theme", "u", "theme"),
                            link("u", "theme", "g", "theme"),
                            link("g", "name", "out", "r"),
                        ],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert made["status"] == "succeeded", json.dumps(made)[:2000]
        assert made["outputs"]["r"] == "Ember"
        mine = [t for t in c.get("/api/themes").json()["themes"] if not t["built_in"]]
        assert [(t["name"], t["dark"]) for t in mine] == [("Ember", {"bg-base": "stone-950"})]
        refused = run(
            c,
            doc(
                "rm",
                {
                    "root": grp(
                        [node("d", "themes.delete", values={"theme": "theme:jig-default"}), OUT],
                        [link("d", "theme", "out", "r")],
                        outputs=[sock("r", "string", "R")],
                    )
                },
            ),
        )
        assert refused["status"] == "failed" and "built in" in json.dumps(refused)


def test_the_themes_skill_lends_the_theme_nodes_and_names_every_key(tmp_path, monkeypatch):
    """The shipped Themes skill (docs/ai/skills/features.md#the-themes-skill): loading it lends the
    nodes that find, make and change themes, and List Fonts; it names every key a theme sets, each
    kind of control with its parts, and its example is a theme; a theme made from a chat; and JIG's
    Assistant has it."""
    import re
    from pathlib import Path

    from test_agents import Model, call, make_agent, replied, say, send, wait_run

    from jig import sharing, themes

    defaults = Path(sharing.__file__).parents[1] / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", defaults)
    text = (defaults / "skills" / "themes" / "SKILL.md").read_text()
    keys = json.loads((Path(themes.__file__).parent / "keys.json").read_text())
    named = set(re.findall(r"`([\w-]+)", text))
    assert set(keys["palettes"]) | set(keys["shades"]) | set(keys["colours"]) <= named
    # A scale's factor is named once, beside its base.
    assert {k for k in keys["tokens"] if not k.endswith("-factor")} <= named
    rows = dict(re.findall(r"^\| (`[^|]*) \| ([a-z, -]+) \|$", text, re.M))
    parts = {k: p for kinds, p in rows.items() for k in re.findall(r"`([\w-]+)`", kinds)}
    assert {k: set(v) for k, v in keys["widgets"].items()} == {
        k: set(p.split(", ")) for k, p in parts.items()
    }
    example = json.loads(re.findall(r"```json\n(.*?)\n```", text, re.S)[0])

    model = Model(
        monkeypatch,
        call("load_skill", name="Themes"),
        call("create_theme", **{"from": "theme:slate", "name": "Forest"}),
        say("Made Forest."),
    )
    lent = ["themes.list", "themes.get", "themes.create", "themes.update", "fonts.list"]
    with client(tmp_path) as c:
        skill = c.get("/api/skills/themes").json()
        assert [t["ref"] for t in skill["tools"]] == lent
        layouts = c.get("/api/skills/layouts").json()
        assert "themes.list" in [t["ref"] for t in layouts["tools"]]
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:themes" in [s["ref"] for s in assistant["values"]["agent_skills"]]

        ops = state(c).ops
        made = ops.update_theme(make_theme(c)["key"], example)
        assert made["palettes"]["primary"] == "emerald" and made["tokens"]["button-roundness"] == 2

        agent = make_agent(c, [], agent_skills=[{"kind": "skill", "ref": "skill:themes"}])
        c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "never"})
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run_id = send(c, chat["id"], "Slate, but called Forest.")["run"]
        wait_run(c, run_id)
        assert replied(c, chat["id"], run_id)["messages_list"][-1]["content"] == "Made Forest."
        (copy,) = [t for t in c.get("/api/themes").json()["themes"] if t["name"] == "Forest"]
        assert copy["palettes"] == {"primary": "sky", "accent": "rose", "neutral": "slate"}
    names = {"list_themes", "get_theme", "create_theme", "update_theme", "list_fonts"}
    assert names <= set(model.tools(1))
