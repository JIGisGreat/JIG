"""The sign-in screen's background
(docs/architecture/sign-in/signing-in.md#what-shows-before-signing-in): served without a session,
only it, read from the layout; its picture kept at start-up."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from test_sessions import clock, engine, paths_in, set_up  # noqa: F401 (fixtures)

from jig.account import throttle

PNG = b"\x89PNG sign-in"
RAIN = {"id": "a", "effect": "rain", "amount": "dense", "colour": "#ff0000", "opacity": 40}


def test_only_the_sign_in_background_is_served_signed_out(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    paths.files.mkdir(parents=True, exist_ok=True)
    (paths.files / "sky.png").write_bytes(PNG)
    (paths.files / "sea.png").write_bytes(b"\x89PNG sea")
    with TestClient(engine()) as c:
        # Before setup too, and empty as the screen has always been.
        empty = c.get("/api/sign-in/background").json()
        assert empty == {"picture": None, "dim": 50, "blur": 0, "layers": []}
        assert c.get("/api/sign-in/background/picture").status_code == 404

        set_up(c, paths)
        sky = c.post("/api/backgrounds", json={"path": "sky.png"}).json()["picture"]
        sea = c.post("/api/backgrounds", json={"path": "sea.png"}).json()["picture"]
        odd = {**RAIN, "secret": "x", "size": "<script>", "text": "J" * 300}
        sign_in = {"picture": sky, "dim": 20, "blur": 4, "layers": [odd, {"effect": "fire"}]}
        layout = {
            "workspaces": [{"id": "w", "name": "Private"}],
            "appearance": {"background": {"picture": sea, "layers": []}, "sign_in": sign_in},
        }
        c.put("/api/layout", json=layout)
        c.post("/api/account/sign-out")

        # Signed out: the settings, only those an effect has, and the picture.
        shown = c.get("/api/sign-in/background").json()
        assert shown == {
            "picture": sky,
            "dim": 20,
            "blur": 4,
            "layers": [{**RAIN, "text": "J" * 200}],
        }
        got = c.get(f"/api/sign-in/background/picture?v={sky}")
        assert got.status_code == 200 and got.content == PNG
        assert got.headers["content-type"] == "image/png"
        # Streamed with an ETag: a browser that has it is told so, and sent nothing.
        tag = got.headers["etag"]
        again = c.get(f"/api/sign-in/background/picture?v={sky}", headers={"if-none-match": tag})
        assert again.status_code == 304 and again.content == b"" and again.headers["etag"] == tag
        other = c.get("/api/sign-in/background/picture", headers={"if-none-match": '"x"'})
        assert other.status_code == 200 and other.content == PNG
        # Nothing else: not the layout, not another picture, not by name.
        assert c.get("/api/layout").status_code == 401
        assert c.get(f"/api/backgrounds/{sea}").status_code == 401
        assert c.get(f"/api/sign-in/background/picture/{sea}").status_code == 401
        # Read-only.
        assert c.put("/api/sign-in/background", json={}).status_code == 401

    # Same as All Editors shows All Editors' instead; a restart keeps both pictures, since
    # the layout names them.
    layout["appearance"]["sign_in_same"] = True
    paths.layout.write_text(json.dumps(layout))
    with TestClient(engine()) as c:
        assert c.get("/api/sign-in/background").json()["picture"] == sea
        assert c.get("/api/sign-in/background/picture").content == b"\x89PNG sea"
        assert (paths.backgrounds / sky).is_file()

        # A picture gone is none, and nothing is served for it.
        (paths.backgrounds / sea).unlink()
        assert c.get("/api/sign-in/background").json()["picture"] is None
        assert c.get("/api/sign-in/background/picture").status_code == 404


def test_the_open_endpoints_are_held_to_a_rate_per_address(engine, tmp_path, clock):  # noqa: F811
    """Anyone who reaches JIG can ask for them, so an address asking too often is told to wait;
    a signed-in browser isn't counted."""
    with TestClient(engine()) as c:
        set_up(c, paths_in(tmp_path))
        stranger = TestClient(c.app, client=("203.0.113.7", 1))
        most, _ = throttle.OPEN_ASKS
        for _ in range(most):
            assert stranger.get("/api/health").status_code == 200
        r = stranger.get("/api/sign-in/background")
        assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
        assert TestClient(c.app, client=("203.0.113.8", 1)).get("/api/health").status_code == 200
        for _ in range(most + 1):
            assert c.get("/api/health").status_code == 200
