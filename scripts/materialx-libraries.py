"""Copy MaterialX's own `libraries/` into the engine as data (docs/nodes/materials.md), with the
descriptions of its standard nodes and their ports from its specification, which the definitions
don't carry. JIG reads the definitions; it never runs MaterialX's code, and its shader code
(`gen*/`, `targets/`) isn't copied.

Run from the repository root when JIG moves to a newer MaterialX (`VERSION` here and in
engine/jig/materials/definitions.py): python3 -I scripts/materialx-libraries.py. It downloads
the release's source from GitHub, reads each file from the archive without unpacking it, and
replaces engine/jig/materials/libraries/ and descriptions.json. A test checks the version."""

import io
import json
import re
import shutil
import tarfile
import urllib.request
from pathlib import Path

VERSION = "1.39.5"
SOURCE = (
    "https://github.com/AcademySoftwareFoundation/MaterialX/archive/refs/tags/v{version}.tar.gz"
)
OUT = Path("engine/jig/materials")
SPECS = ("MaterialX.StandardNodes.md", "MaterialX.PBRSpec.md", "MaterialX.Specification.md")

# MaterialX's American spelling made Canadian in the descriptions JIG shows, its ports' names in
# them too (JIG names `base_color` Base Colour), and its families of types as JIG names them.
SPELLING = {
    "color": "colour",
    "colors": "colours",
    "colored": "coloured",
    "gray": "grey",
    "grayscale": "greyscale",
    "center": "centre",
    "centered": "centred",
    "behavior": "behaviour",
    "meters": "metres",
    "colorN": "colour",
    "vectorN": "vector",
    "matrixNN": "matrix",
    "fiber": "fibre",
    "cellnoise": "cell noise",
}


def canadian(text: str) -> str:
    """Words respelled, a capital kept; a type with its number (`color3`) is MaterialX's, a port
    with one (`color0`) respelled."""

    def word(m: re.Match[str]) -> str:
        w = m.group(0)
        if re.match(r"[34](?![0-9])", text[m.end() :]):
            return w
        new = SPELLING.get(w) or SPELLING.get(w.lower())
        if new is None:
            return w
        return new.capitalize() if w[0].isupper() else new

    return re.sub(r"(?<![A-Za-z])[A-Za-z]+(?![A-Za-z])", word, text)


def plain(text: str) -> str:
    """Markdown made plain text: links their words, entities their characters, no backticks."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    text = re.sub(r"__(\w+)__|_(\w+)_", lambda m: m.group(1) or m.group(2), text)
    text = text.replace("**", "")
    return " ".join(canadian(text).replace("`", "").split())


def described(spec: str, out: dict[str, dict]) -> None:
    """Each `### \\`node\\`` section's first paragraph, and its ports' descriptions from its
    tables, the first given for a port winning."""
    node = None
    para: list[str] = []
    for line in spec.splitlines():
        heading = re.match(r"^###\s+`([a-z_0-9]+)`", line)
        if heading:
            node = heading.group(1)
            para = []
            out.setdefault(node, {"doc": "", "ports": {}})
            continue
        if line.startswith("#"):
            node = None
            continue
        if node is None:
            continue
        entry = out[node]
        row = re.match(r"^\|\s*`([a-z_0-9]+)`\s*\|([^|]*)\|", line)
        if row:
            port, text = row.group(1), plain(row.group(2)).removeprefix("Output: ")
            if text and port not in entry["ports"]:
                entry["ports"][port] = text[0].upper() + text[1:]
            continue
        if not entry["doc"]:
            if line.strip() and not line.startswith(("|", "<", "```", " ")):
                para.append(line.strip())
            elif para:
                entry["doc"] = plain(" ".join(para))


def main() -> None:
    url = SOURCE.format(version=VERSION)
    with urllib.request.urlopen(url) as response:
        data = io.BytesIO(response.read())
    with tarfile.open(fileobj=data, mode="r:gz") as archive:
        read(archive)


def read(archive: tarfile.TarFile) -> None:
    root = f"MaterialX-{VERSION}/"
    libraries = OUT / "libraries"
    shutil.rmtree(libraries, ignore_errors=True)
    descriptions: dict[str, dict] = {}
    specs: dict[str, str] = {}
    for member in archive.getmembers():
        if not member.isfile() or not member.name.startswith(root):
            continue
        rel = member.name[len(root) :]
        parts = rel.split("/")
        data = archive.extractfile(member)
        if data is None:
            continue
        if rel == "LICENSE":
            libraries.mkdir(parents=True, exist_ok=True)
            (libraries / "LICENSE").write_bytes(data.read())
        elif (
            parts[0] == "libraries"
            and rel.endswith(".mtlx")
            and not any(p.startswith("gen") or p == "targets" for p in parts[1:])
            and ".." not in parts
        ):
            path = libraries.joinpath(*parts[1:])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data.read())
        elif parts[:2] == ["documents", "Specification"] and parts[-1] in SPECS:
            specs[parts[-1]] = data.read().decode()
    for name in SPECS:
        described(specs[name], descriptions)
    (libraries / "VERSION").write_text(VERSION + "\n")
    text = json.dumps({"version": VERSION, "nodes": descriptions}, indent=1, sort_keys=True)
    (OUT / "descriptions.json").write_text(text + "\n")
    print(
        f"MaterialX {VERSION}: {len(list(libraries.rglob('*.mtlx')))} files, "
        f"{len(descriptions)} nodes described"
    )


if __name__ == "__main__":
    main()
