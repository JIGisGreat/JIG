"""Authors' versions and updates (docs/library/sharing/versions.md,
docs/library/sharing/versions.md#updating): a version and an id set on export and kept in the
manifest; a newer version of a package imported before replacing what that import brought, its
signer checked against the one recorded, as a changed host key is refused."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ed25519
from helpers import link, node
from test_import_export import client, doc, run

from jig import sharing
from jig.nodes.library.imports import updated as update_done
from jig.sharing.kinds import JSON_VERSION


class Key:
    """An Ed25519 key that signs packages, trusted by a client when asked."""

    def __init__(self) -> None:
        self.key = ed25519.Ed25519PrivateKey.generate()
        private = self.key.private_bytes(
            ser.Encoding.PEM, ser.PrivateFormat.OpenSSH, ser.NoEncryption()
        )
        self.signer = sharing.Signer(private.decode())

    def trust(self, c, name: str = "Ada") -> None:
        public = self.key.public_key().public_bytes(ser.Encoding.OpenSSH, ser.PublicFormat.OpenSSH)
        body = {"public_key": public.decode(), "fingerprint": self.signer.fingerprint}
        body |= {"name": name, "confirm": True}
        r = c.post("/api/ssh/signers", json=body, headers={"x-jig-client": "tab-1"})
        assert r.status_code == 200, r.text


def kit(version: str, names: dict[str, str], pid: str = "ada.kit") -> dict:
    return {
        "format": "jig.package",
        "version": JSON_VERSION,
        "kind": "",
        "name": "Kit",
        "package": {"id": pid, "version": version},
        "contents": {"workflows": {w: doc(w, n) for w, n in names.items()}},
    }


def written(target: Path, data: dict, key: Key | None) -> Path:
    sharing.write_zip(target, sharing.opened(data), key.signer.sign if key else None)
    return target


def imported(c, path: Path, **more) -> tuple[int, dict]:
    body = {"path": str(path), "conflict": "keep_both", "allow_untrusted": True, **more}
    r = c.post("/api/import", json=body)
    return r.status_code, r.json()


def inspected(c, path: Path) -> dict:
    return c.post("/api/import/inspect", json={"path": str(path)}).json()


def save(c, wid: str, name: str) -> None:
    assert c.put(f"/api/workflows/{wid}", json=doc(wid, name)).status_code == 200


def names(c) -> dict[str, str]:
    return {w["id"]: w["name"] for w in c.get("/api/workflows").json()}


# ── Versions ─────────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "older, newer",
    [
        ("1.2", "1.10"),
        ("1.0.0-beta", "1.0.0"),
        ("1.0.0-alpha", "1.0.0-alpha.1"),
        ("1.0.0-alpha.2", "1.0.0-alpha.10"),
        ("1.0.0-alpha.9", "1.0.0-alpha.beta"),
        ("1.0.0-alpha", "1.0.0-beta"),
        ("0.9.9", "1"),
    ],
)
def test_versions_compare_as_semantic_versioning_has_it(older, newer):
    assert sharing.compare_versions(older, newer) == -1
    assert sharing.compare_versions(newer, older) == 1
    assert sharing.version_compared(newer, older) == "newer"


def test_a_version_is_checked_and_an_id_made_plain():
    assert sharing.compare_versions("1.2", "1.2.0") == 0
    assert sharing.compare_versions("1.2.0+build.5", "1.2.0") == 0
    assert sharing.checked_version(" v2.0.1 ") == "2.0.1"
    for bad in ("", "one", "1..2", "1.2.3.4.5", "1.0-", "1.0 beta"):
        with pytest.raises(sharing.PackageError, match="isn't a version"):
            sharing.checked_version(bad)
    assert sharing.release("Ada's Kit", "", "1.0") == {"id": "ada-s-kit", "version": "1.0"}
    assert sharing.release("Kit", "Ada.Tools", "1.0") == {"id": "ada.tools", "version": "1.0"}
    assert sharing.release("Kit", "", "") is None
    with pytest.raises(sharing.PackageError, match="needs a version"):
        sharing.release("Kit", "ada.kit", "")


def test_the_version_goes_in_the_manifest_and_none_leaves_it_as_it_was(tmp_path):
    c = client(tmp_path)
    save(c, "wf", "Flow")
    plain = c.post("/api/export", json={"workflows": ["wf"], "path": "plain.jig"}).json()
    again = c.post("/api/export", json={"workflows": ["wf"], "path": "again.jig"}).json()
    assert plain["fingerprint"] == again["fingerprint"]
    with sharing.open_file(Path(plain["path"])) as pkg:
        assert sharing.RELEASE not in pkg.meta
    body = {"workflows": ["wf"], "path": "v.jig", "version": "1.2.0", "package_id": "Ada.Flow"}
    made = c.post("/api/export", json=body).json()
    with sharing.open_file(Path(made["path"])) as pkg:
        assert pkg.meta[sharing.RELEASE] == {"id": "ada.flow", "version": "1.2.0"}
    named = c.post("/api/export", json={"workflows": ["wf"], "path": "n.jig", "version": "2"})
    with sharing.open_file(Path(named.json()["path"])) as pkg:
        assert pkg.meta[sharing.RELEASE] == {"id": "flow", "version": "2"}
    bad = c.post("/api/export", json={"workflows": ["wf"], "path": "b.jig", "version": "soon"})
    assert bad.status_code == 400 and "isn't a version" in bad.json()["detail"]
    shown = inspected(c, Path(made["path"]))
    assert shown["package"] == {"id": "ada.flow", "version": "1.2.0"} and shown["update"] is None


# ── Updating ─────────────────────────────────────────────────────────────────


def test_a_newer_version_updates_what_the_earlier_one_brought(tmp_path):
    c, key = client(tmp_path), Key()
    key.trust(c)
    v1 = written(tmp_path / "v1.jig", kit("1.0.0", {"a": "A1", "b": "B1", "gone": "Gone"}), key)
    status, got = imported(c, v1)
    assert status == 200 and got["import"]
    first = c.get("/api/imports").json()["imports"][0]
    assert first["package"] == {"id": "ada.kit", "version": "1.0.0"}
    assert first["signer"]["fingerprint"] == key.signer.fingerprint
    save(c, "b", "Mine")  # changed since it arrived
    save(c, "own", "Yours")  # the user's, which the new version also carries

    v2 = kit("1.1.0", {"a": "A2", "b": "B2", "new": "New", "own": "Theirs"})
    v2p = written(tmp_path / "v2.jig", v2, key)
    offer = inspected(c, v2p)["update"]
    assert offer["import"] == first["id"] and offer["installed"] == "1.0.0"
    assert offer["compared"] == "newer" and offer["signer"] == "same" and offer["allowed"]
    # Inspect says what Update would meet: "a" replaced unasked, "b" the import's but changed,
    # "own" the user's own; Import, without Update, would clash with all three.
    assert [x["id"] for x in offer["replaces"]] == ["a"]
    meets = {x["id"]: (x["earlier"], x["changed"]) for x in offer["conflicts"]}
    assert meets == {"b": (True, True), "own": (False, False)}
    assert {x["id"] for x in inspected(c, v2p)["conflicts"]} == {"a", "b", "own"}

    status, asked = imported(c, v2p, conflict="ask", update=True)
    assert status == 200 and not asked["imported"]
    clashes = {x["id"]: x for x in asked["conflicts"]}
    assert set(clashes) == {"b", "own"}  # "a" is the import's, unchanged: no clash
    assert clashes["b"].get("changed") and not clashes["own"].get("changed")

    status, done = imported(c, v2p, conflict="skip", update=True)
    assert status == 200, done
    assert done["update"]["version"] == "1.1.0"
    here = names(c)
    assert here["a"] == "A2" and here["b"] == "Mine" and here["own"] == "Yours"
    assert here["new"] == "New" and here["gone"] == "Gone"

    listed = c.get("/api/imports").json()["imports"]
    assert len(listed) == 1, "the earlier import's record became the update's"
    record = listed[0]
    assert record["package"]["version"] == "1.1.0" and record["updated_from"] == "1.0.0"
    states = {t["id"]: t["state"] for t in record["things"]}
    assert states == {"a": "unchanged", "new": "unchanged", "b": "changed", "gone": "unchanged"}

    # Remove takes away everything the package brought, before the update and after.
    removed = c.delete(f"/api/imports/{record['id']}").json()
    assert {t["id"] for t in removed["removed"]} == {"a", "b", "new", "gone"}
    assert set(names(c)) == {"own"}


def test_an_update_replaces_a_changed_one_only_by_the_rule(tmp_path):
    c, key = client(tmp_path), Key()
    key.trust(c)
    imported(c, written(tmp_path / "v1.jig", kit("1", {"a": "A1"}), key))
    save(c, "a", "Mine")
    v2 = written(tmp_path / "v2.jig", kit("2", {"a": "A2"}), key)
    status, done = imported(c, v2, conflict="replace", update=True)
    assert status == 200 and names(c)["a"] == "A2"
    record = c.get("/api/imports").json()["imports"][0]
    assert [t["replaced"] for t in record["things"]] == [False]  # still the import's own
    c.delete(f"/api/imports/{record['id']}")
    assert "a" not in names(c)


def test_an_update_follows_the_ids_keep_both_gave(tmp_path):
    c, key = client(tmp_path), Key()
    key.trust(c)
    save(c, "a", "Yours")
    imported(c, written(tmp_path / "v1.jig", kit("1", {"a": "A1"}), key), conflict="keep_both")
    copy = c.get("/api/imports").json()["imports"][0]["things"][0]["id"]
    assert copy != "a" and names(c)[copy].startswith("A1")
    offer = inspected(c, tmp_path / "v1.jig")["update"]
    assert offer is not None and not offer["allowed"]
    v2 = written(tmp_path / "v2.jig", kit("2", {"a": "A2"}), key)
    offer = inspected(c, v2)["update"]
    # The user's own "a" isn't a clash on Update: the new version goes over the copy.
    assert [x["id"] for x in offer["replaces"]] == [copy] and offer["conflicts"] == []
    status, done = imported(
        c, written(tmp_path / "v2.jig", kit("2", {"a": "A2"}), key), conflict="ask", update=True
    )
    assert status == 200 and not done["conflicts"], done
    here = names(c)
    assert here["a"] == "Yours" and here[copy].startswith("A2")
    record = c.get("/api/imports").json()["imports"][0]
    assert [(t["id"], t["state"]) for t in record["things"]] == [(copy, "unchanged")]
    got = c.get(f"/api/imports/{record['id']}").json()
    assert got["things"][0]["id"] == copy


def test_an_update_keeps_the_name_keep_both_gave_the_copy(tmp_path):
    c, key = client(tmp_path), Key()
    key.trust(c)
    save(c, "a", "Greeter")
    v1 = kit("1", {})
    v1["contents"]["workflows"] = {"a": doc("a", "Greeter", [node("n", "text.string")])}
    v2_data = kit("2", {})
    v2_data["contents"]["workflows"] = {
        "a": doc("a", "Greeter", [node("n", "text.string", values={"value": "hi"})])
    }
    imported(c, written(tmp_path / "v1.jig", v1, key), conflict="keep_both")
    copy = c.get("/api/imports").json()["imports"][0]["things"][0]["id"]
    assert names(c)[copy] == "Greeter.001"
    v2 = written(tmp_path / "v2.jig", v2_data, key)
    status, done = imported(c, v2, conflict="ask", update=True)
    assert status == 200 and not done["conflicts"], done
    assert names(c)["a"] == "Greeter" and names(c)[copy] == "Greeter.001"


def test_the_same_or_an_older_version_isnt_an_update(tmp_path):
    c, key = client(tmp_path), Key()
    key.trust(c)
    imported(c, written(tmp_path / "v1.jig", kit("1.2.0", {"a": "A1"}), key))
    for version, how in (("1.2", "same"), ("1.1.9", "older")):
        path = written(tmp_path / f"{version}.jig", kit(version, {"a": "Other"}), key)
        offer = inspected(c, path)["update"]
        assert offer["compared"] == how and not offer["allowed"] and offer["why"]
        status, got = imported(c, path, update=True)
        assert status == 400 and "version" in got["detail"]
    assert names(c)["a"] == "A1"
    status, got = imported(
        c, written(tmp_path / "x.jig", kit("2", {"a": "A"}, "other"), key), update=True
    )
    assert status == 400 and "Nothing imported is an earlier version" in got["detail"]


def test_an_update_signed_by_another_key_is_refused(tmp_path):
    c, ada, eve = client(tmp_path), Key(), Key()
    ada.trust(c)
    eve.trust(c, "Eve")
    imported(c, written(tmp_path / "v1.jig", kit("1", {"a": "A1"}), ada))
    other = written(tmp_path / "eve.jig", kit("2", {"a": "Evil"}), eve)
    offer = inspected(c, other)["update"]
    assert offer["signer"] == "changed" and not offer["allowed"]
    assert eve.signer.fingerprint in offer["why"] and ada.signer.fingerprint in offer["why"]
    status, got = imported(c, other, update=True)
    assert status == 409 and got["detail"]["code"] == "signer_changed"
    unsigned = written(tmp_path / "plain.jig", kit("2", {"a": "Evil"}), None)
    status, got = imported(c, unsigned, update=True)
    assert status == 409 and "isn't signed" in got["detail"]["message"]
    assert names(c)["a"] == "A1"
    # To switch keys, the user forgets the earlier import and imports the new one.
    c.post(f"/api/imports/{c.get('/api/imports').json()['imports'][0]['id']}/forget")
    status, got = imported(c, other, conflict="replace")
    assert status == 200 and names(c)["a"] == "Evil"


def test_an_unsigned_install_takes_a_signed_update_and_says_so(tmp_path):
    c, ada = client(tmp_path), Key()
    ada.trust(c)
    imported(c, written(tmp_path / "v1.jig", kit("1", {"a": "A1"}), None))
    v2 = written(tmp_path / "v2.jig", kit("2", {"a": "A2"}), ada)
    offer = inspected(c, v2)["update"]
    assert offer["signer"] == "added" and offer["allowed"]
    status, done = imported(c, v2, update=True)
    assert status == 200 and done["update"]["signer"] == "added"
    record = c.get("/api/imports").json()["imports"][0]
    assert record["signer"]["fingerprint"] == ada.signer.fingerprint
    # From now on it's held to that key.
    v3 = written(tmp_path / "v3.jig", kit("3", {"a": "A3"}), None)
    assert imported(c, v3, update=True)[0] == 409


def lines(c) -> dict[str, dict]:
    """The Imports list's records, by the name of the first thing each brought."""
    return {r["things"][0]["name"]: r for r in c.get("/api/imports").json()["imports"]}


