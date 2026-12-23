"""Exporting and importing workflows (docs/library/sharing/README.md)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from helpers import ENTERED, OUT, changed, link, node, sock, unzipped, uploaded

from jig.app import create_app
from jig.paths import Paths
from jig.sharing.kinds import JSON_VERSION


def client(tmp_path) -> TestClient:
    c = TestClient(
        create_app(static_dir=tmp_path, paths=Paths.under(tmp_path), environ={}, log_stderr=False)
    )
    # Entered, so runs share one event loop and aren't cancelled when the request that queued
    # them ends (which made these tests fail now and then).
    c.__enter__()
    ENTERED.append(c)
    return c


def doc(
    wf_id: str,
    name: str = "Doc",
    nodes: list | None = None,
    links: list | None = None,
    outputs: list | None = None,
    **extra,
) -> dict:
    group = {
        "name": name,
        "interface": {"inputs": [], "outputs": outputs or []},
        "nodes": [*(nodes or []), OUT],
        "links": links or [],
    }
    return {"id": wf_id, "name": name, "root": "root", "groups": {"root": group}, **extra}


def run(c: TestClient, d: dict) -> dict:
    body = c.post("/api/run", json={"workflow": d}).json()
    assert body["ok"], body
    out: dict = {}
    with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
        while (e := ws.receive_json())["type"] != "done":
            if e["type"] == "result":
                out = e["outputs"]
            if e["type"] == "node_error":
                out = {"error": e["message"]}
    return {**e, "outputs": out}


def linking(wf_id: str, name: str, source: str) -> dict:
    """A workflow with one instance of `source`'s root, linked."""
    key = f"lib:{source}:root"
    d = doc(wf_id, name, [node("i", "core.group", group=key)])
    d["groups"][key] = {
        "name": source,
        "interface": {"inputs": [], "outputs": []},
        "nodes": [],
        "links": [],
        "link": {"workflow": source, "group": "root"},
    }
    return d


def test_export_carries_what_a_workflow_links_and_its_catalogues(tmp_path):
    c = client(tmp_path)
    cat = c.post("/api/catalogues", json={"path": "Kit/Tools"}).json()["catalogue"]
    tool = doc("tool", "Tool")
    tool["groups"]["root"]["asset"] = {"catalogue": cat["id"]}
    c.put("/api/workflows/tool", json=tool)
    c.put("/api/workflows/main", json=linking("main", "Main", "tool"))

    pkg = unzipped(c.post("/api/export", json={"workflows": ["main"]}))
    assert pkg["format"] == "jig.package" and pkg["version"] == 3
    assert set(pkg["contents"]["workflows"]) == {"main", "tool"}
    assert [x["path"] for x in pkg["contents"]["catalogues"]] == ["Kit", "Kit/Tools"]

    # Made local: a package of one workflow that stands alone.
    local = unzipped(c.post("/api/export", json={"workflows": ["main"], "local": True}))
    assert list(local["contents"]["workflows"]) == ["main"]
    alone = local["contents"]["workflows"]["main"]
    assert not any(k.startswith("lib:") for k in alone["groups"])
    inst = next(n for n in alone["groups"]["root"]["nodes"] if n["id"] == "i")
    assert alone["groups"][inst["group"]].get("link") is None

    # A workflow with nothing to carry is a package of one too.
    c.put("/api/workflows/plain", json=doc("plain", "Plain"))
    plain = unzipped(c.post("/api/export", json={"workflows": ["plain"]}))
    assert list(plain["contents"]["workflows"]) == ["plain"]


