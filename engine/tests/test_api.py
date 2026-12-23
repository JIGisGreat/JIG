from fastapi.testclient import TestClient
from test_activity import _client, _run, _wf

from jig.app import create_app
from jig.paths import Paths


def test_health_and_nodes(tmp_path):
    client = TestClient(create_app(static_dir=tmp_path, paths=Paths.under(tmp_path)))
    assert client.get("/api/health").json()["ok"] is True
    body = client.get("/api/nodes").json()
    assert {"types", "conversions", "nodes"} <= body.keys()
    assert ["int", "float"] in body["conversions"]


def test_a_save_at_the_served_version_is_not_migrated_again(tmp_path):
    """The editor saves in the format /api/nodes names, so what it sends isn't run through
    migrations again: a Load File left at its empty default stays empty
    (docs/graph/model.md#versions-and-migration)."""
    client = _client(tmp_path)
    doc = _wf()
    doc["version"] = client.get("/api/nodes").json()["workflow_version"]
    doc["groups"]["root"]["nodes"].append({"id": "load", "type": "file.load", "position": [0, 0]})
    assert client.put(f"/api/workflows/{doc['id']}", json=doc).json()["ok"]
    saved = client.get(f"/api/workflows/{doc['id']}").json()
    load = next(n for n in saved["groups"]["root"]["nodes"] if n["id"] == "load")
    assert "file" not in load.get("values", {})


def test_descriptions_say_where_the_files_folder_is(tmp_path):
    """`{files}` in a description is the files folder with its path, which differs between
    installs, in what a model is given (docs/graph/nodes/input-widgets.md#paths). The editor is sent
    it as `{files}` with the path beside it, to fill in once it's translated
    (docs/architecture/i18n/README.md)."""
    client = TestClient(create_app(static_dir=tmp_path, paths=Paths.under(tmp_path)))
    body = client.get("/api/nodes").json()
    assert body["files"] == str(tmp_path / "files")
    nodes = {n["id"]: n for n in body["nodes"]}
    copy = {i["id"]: i for i in nodes["file.copy"]["inputs"]}
    assert copy["path"]["description"].endswith("Relative paths start in {files}")
    folder = f"the files folder ({tmp_path / 'files'})"
    tools = client.post("/api/tools", json={"tools": [{"kind": "node", "ref": "file.copy"}]})
    params = tools.json()["tools"][0]["parameters"]["properties"]
    assert folder in params["path"]["description"]


def test_serves_editor_with_spa_fallback(tmp_path):
    (tmp_path / "index.html").write_text("<p>editor</p>")
    (tmp_path / "app.js").write_text("console.log(1)")
    client = TestClient(create_app(static_dir=tmp_path, paths=Paths.under(tmp_path)))
    assert client.get("/app.js").text == "console.log(1)"
    assert client.get("/some/client/route").text == "<p>editor</p>"
    assert client.get("/api/nodes").status_code == 200


def test_a_missing_file_is_a_404_not_the_editors_page(tmp_path):
    """A left-out pdf.js font or any file with an extension isn't answered with index.html."""
    (tmp_path / "index.html").write_text("<p>editor</p>")
    client = TestClient(create_app(static_dir=tmp_path, paths=Paths.under(tmp_path)))
    assert client.get("/pdfjs/standard_fonts/LiberationSans-Regular.ttf").status_code == 404
    assert client.get("/pdfjs/anything").status_code == 404
    assert client.get("/missing/file.woff2").status_code == 404
    assert client.get("/full/dash").text == "<p>editor</p>"


def test_no_static_dir_means_api_only(tmp_path):
    client = TestClient(create_app(static_dir=tmp_path, paths=Paths.under(tmp_path)))
    assert client.get("/").status_code == 404


def test_while_developing_pages_go_to_the_dev_server(tmp_path, monkeypatch):
    """`jig --reload` never serves a stale build: pages go to the Vite dev server."""
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "index.html").write_text("old editor")
    monkeypatch.setenv("JIG_DEV_EDITOR", "http://localhost:5173/")
    app = create_app(
        static_dir=tmp_path / "build", paths=Paths.under(tmp_path), environ={}, log_stderr=False
    )
    c = TestClient(app, follow_redirects=False)
    page = c.get("/some/page?x=1")
    assert page.status_code == 307
    assert page.headers["location"] == "http://localhost:5173/some/page?x=1"
    assert c.get("/").headers["location"] == "http://localhost:5173/"
    assert c.get("/api/health").json()["ok"] is True
    assert c.get("/api/nothing-here").status_code == 404