def test_an_update_finds_its_signers_import_not_one_imported_separately(tmp_path):
    c, ada = client(tmp_path), Key()
    ada.trust(c)
    imported(c, written(tmp_path / "v1.jig", kit("1.0", {"a": "A1"}), ada))
    first = c.get("/api/imports").json()["imports"][0]
    # An unsigned 9.0 is refused as an update; the user imports it separately, beside it.
    fake = written(tmp_path / "v9.jig", kit("9.0", {"a": "Fake"}), None)
    assert inspected(c, fake)["update"]["signer"] == "changed"
    assert imported(c, fake)[0] == 200
    beside = lines(c)["Fake"]
    assert beside["id"] != first["id"] and beside["separate"] and not first["separate"]
    # Ada's real 2.0 still updates her 1.0, and is newer than it, not older than 9.0.
    v2 = written(tmp_path / "v2.jig", kit("2.0", {"a": "A2"}), ada)
    offer = inspected(c, v2)["update"]
    assert offer["import"] == first["id"] and offer["compared"] == "newer" and offer["allowed"]
    status, done = imported(c, v2, conflict="replace", update=True)
    assert status == 200 and done["update"]["import"] == first["id"], done
    assert names(c)["a"] == "A2"
    listed = lines(c)
    assert listed["A2"]["package"]["version"] == "2.0" and not listed["A2"]["separate"]
    assert listed["Fake"]["package"]["version"] == "9.0" and listed["Fake"]["separate"]
    # Another unsigned one isn't an update of the copy imported separately: it's held to
    # Ada's line, and refused.
    v10 = written(tmp_path / "v10.jig", kit("10.0", {"a": "Fake10"}), None)
    offer = inspected(c, v10)["update"]
    assert offer["import"] == listed["A2"]["id"] and offer["signer"] == "changed"
    assert not offer["allowed"] and imported(c, v10, update=True)[0] == 409


