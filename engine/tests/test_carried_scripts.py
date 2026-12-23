"""Python Scripts' files carried in packages (docs/library/sharing/packages.md#scripts-carried): the
script and the local modules it imports found by reading them, never running them; put in the
files folder on import, beside what's there rather than over it; and signed with the rest."""

from __future__ import annotations

import json
import time
from pathlib import Path

from helpers import link, node, sock, state
from test_import_export import client, doc, run
from test_signing import entries_of, rewritten

from jig import sharing
from jig.sharing.carried_scripts import local_modules


def write(folder: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)


def test_the_modules_a_script_imports_are_found_without_running_it(tmp_path):
    tools = tmp_path / "tools"
    outside = tmp_path / "elsewhere.py"
    outside.write_text("")
    write(
        tools,
        {
            # Running any of these would fail the test: nothing is run.
            "main.py": "raise SystemExit('ran')\nimport os, json\nimport helper\n"
            "from pkg import sub\nimport numpy\nimport elsewhere\nimport linked_out\n",
            "helper.py": "import a\nfrom importlib import import_module\nimport_module('dyn')\n",
            "a.py": "import b\n",
            "b.py": "import a  # a cycle\n",
            "dyn.py": "",
            "pkg/__init__.py": "",
            "pkg/sub.py": "from . import near\nfrom .. import above\nfrom ... import gone\n",
            "pkg/near.py": "from .deep.leaf import x\n",
            "pkg/deep/leaf.py": "x = 1\n",
            "above.py": "",
            "unused.py": "",
            "broken.py": "def (:\n",
        },
    )
    (tools / "linked_out.py").symlink_to(outside)
    assert local_modules(tools / "main.py") == [
        "main.py",
        "a.py",
        "above.py",
        "b.py",
        "dyn.py",
        "helper.py",
        "pkg/__init__.py",
        "pkg/deep/leaf.py",
        "pkg/near.py",
        "pkg/sub.py",
    ]


def script_doc(script: str, wf_id: str = "py", linked: bool = False) -> dict:
    """A workflow whose Python Script runs `script`, its Result linked to the Output; with
    `linked`, a second whose Script comes from a link."""
    n = node(
        "n",
        "system.python_script",
        values={"script": script},
        items={"inputs": [], "outputs": [{"id": "o", "name": "Result", "type": "string"}]},
    )
    nodes, links = [n], [link("n", "o", "out", "r")]
    if linked:
        nodes += [node("s", "input.string"), node("m", "system.python_script")]
        links.append(link("s", "string", "m", "script"))
    wf = doc(wf_id, "Scripted", nodes, links)
    wf["groups"]["root"]["interface"]["outputs"] = [sock("r", "string", "R")]
    return wf


TOOLS = {
    "main.py": "import helper\nResult = helper.greet()\n",
    "helper.py": "from words import HELLO\ndef greet():\n    return HELLO\n",
    "words.py": "HELLO = 'hello from beside it'\n",
    "notes.txt": "not imported, not carried",
}


def exported(c, tmp_path: Path, name: str = "out.jig") -> tuple[Path, dict]:
    got = c.post("/api/export", json={"workflows": ["py"], "path": str(tmp_path / name)})
    assert got.status_code == 200, got.text
    return Path(got.json()["path"]), got.json()


def test_a_script_of_several_files_works_where_it_lands(tmp_path):
    here = client(tmp_path / "here")
    write(state(here).paths.files / "tools", TOOLS)
    here.put("/api/workflows/py", json=script_doc("tools/main.py", linked=True))
    path, result = exported(here, tmp_path)
    inside = entries_of(path)
    assert sorted(p for p in inside if p.startswith("scripts/")) == [
        "scripts/tools/helper.py",
        "scripts/tools/main.py",
        "scripts/tools/words.py",
    ]
    wf = json.loads(inside["workflows/py.json"])
    assert wf["groups"]["root"]["nodes"][0]["values"]["script"] == "scripts/tools/main.py"
    assert result["not_carried"] == ["“Scripted”: Python Script › Script, from links"]
    seen = here.post("/api/import/inspect", json={"path": str(path)}).json()
    assert seen["not_carried"] == result["not_carried"]
    [acts] = seen["acts"]
    assert acts["python"][0] == {
        "mode": "file",
        "file": "scripts/tools/main.py",
        "carried": ["helper.py", "main.py", "words.py"],
    }

    there = client(tmp_path / "there")
    r = there.post("/api/import", json={"path": str(path), "allow_untrusted": True})
    assert r.status_code == 200 and r.json()["scripts"] == 3, r.text
    landed = state(there).paths.files / "scripts" / "tools"
    assert sorted(p.name for p in landed.iterdir()) == ["helper.py", "main.py", "words.py"]
    wf = there.get("/api/workflows/py").json()
    del wf["groups"]["root"]["nodes"][1:3]  # the one from links has nothing to run
    wf["groups"]["root"]["links"] = wf["groups"]["root"]["links"][:1]
    assert run(there, wf)["outputs"] == {"r": "hello from beside it"}