def test_cache_info_and_system(tmp_path):
    client = _client(tmp_path)
    _run(client, {"workflow": _wf(), "cache": "reuse"})
    info = client.get("/api/cache").json()
    assert info["entries"] == 1 and info["bytes"] > 0
    system = client.get("/api/system").json()
    assert system["version"] and system["python"] and "config" in system["paths"]


def test_layout_round_trips(tmp_path):
    client = _client(tmp_path)
    assert client.get("/api/layout").json() == {}
    layout = {"workspaces": [{"id": "w", "name": "Layout"}], "active": "w"}
    assert client.put("/api/layout", json=layout).json()["ok"] is True
    assert client.get("/api/layout").json() == layout
    assert (tmp_path / "config" / "layout.json").is_file()


def test_background_pictures_are_kept_while_the_layout_or_a_dashboard_names_them(tmp_path):
    from test_agents import client

    files = tmp_path / "files"
    files.mkdir()
    for name in ("sky", "sea", "sun"):
        (files / f"{name}.png").write_bytes(b"\x89PNG " + name.encode())
    with client(tmp_path) as c:
        sky, sea, sun = (
            c.post("/api/backgrounds", json={"path": f"{n}.png"}).json()["picture"]
            for n in ("sky", "sea", "sun")
        )
        assert sky.startswith("background-") and sky.endswith(".png")
        assert c.get(f"/api/backgrounds/{sky}").content == b"\x89PNG sky"
        assert c.get("/api/backgrounds/..%2Flayout.json").status_code == 404
        (files / "notes.txt").write_text("hi")
        assert c.post("/api/backgrounds", json={"path": "notes.txt"}).status_code == 400
        # Preferences in the layout show one; an area widget's Editor Settings another.
        layout = {"appearance": {"background": {"picture": sky}}}
        c.put("/api/layout", json=layout)
        area = {"type": "tasks", "settings": {"tasks": {"background": {"picture": sea}}}}
        board = c.post(
            "/api/dashboards",
            json={"name": "B", "placements": [{"id": "p", "source": "area", "area": area}]},
        ).json()
        assert board["placements"][0]["area"]["settings"]["tasks"]["background"]["picture"] == sea

    # The next start clears the one nothing names.
    with client(tmp_path) as c:
        assert c.get(f"/api/backgrounds/{sky}").status_code == 200
        assert c.get(f"/api/backgrounds/{sea}").status_code == 200
        assert c.get(f"/api/backgrounds/{sun}").status_code == 404


def test_a_saved_workspaces_area_background_is_kept(tmp_path):
    from test_agents import client

    files = tmp_path / "files"
    files.mkdir()
    (files / "sky.png").write_bytes(b"\x89PNG sky")
    with client(tmp_path) as c:
        sky = c.post("/api/backgrounds", json={"path": "sky.png"}).json()["picture"]
        area = {
            "kind": "area",
            "id": "a1",
            "type": "tasks",
            "settings": {"tasks": {"background": {"picture": sky}}},
        }
        ws = {"id": "w", "name": "Sky", "icon": "lucide:sun", "root": area}
        assert c.post("/api/workspaces", json={"workspace": ws}).status_code == 200

    # Nothing else names it, but the saved workspace does, so the next start keeps it.
    with client(tmp_path) as c:
        assert c.get(f"/api/backgrounds/{sky}").status_code == 200


def test_each_option_says_which_connections_send_it(tmp_path):
    """docs/graph/nodes/menus-and-panels.md#inputs-a-connection-uses: the editor dims one the
    model's doesn't."""
    client = TestClient(create_app(static_dir=tmp_path, paths=Paths.under(tmp_path)))
    nodes = {n["id"]: n for n in client.get("/api/nodes").json()["nodes"]}
    chat = nodes["ai.chat"]
    seed = next(i for i in chat["inputs"] if i["id"] == "seed")
    assert seed["connections"] == ["jig", "ollama", "openai", "google"]
    fields = {f["id"]: f for f in chat["items"][0]["fields"]}
    assert fields["context_length"]["connections"] == ["jig", "ollama"]
    assert fields["max_tokens"]["connections"] == ["jig", "ollama", "openai", "anthropic", "google"]
    assert fields["effort"]["connections"] == ["jig", "ollama", "openai", "anthropic"]
    assert fields["repeat_last_n"]["connections"] == ["jig", "ollama"]
    # Ollama deprecates typical_p, warning when it's sent.
    assert fields["typical_p"]["connections"] == ["jig"]
    # llama.cpp's own samplers, grammar and biases only JIG's sends.
    for id in ("mirostat", "dry_multiplier", "xtc_probability", "grammar", "logit_bias"):
        assert fields[id]["connections"] == ["jig"]
    assert "connections" not in next(i for i in chat["inputs"] if i["id"] == "thinking")
