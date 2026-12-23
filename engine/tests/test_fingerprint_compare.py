"""A fingerprint compared with the one a sender gave (docs/library/sharing/signing.md#fingerprints):
taken as people paste it, answered by the engine for the Import dialog and Inspect Package."""

from __future__ import annotations

from pathlib import Path

import pytest
from helpers import link, node, sock, unzipped
from test_import_export import client, doc, run

from jig import sharing

PRINT = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"


@pytest.mark.parametrize(
    "pasted",
    [
        PRINT,
        PRINT.upper(),
        f"  {PRINT}\n",
        f"sha256:{PRINT}",
        f"SHA256: {PRINT}",
        f"SHA-256 {PRINT}",
        " ".join(PRINT[i : i + 4] for i in range(0, 64, 4)),
        f"{PRINT}  Writer.jig",
    ],
)
def test_a_fingerprint_is_taken_as_people_paste_it(pasted):
    assert sharing.compare_fingerprint(pasted, PRINT) == "match"


def test_one_that_differs_or_isnt_one_says_so():
    other = PRINT[:-1] + "9"
    assert sharing.compare_fingerprint(other, PRINT) == "different"
    for wrong in ("", "hello", PRINT[:-1], PRINT + "0", PRINT.replace("a", "g"), "md5:abc"):
        assert sharing.compare_fingerprint(wrong, PRINT) == "invalid", wrong


def exported(c, tmp_path: Path) -> tuple[str, str]:
    """A workflow exported to a file in the files folder: its path and fingerprint."""
    assert c.put("/api/workflows/main", json=doc("main", "Main")).status_code == 200
    done = c.post("/api/export", json={"workflows": ["main"], "path": "main.jig"}).json()
    return done["path"], done["fingerprint"]


def test_inspecting_compares_and_so_does_the_endpoint(tmp_path):
    c = client(tmp_path)
    path, fingerprint = exported(c, tmp_path)

    def inspected(expected: str) -> str:
        res = c.post("/api/import/inspect", json={"path": path, "expected": expected})
        assert res.status_code == 200, res.text
        return res.json()["compared"]

    assert inspected("") == ""
    assert inspected(f"sha256:{fingerprint.upper()}") == "match"
    assert inspected(PRINT) == "different"
    assert inspected("not one") == "invalid"

    # As one is pasted in the dialog, without reading the file again.
    def compared(expected: str) -> str:
        body = {"fingerprint": fingerprint, "expected": expected}
        return c.post("/api/import/compare", json=body).json()["compared"]

    assert compared(fingerprint) == "match"
    assert compared(PRINT) == "different"
    assert compared("  ") == ""

    # Contents sent as JSON have no file, so no fingerprint to compare.
    pkg = unzipped(c.post("/api/export", json={"workflows": ["main"]}))
    data = {"format": "jig.package", "version": 1, "contents": pkg["contents"]}
    res = c.post("/api/import/inspect", json={"data": data, "expected": PRINT})
    assert res.json()["compared"] == ""


def test_inspect_package_takes_an_expected_fingerprint(tmp_path):
    c = client(tmp_path)
    path, fingerprint = exported(c, tmp_path)

    def matches(expected: str) -> dict:
        d = doc(
            "w",
            "W",
            [node("n", "sharing.inspect", values={"path": path, "expected": expected})],
            [link("n", "matches", "out", "r")],
            [sock("r", "bool", "R")],
        )
        got = run(c, d)["outputs"]
        assert "error" not in got, got
        return got

    assert matches(fingerprint.upper())["r"] is True
    assert matches(PRINT)["r"] is False
    assert matches("")["r"] is False