def test_import_keeps_ids_and_asks_about_conflicts(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/tool", json=doc("tool", "Tool"))
    c.put("/api/workflows/main", json=linking("main", "Main", "tool"))
    pkg = unzipped(c.post("/api/export", json={"workflows": ["main"]}))

    other = client(tmp_path / "other")

    def imported(conflict: str = "ask") -> dict:
        source = {**uploaded(other, pkg["zip"]), "conflict": conflict}
        return other.post("/api/import", json={"allow_untrusted": True, **source}).json()

    r = imported()
    assert {w["id"] for w in r["workflows"]} == {"main", "tool"}
    assert other.post(
        "/api/run", json={"workflow": other.get("/api/workflows/main").json()}
    ).json()["ok"]

    # Again, as they are: here already, so nothing to ask and nothing written.
    r = imported()
    assert r["conflicts"] == [] and {x["id"] for x in r["unchanged"]} == {"main", "tool"}
    assert r["workflows"] == []

    # Changed here: both ids are taken by other versions, so it asks and imports nothing.
    changed(other, "main")
    changed(other, "tool")
    r = imported()
    assert {x["id"] for x in r["conflicts"]} == {"main", "tool"} and r["workflows"] == []

    # Keep both: new ids, and the copy of Main links the copy of Tool.
    r = imported("keep_both")
    ids = {w["name"]: w["id"] for w in r["workflows"]}
    assert set(ids) == {"Main.001", "Tool.001"} and not set(ids.values()) & {"main", "tool"}
    copy = other.get(f"/api/workflows/{ids['Main.001']}").json()
    assert f"lib:{ids['Tool.001']}:root" in copy["groups"]

    # Skip, and Replace (which leaves a locked workflow alone).
    r = imported("skip")
    assert r["workflows"] == [] and len(r["skipped"]) == 2
    other.post("/api/workflows/tool/lock")
    r = imported("replace")
    assert [w["id"] for w in r["workflows"]] == ["main"]
    assert r["skipped"] == [{"id": "tool", "name": "Tool", "why": "it's locked"}]

    assert (
        other.post(
            "/api/import", json={"allow_untrusted": True, "data": {"format": "nope"}}
        ).status_code
        == 400
    )


def test_export_and_import_nodes(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/tool", json=doc("tool", "Tool"))
    # Signed by a key JIG trusts: the Import File node imports nothing else.
    key = c.post("/api/ssh/keys", json={"name": "Signing", "type": "ed25519"}).json()
    trusting = {"public_key": key["public_key"], "fingerprint": key["fingerprint"]}
    trusting |= {"name": "Me", "confirm": True}
    c.post("/api/ssh/signers", json=trusting, headers={"x-jig-client": "tab-1"})
    exporter = doc(
        "exp",
        "Exporter",
        [node("e", "workflows.export", values={"workflow": "tool", "path": "out/plain.jig"})],
        [link("e", "path", "out", "r")],
        [sock("r", "string", "R")],
    )
    written = run(c, exporter)["outputs"]["r"]
    assert written.endswith("out/plain.jig")
    # The node exports unsigned; only the user signs, from the editor
    # (docs/architecture/operations/how-it-works.md#the-exceptions).
    signed = {"workflows": ["tool"], "path": "out/tool.jig", "sign_package_with": "Signing"}
    r = c.post("/api/export", json=signed, headers={"x-jig-client": "tab-1"})
    assert r.status_code == 200, r.text
    changed(c, "tool")
    importer = doc(
        "imp",
        "Importer",
        [
            node(
                "i",
                "workflows.import",
                values={"path": "out/tool.jig", "conflict": "keep_both"},
            )
        ],
        [link("i", "count", "out", "r")],
        [sock("r", "int", "R")],
    )
    assert run(c, importer)["outputs"] == {"r": 1}
    assert {w["name"] for w in c.get("/api/workflows").json()} >= {"Tool", "Tool.001"}


def package(workflows: dict, **more) -> dict:
    """A JSON package of these workflows."""
    c = {"workflows": workflows, **more}
    return {"format": "jig.package", "version": JSON_VERSION, "kind": "share", "contents": c}


def test_a_package_that_cant_be_read_is_refused_before_anything_is_written(tmp_path):
    c = client(tmp_path)
    good = {"ok": doc("ok", "Fine")}

    def refused(body: dict) -> None:
        for path in ("/api/import", "/api/import/inspect"):
            r = c.post(path, json={"data": body, "conflict": "replace", "allow_untrusted": True})
            assert r.status_code == 400, (path, r.status_code, r.text)
        assert c.get("/api/workflows").json() == []

    bad_workflow = {**doc("bad", "Bad"), "groups": "nope"}
    refused(package({**good, "bad": bad_workflow}))
    refused(package({**good, "bad": {**doc("bad", "Bad"), "groups": {"root": "x"}}}))
    refused(package(good, catalogues=[{"id": "c1", "path": "  /// "}]))
    refused(package(good, catalogues=[{"id": "c1", "path": None}]))
    refused(package(good, catalogues=[{"id": "x" * 5000, "path": "A"}]))
    refused(package(good, catalogues=[{"id": 7, "path": "A"}]))
    refused(package(good, catalogues=[{"id": "c1", "path": ["a"]}]))
    # A file whose name has a control character or is too long, and a catalogue beside a
    # workflow that can't be read: nothing is left.
    for name in ("x\u0000y.png", "n" * 300 + ".png"):
        refused({**package(good), "files": {f"agents/a1/{name}": "AAAA"}})
    refused(
        package(
            {"bad": {**doc("bad", "Bad"), "nodes": 1, "groups": {"root": {"nodes": 3}}}},
            catalogues=[{"id": "c1", "path": "Evil/Planted"}],
        )
    )
    assert c.get("/api/assets").json()["catalogues"] == []


def test_catalogues_arrive_only_once_the_documents_are_read(tmp_path):
    c = client(tmp_path)
    cats = [{"id": "c1", "path": "Evil/Planted"}]
    # Passes the shape checks, fails reading its model.
    broken = doc("bad", "Bad", [node("n", "text.string", position="x")])
    r = c.post(
        "/api/import",
        json={"data": package({"bad": broken}, catalogues=cats), "allow_untrusted": True},
    )
    assert r.status_code == 400
    assert c.get("/api/assets").json()["catalogues"] == []
    r = c.post(
        "/api/import",
        json={"data": package({"ok": doc("ok", "Fine")}, catalogues=cats), "allow_untrusted": True},
    )
    assert r.status_code == 200
    paths = [x["path"] for x in c.get("/api/assets").json()["catalogues"]]
    assert "Evil/Planted" in paths
