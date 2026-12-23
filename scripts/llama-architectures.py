"""List the model architectures llama.cpp's pinned build loads and converts, and its quantizations
(docs/ai/models/runtime.md#installed-from-preferences), from the release's source archive, read and never
run:

- each name in its `src/llama-arch.cpp` (`LLM_ARCH_NAMES`), the `general.architecture` a GGUF
  file gives, written to engine/jig/runtimes/architectures.json;
- each name its converter finds a class for, the `architectures` a model's `config.json` gives:
  a name in `conversion/__init__.py`'s map of language models (`TEXT_MODEL_MAP`) or projectors
  (`MMPROJ_MODEL_MAP`, a vision model's) that a class of that kind registers
  (`@ModelBase.register`; a projector's `model_arch` is `MMPROJ`), written to
  engine/jig/runtimes/converter-architectures.json, a language model's with the architecture its
  GGUF file will say, and the vision models converted as their own name says, not their text
  config's (`get_model_architecture` in `conversion/base.py`);
- each type `llama-quantize` makes (`QUANT_OPTIONS` in `tools/quantize/quantize.cpp`), with
  whether it needs an importance matrix (`src/llama-quant.cpp`), written to
  engine/jig/runtimes/quantizations.json.

Each with the build it's from. JIG says a model it can't load or convert can't be used before
it's downloaded. It checks the archive is the size and SHA-256 `SOURCE` in builds.py pins, and
says what they are when it isn't.

Run from the repository root when JIG pins a newer build (`BUILD` in
engine/jig/runtimes/builds.py): python3 -I scripts/llama-architectures.py, or with the path of
the archive already downloaded. A test checks the files are the pinned build's."""

import ast
import hashlib
import json
import re
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

BUILDS = Path("engine/jig/runtimes/builds.py")
OUT = Path("engine/jig/runtimes/architectures.json")
CONVERTER_OUT = Path("engine/jig/runtimes/converter-architectures.json")
QUANT_OUT = Path("engine/jig/runtimes/quantizations.json")
SOURCE = "https://codeload.github.com/ggml-org/llama.cpp/tar.gz/refs/tags/{build}"


def loaded(source: str) -> list[str]:
    """The architectures in llama-arch.cpp's `LLM_ARCH_NAMES`."""
    table = source[source.index("LLM_ARCH_NAMES") :]
    table = table[: table.index("};")]
    names = sorted(set(re.findall(r'\{\s*LLM_ARCH_\w+\s*,\s*"([^"]+)"\s*\}', table)))
    return [n for n in names if not n.startswith("(")]  # (unknown)


def mapped(init: str) -> tuple[set[str], set[str]]:
    """The names in the converter's maps of language models and projectors."""
    maps: dict[str, set[str]] = {}
    for node in ast.parse(init).body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id in ("TEXT_MODEL_MAP", "MMPROJ_MODEL_MAP") and node.value:
                maps[node.target.id] = set(ast.literal_eval(node.value))
    return maps["TEXT_MODEL_MAP"], maps["MMPROJ_MODEL_MAP"]


def registered(modules: list[str]) -> tuple[dict[str, str], set[str]]:
    """The names the converter's classes register, language models' and projectors', each class's
    `model_arch` found through its bases, by name, without running anything: a language model's
    with its `MODEL_ARCH` member (`QWEN3`)."""
    names: dict[str, list[str]] = {}
    bases: dict[str, list[str]] = {}
    arch: dict[str, str] = {}
    for text in modules:
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, ast.ClassDef):
                continue
            bases[node.name] = [b.id for b in node.bases if isinstance(b, ast.Name)]
            for d in node.decorator_list:
                f = d.func if isinstance(d, ast.Call) else None
                if isinstance(f, ast.Attribute) and f.attr == "register":
                    assert isinstance(d, ast.Call)
                    found = [a.value for a in d.args if isinstance(a, ast.Constant)]
                    names.setdefault(node.name, []).extend(str(n) for n in found)
            for s in node.body:
                if (
                    isinstance(s, (ast.Assign, ast.AnnAssign))
                    and "model_arch" in ast.unparse(s).split("=")[0]
                    and s.value is not None
                ):
                    arch[node.name] = ast.unparse(s.value).rsplit(".", 1)[-1]
    text: dict[str, str] = {}
    projectors: set[str] = set()
    for cls, registered_names in names.items():
        # The nearest class up its bases that sets `model_arch`, walked with a stack.
        found, stack, seen = "", [cls], set()
        while stack and not found:
            c = stack.pop(0)
            if c in seen:
                continue
            seen.add(c)
            found = arch.get(c, "")
            stack.extend(bases.get(c, []))
        if found == "MMPROJ":
            projectors.update(registered_names)
        else:
            text.update(dict.fromkeys(registered_names, found))
    return text, projectors


def own_named(base: str) -> list[str]:
    """The names `get_model_architecture` keeps for a language model though its text config names
    another (`if model_type == ModelType.TEXT and arch in (...)`)."""
    for node in ast.walk(ast.parse(base)):
        if isinstance(node, ast.FunctionDef) and node.name == "get_model_architecture":
            for c in ast.walk(node):
                if (
                    isinstance(c, ast.Compare)
                    and isinstance(c.left, ast.Name)
                    and c.left.id == "arch"
                    and isinstance(c.ops[0], ast.In)
                    and isinstance(c.comparators[0], ast.Tuple)
                ):
                    return sorted(ast.literal_eval(c.comparators[0]))
    raise SystemExit("No names kept in get_model_architecture")