def test_two_signed_lines_of_one_package_each_update_their_own(tmp_path):
    c, ada, eve = client(tmp_path), Key(), Key()
    ada.trust(c)
    eve.trust(c, "Eve")
    imported(c, written(tmp_path / "ada1.jig", kit("1", {"a": "Ada1"}), ada))
    imported(c, written(tmp_path / "eve1.jig", kit("1", {"a": "Eve1"}), eve))
    before = lines(c)
    assert before["Eve1"]["separate"] and not before["Ada1"]["separate"]
    for key, name, was in ((ada, "Ada2", "Ada1"), (eve, "Eve2", "Eve1")):
        path = written(tmp_path / f"{name}.jig", kit("2", {"a": name}), key)
        offer = inspected(c, path)["update"]
        assert offer["import"] == before[was]["id"] and offer["signer"] == "same", offer
        status, done = imported(c, path, conflict="replace", update=True)
        assert status == 200 and done["update"]["import"] == before[was]["id"], done
    after = lines(c)
    assert set(after) == {"Ada2", "Eve2"}, "one record for each line"
    assert not after["Ada2"]["separate"]
    assert after["Eve2"]["separate"] and after["Eve2"]["signer"]["fingerprint"] == (
        eve.signer.fingerprint
    )


def test_import_file_updates_only_what_a_trusted_signer_signed(tmp_path):
    c, ada = client(tmp_path), Key()
    ada.trust(c)
    imported(c, written(tmp_path / "files" / "v1.jig", kit("1", {"a": "A1"}), ada))
    written(tmp_path / "files" / "v2.jig", kit("2", {"a": "A2"}), ada)
    wf = doc(
        "imp",
        "Updater",
        [node("i", "workflows.import", values={"path": "v2.jig", "update": True})],
        [link("i", "count", "out", "r"), link("i", "updated", "out", "u")],
    )
    wf["groups"]["root"]["interface"]["outputs"] = [
        {"id": "r", "name": "R", "type": "int"},
        {"id": "u", "name": "U", "type": "json"},
    ]
    out = run(c, wf)
    assert out["outputs"].get("r") == 1, out
    assert names(c)["a"] == "A2"
    updated = out["outputs"]["u"]
    assert updated["updated_from"] == "1" and updated["version"] == "2" and updated["import"]
    assert update_done({"workflows": [], "imported": {}}) == {}, "nothing updated without Update"
    assert c.get("/api/imports").json()["imports"][0]["package"]["version"] == "2"