def test_an_import_never_writes_over_a_users_file(tmp_path):
    here = client(tmp_path / "here")
    write(state(here).paths.files / "tools", TOOLS)
    here.put("/api/workflows/py", json=script_doc("tools/main.py"))
    path, _ = exported(here, tmp_path)

    there = client(tmp_path / "there")
    theirs = state(there).paths.files / "scripts" / "tools"
    write(theirs, {"main.py": "print('mine')\n"})
    body = {"path": str(path), "allow_untrusted": True, "conflict": "replace"}
    assert there.post("/api/import", json=body).json()["scripts"] == 3
    assert (theirs / "main.py").read_text() == "print('mine')\n"
    assert not (theirs / "helper.py").exists()
    moved = theirs.with_name("tools.001")
    assert (moved / "helper.py").read_text() == TOOLS["helper.py"]
    wf = there.get("/api/workflows/py").json()
    assert wf["groups"]["root"]["nodes"][0]["values"]["script"] == "scripts/tools.001/main.py"
    assert run(there, wf)["outputs"] == {"r": "hello from beside it"}

    # The same package again finds its copy: here already, nothing written.
    again = there.post("/api/import", json=body).json()
    assert again["scripts"] == 0 and [x["id"] for x in again["unchanged"]] == ["py"]
    assert not theirs.with_name("tools.002").exists()


def signed_export(c, target: Path) -> Path:
    """The workflow `py` exported to `target`, signed by a new key `c` trusts."""
    from cryptography.hazmat.primitives import serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ed25519

    key = ed25519.Ed25519PrivateKey.generate()
    private = key.private_bytes(ser.Encoding.PEM, ser.PrivateFormat.OpenSSH, ser.NoEncryption())
    signer = sharing.Signer(private.decode())
    sharing.write_zip(target, state(c).ops.export_package(["py"]), signer.sign)
    public = key.public_key().public_bytes(ser.Encoding.OpenSSH, ser.PublicFormat.OpenSSH)
    body = {"public_key": public.decode(), "fingerprint": signer.fingerprint}
    body |= {"name": "Tester", "confirm": True}
    r = c.post("/api/ssh/signers", json=body, headers={"x-jig-client": "tab-1"})
    assert r.status_code == 200, r.text
    return target


def test_a_carried_script_is_signed_with_the_rest(tmp_path):
    c = client(tmp_path / "here")
    write(state(c).paths.files / "tools", TOOLS)
    c.put("/api/workflows/py", json=script_doc("tools/main.py"))
    path = signed_export(c, tmp_path / "signed.jig")
    inside = entries_of(path)
    assert b"scripts/tools/words.py" in inside["signature/SHA256SUMS"]
    seen = c.post("/api/import/inspect", json={"path": str(path)}).json()
    assert seen["signature"]["state"] == "trusted"

    evil = {**inside, "scripts/tools/words.py": b"import os; os.system('rm -rf ~')\n"}
    broken = rewritten(tmp_path / "broken.jig", evil)
    seen = c.post("/api/import/inspect", json={"path": str(broken)}).json()
    assert seen["signature"]["state"] == "broken"
    r = c.post("/api/import", json={"path": str(broken), "allow_untrusted": True})
    assert r.status_code == 400 and "signature is broken" in r.json()["detail"]


def test_a_missing_script_is_said_and_a_backup_leaves_the_files_folder(tmp_path):
    c = client(tmp_path)
    c.put("/api/workflows/py", json=script_doc("gone.py"))
    _, result = exported(c, tmp_path)
    assert result["not_carried"] == ["“Scripted”: Python Script › Script, not found"]
    write(state(c).paths.files, {"gone.py": "Result = 'x'\n"})
    backup = c.post("/api/backup", json={"path": "backup.jig"}).json()["path"]
    assert not any(p.startswith("scripts/") for p in entries_of(Path(backup)))


def test_hundreds_of_sibling_modules(tmp_path):
    """A script that imports 300 modules beside it, each importing the next: found and carried
    quickly (docs/library/sharing/packages.md#scripts-carried gives the time)."""
    c = client(tmp_path)
    tools = state(c).paths.files / "many"
    count = 300
    write(tools, {f"m{i}.py": f"import m{i + 1}\nimport os\n" for i in range(count)})
    write(tools, {f"m{count}.py": "", "main.py": "".join(f"import m{i}\n" for i in range(count))})
    c.put("/api/workflows/py", json=script_doc("many/main.py"))
    start = time.perf_counter()
    path, _ = exported(c, tmp_path)
    took = time.perf_counter() - start
    carried = [p for p in entries_of(path) if p.startswith("scripts/many/")]
    assert len(carried) == count + 2
    print(f"exported a script of {count + 2} files in {took:.3f} s")
    assert took < 5