def arch_names(constants: str) -> dict[str, str]:
    """gguf-py's `MODEL_ARCH_NAMES`: each `MODEL_ARCH` member's name in a GGUF file (`QWEN3`,
    `qwen3`)."""
    for node in ast.parse(constants).body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id == "MODEL_ARCH_NAMES" and isinstance(node.value, ast.Dict):
                return {
                    ast.unparse(k).rsplit(".", 1)[-1]: ast.literal_eval(v)
                    for k, v in zip(node.value.keys, node.value.values, strict=True)
                    if k is not None
                }
    raise SystemExit("No MODEL_ARCH_NAMES in gguf-py's constants")


def quantizations(options: str, quant: str) -> list[dict]:
    """The types `llama-quantize` makes, in its `QUANT_OPTIONS` order, each with what it says of
    it, and whether it needs an importance matrix: one whose tensors' type is one
    `tensor_requires_imatrix` names, or that names the type itself (Q2_K_S). Its aliases (Q3_K)
    and COPY, which quantizes nothing, are left out."""
    table = options[options.index("QUANT_OPTIONS") :]
    table = table[: table.index("};")]
    found = re.findall(r'\{\s*"(\w+)",\s*LLAMA_FTYPE_(\w+),\s*"([^"]*)"', table)
    check = quant[quant.index("tensor_requires_imatrix(") :]
    check = check[: check.index("\n}\n")]
    needing = set(re.findall(r"case GGML_TYPE_(\w+):\s*(?=case|return true)", check))
    named = set(re.findall(r"ftype == LLAMA_FTYPE_(\w+)", check))
    defaults = quant[quant.index("llama_ftype_get_default_type(") :]
    defaults = defaults[: defaults.index("\n}\n")]
    default_type: dict[str, str] = {}
    waiting: list[str] = []
    for case, returned in re.findall(
        r"case LLAMA_FTYPE_(\w+):\s*(?:return GGML_TYPE_(\w+);)?", defaults
    ):
        waiting.append(case)
        if returned:
            default_type |= dict.fromkeys(waiting, returned)
            waiting = []
    types = []
    for name, ftype, about in found:
        if name == "COPY" or about.startswith("alias"):
            continue
        imatrix = ftype in named or default_type.get(ftype) in needing
        types.append({"name": name, "about": about.strip(), "imatrix": imatrix})
    return types


def pinned_source() -> tuple[int, str] | None:
    found = re.search(
        r'SOURCE = Archive\(\s*[^,]+,\s*(\d+),\s*"([0-9a-f]{64})"', BUILDS.read_text()
    )
    return (int(found[1]), found[2]) if found else None


def main(args: list[str]) -> None:
    found = re.search(r'^BUILD = "([^"]+)"', BUILDS.read_text(), re.M)
    if not found:
        raise SystemExit(f"No BUILD in {BUILDS}")
    build = found[1]
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(args[0]) if args else Path(tmp) / "source.tar.gz"
        if not args:
            with urllib.request.urlopen(SOURCE.format(build=build), timeout=120) as res:
                archive.write_bytes(res.read())
        data = archive.read_bytes()
        size, sha256 = len(data), hashlib.sha256(data).hexdigest()
        if pinned_source() != (size, sha256):
            print(f"builds.py's SOURCE should be {size} bytes with SHA-256 {sha256}")
        with tarfile.open(archive) as tar:
            files = {m.name.split("/", 1)[-1]: m for m in tar.getmembers() if m.isfile()}

            def read(name: str) -> str:
                f = tar.extractfile(files[name])
                assert f is not None
                return f.read().decode()

            names = loaded(read("src/llama-arch.cpp"))
            gguf_names = arch_names(read("gguf-py/gguf/constants.py"))
            types = quantizations(read("tools/quantize/quantize.cpp"), read("src/llama-quant.cpp"))
            modules = [read(n) for n in sorted(files) if re.fullmatch(r"conversion/\w+\.py", n)]
            text_map, projector_map = mapped(read("conversion/__init__.py"))
            kept_names = own_named(read("conversion/base.py"))
    text_classes, projector_classes = registered(modules)
    # Each language model with the architecture its GGUF file says, as its class sets it ("" where
    # none does); a class may choose another as it converts, so the file's own is checked too.
    text = {n: gguf_names.get(text_classes[n], "") for n in sorted(text_map & set(text_classes))}
    projectors = sorted(projector_map & projector_classes)
    if len(names) < 50 or len(text) < 100 or len(types) < 20:
        raise SystemExit(
            f"Only {len(names)} architectures, {len(text)} converted and {len(types)} "
            "quantizations: has the source changed?"
        )
    OUT.write_text(json.dumps({"build": build, "architectures": names}, indent=1) + "\n")
    converted = {"build": build, "text": text, "projectors": projectors, "own_named": kept_names}
    CONVERTER_OUT.write_text(json.dumps(converted, indent=1) + "\n")
    QUANT_OUT.write_text(json.dumps({"build": build, "types": types}, indent=1) + "\n")
    print(f"{len(names)} architectures for {build} written to {OUT}")
    print(f"{len(text)} converted, {len(projectors)} projectors, written to {CONVERTER_OUT}")
    print(f"{len(types)} quantizations written to {QUANT_OUT}")


if __name__ == "__main__":
    main(sys.argv[1:])