def test_an_update_at_scale(tmp_path):
    """A package that brought 400 workflows, updated: timed
    (docs/library/sharing/versions.md#updating)."""
    c, ada = client(tmp_path), Key()
    ada.trust(c)
    many = {f"w{i:03}": f"W{i}" for i in range(400)}
    imported(c, written(tmp_path / "v1.jig", kit("1", many), ada))
    for i in range(0, 400, 10):
        save(c, f"w{i:03}", "Mine")
    v2 = written(tmp_path / "v2.jig", kit("2", {k: f"{v}.2" for k, v in many.items()}), ada)
    start = time.perf_counter()
    status, done = imported(c, v2, conflict="skip", update=True)
    took = time.perf_counter() - start
    assert status == 200, done
    assert len(done["imported"]["workflows"]) == 360
    print(f"\nupdated 360 of 400 workflows in {took:.2f}s")
    v3 = written(tmp_path / "v3.jig", kit("3", {k: f"{v}.3" for k, v in many.items()}), ada)
    start = time.perf_counter()
    offer = inspected(c, v3)["update"]
    print(f"inspected an update of 400 workflows in {time.perf_counter() - start:.2f}s")
    assert len(offer["replaces"]) == 360 and len(offer["conflicts"]) == 40
    assert json.dumps(c.get("/api/imports").json()).count('"changed"') == 40
