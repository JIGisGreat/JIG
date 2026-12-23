"""Converting a language model from safetensors (docs/ai/models/converting.md): a
model's folder made a GGUF file by llama.cpp's converter (`converter.py`), run in the image
runtime's Python through `convert_main.py`, then quantized by the build's `llama-quantize`, and a
vision model's projector (docs/ai/models/converting.md#projectors). A LoRA adapter is
`converting_lora.py`'s.

The quantizations are `quantizations.json`, written from the build's source by
scripts/llama-architectures.py. The store's operation (`operations/converting.py`) names the
model, checks what's installed and puts the file in place."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import tempfile
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..messages import Said
from ..process import helpers
from . import architectures, converter, gguf
from .convert_main import OWN_CODE, REFUSED
from .workers import environment

_TABLE = json.loads((Path(__file__).parent / "quantizations.json").read_text())
# The build they're from, which a test checks is `builds.BUILD`.
QUANTIZATIONS_BUILD: str = _TABLE["build"]
MAIN = Path(__file__).parent / "convert_main.py"
# What the converter makes itself, without quantizing; else it makes BF16, which is quantized.
CONVERTER_TYPES = {"BF16": "bf16", "F16": "f16", "F32": "f32"}
DEFAULT = "Q4_K_M"
# How many of a program's last lines are kept to say why it failed.
KEPT = 40


@dataclass(frozen=True)
class Quantization:
    name: str
    # What llama-quantize says of it: its size and loss on a model it was tried on, or its bits.
    about: str
    # Whether it needs an importance matrix, which JIG doesn't make yet.
    imatrix: bool
    # The models it's meant for, when it's only for some (`MEANT`), else "".
    meant: str = ""


# Those meant for models made for them: "low-bit" for models trained ternary or binary (BitNet's,
# Bonsai's), which make others unusable; "mxfp4" for a mixture of experts trained in MXFP4
# (gpt-oss), its experts alone made MXFP4 and the rest Q8_0.
MEANT = dict.fromkeys(("Q1_0", "Q2_0", "TQ1_0", "TQ2_0"), "low-bit") | {"MXFP4_MOE": "mxfp4"}
QUANTIZATIONS: dict[str, Quantization] = {
    t["name"]: Quantization(**t, meant=MEANT.get(t["name"], "")) for t in _TABLE["types"]
}


class ConvertError(Said, Exception):
    pass


# A step's progress: "convert" or "quantize", and how far it's got (None before it can say).
Progress = Callable[[str, float | None], None]


def quantization(name: str) -> Quantization:
    """The quantization `name` names, in any case; a ConvertError listing them when none does,
    or when it needs an importance matrix."""
    found = QUANTIZATIONS.get(name.strip().upper() or DEFAULT)
    if found is None:
        raise ConvertError(
            "There's no quantization {name}: there's {names}",
            name=repr(name),
            names=", ".join(QUANTIZATIONS),
        )
    if found.imatrix:
        raise ConvertError(
            "{name} needs an importance matrix, which JIG doesn't make yet: choose another, such "
            "as {default}",
            name=found.name,
            default=DEFAULT,
        )
    return found


def architecture(folder: Path) -> str:
    """The architecture a model's folder is, from its `config.json` (`Qwen3ForCausalLM`), once
    it's checked that it has safetensors files, the converter converts it and llama.cpp runs
    what it makes; a ConvertError says what's wrong."""
    config = config_of(folder)
    named(config, folder.name)
    if not any(folder.glob("*.safetensors")):
        raise ConvertError("{folder} has no safetensors files", folder=folder.name)
    return checked(text_named(config))


def config_of(folder: Path) -> dict[str, Any]:
    """A model's folder's `config.json`; a ConvertError when it hasn't one it can read."""
    try:
        config = json.loads((folder / "config.json").read_text())
    except FileNotFoundError:
        raise ConvertError(
            "{folder} has no config.json: a model's folder has its config, tokenizer and "
            "safetensors files",
            folder=folder.name,
        ) from None
    except (OSError, ValueError) as e:
        raise ConvertError(
            "{folder}'s config.json can't be read: {error}", folder=folder.name, error=e
        ) from e
    if not isinstance(config, dict):
        raise ConvertError("{folder}'s config.json names no architecture", folder=folder.name)
    return config


def named(config: object, folder: str) -> str:
    """The architecture a model's `config.json` names, the first of its `architectures`."""
    names = config.get("architectures") if isinstance(config, dict) else None
    if not isinstance(names, list) or not names or not isinstance(names[0], str):
        raise ConvertError("{folder}'s config.json names no architecture", folder=folder)
    return names[0]


# Where a vision or audio model keeps its language model's config, which the converter reads as
# its text config, the last one found (`ModelBase.load_hparams`).
SUB_CONFIGS = ("text_config", "llm_config", "lm_config", "thinker_config", "language_config", "lfm")


def text_named(config: dict[str, Any]) -> str:
    """The architecture the converter converts a model's language model as, as its
    `get_model_architecture` chooses: the one its text config names (SmolVLM's
    `VLlama3ForCausalLM`), else the one its `config.json` names, which a few keep
    (`architectures.OWN_NAMED`)."""
    name = named(config, "config.json")
    if name in architectures.OWN_NAMED:
        return name
    text = None
    for key in SUB_CONFIGS:
        sub = config.get(key)
        if key == "thinker_config":
            sub = sub.get("text_config") if isinstance(sub, dict) else None
        if isinstance(sub, dict):
            text = sub
    names = text.get("architectures") if text else None
    if isinstance(names, list) and names and isinstance(names[0], str):
        return names[0]
    return name


def sees(config: dict[str, Any]) -> bool:
    """Whether the converter makes a projector that sees of a model's `config.json`: a vision
    model's, named by its vision config when that names one, else by its own, as the converter
    chooses."""
    vision = config.get("vision_config")
    if not isinstance(vision, dict):
        return False
    names = vision.get("architectures") or config.get("architectures") or []
    return isinstance(names, list) and bool(names) and architectures.projects(str(names[0]))


def checked(name: str) -> str:
    """`name`, once it's checked that the converter converts it and llama.cpp runs what it
    makes."""
    made = architectures.converted_to(name)
    if name not in architectures.CONVERTED:
        raise ConvertError(
            "llama.cpp's converter doesn't convert {architecture} models", architecture=name
        )
    if made and not architectures.loads(made):
        raise ConvertError(
            "llama.cpp {build} doesn't run {architecture} models",
            build=architectures.LOADED_BUILD,
            architecture=name,
        )
    return name


@dataclass(frozen=True)
class Programs:
    """What converting runs: the image runtime's Python, and the llama.cpp build's folder."""

    python: Path
    llama: Path
    quantize: Path


async def convert(
    programs: Programs,
    folder: Path,
    out: Path,
    kind: Quantization,
    environ: Mapping[str, str],
    tmp: Path,
    on_progress: Progress,
    own_code: bool = False,
) -> None:
    """Make the model in `folder` a GGUF file at `out` of `kind`: BF16, F16 and F32 by the
    converter, the others its BF16 quantized, that file beside `out` deleted once it's done. Its
    architecture is checked once it's converted, as a class may choose another as it converts.
    A model's own code (its folder's `.py` files) is run only when `own_code` says it may.
    Nothing's left at `out` but the whole file; cancelled, its programs are stopped."""
    direct = CONVERTER_TYPES.get(kind.name)
    first = out if direct else out.with_name(out.name + ".bf16")
    try:
        args = [str(folder), "--outfile", str(first), "--outtype", direct or "bf16"]
        await run_converter(programs, converter.SCRIPT, args, environ, tmp, on_progress, own_code)
        await checked_file(first)
        if not direct:
            await _quantize(programs, first, out, kind.name, environ, on_progress)
    except BaseException:
        out.unlink(missing_ok=True)
        raise
    finally:
        if first != out:
            first.unlink(missing_ok=True)


async def project(
    programs: Programs,
    folder: Path,
    out: Path,
    environ: Mapping[str, str],
    tmp: Path,
    on_progress: Progress,
    own_code: bool = False,
) -> None:
    """Make the projector of the vision model in `folder` a GGUF file at `out` (`--mmproj`), in
    F16, as the store downloads one, its progress said as `projector`. One that doesn't see (an
    audio model's alone: JIG gives models no sound) is refused; nothing's left at `out` but the
    whole file."""
    args = [str(folder), "--mmproj", "--outfile", str(out), "--outtype", "f16"]
    try:
        await run_converter(
            programs, converter.SCRIPT, args, environ, tmp, on_progress, own_code, "projector"
        )
        if not (await read_made(out)).get("clip.has_vision_encoder"):
            raise ConvertError("Its projector is for sound alone, which JIG doesn't give models")
    except BaseException:
        out.unlink(missing_ok=True)
        raise


async def run_converter(
    programs: Programs,
    script: str,
    args: list[str],
    environ: Mapping[str, str],
    tmp: Path,
    on_progress: Progress,
    own_code: bool = False,
    step: str = "convert",
) -> None:
    """Run one of the converter's scripts with `args`, its progress said as `step`; a
    ConvertError says why it failed."""
    # Only what a program needs of the engine's environment (`passed`), offline, with a home and
    # a hub's cache of its own, removed after, so nothing's asked of a hub or kept in the home
    # folder (transformers copies a model's code there, refused or not).
    env = passed(environ) | {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    main = ["-I", "-B", "-u", str(MAIN), *([OWN_CODE] if own_code else [])]
    main += [str(programs.llama / converter.FOLDER), script, *args]
    on_progress(step, None)

    def line(text: str) -> None:
        if m := re.search(r"Writing:\s*(\d+)%", text):
            on_progress(step, int(m[1]) / 100)

    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp, prefix="convert-") as own:
        env |= {
            "HF_HOME": own,
            "HOME": own,
            **({"USERPROFILE": own} if "USERPROFILE" in env else {}),
        }
        code, said = await _run(programs.python, main, env, Path(own), line)
    if code != 0:
        raise _converter_failed(said)


# What the converter's Python is given of the engine's environment: what a program needs to run,
# never the user's variables (their keys and tokens), as it runs a model's own code when that's
# allowed. Each `LC_` variable too.
PASSED = frozenset(
    {"PATH", "LANG", "LANGUAGE", "TMPDIR", "TEMP", "TMP", "LD_LIBRARY_PATH", "USERPROFILE"}
    | {"SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATHEXT"}  # Windows'
)


def passed(environ: Mapping[str, str]) -> dict[str, str]:
    """What the converter is given of `environ`: `PASSED`'s variables alone."""
    return {k: v for k, v in environ.items() if k in PASSED or k.startswith("LC_")}


def _converter_failed(said: list[str]) -> ConvertError:
    if any(REFUSED in s for s in said):
        return ConvertError(
            "This model's tokenizer is loaded by its own code (its .py files), which JIG runs "
            "only for a model downloaded by Add Model, in Preferences › AI, where it's allowed"
        )
    for s in said:
        if m := re.search(r"No module named '([\w.]+)'", s):
            return ConvertError(
                "The converter needs {package}, which the image runtime hasn't: update PyTorch "
                "under Runtimes, in Preferences › System",
                package=m[1].split(".")[0],
            )
    return ConvertError("The converter failed: {error}", error=_last_error(said))


async def read_made(made: Path) -> dict[str, Any]:
    """The header of a file the converter made; a ConvertError when it can't be read."""
    try:
        return await gguf.read_file(made)
    except (OSError, gguf.NotGGUF) as e:
        raise ConvertError("The converter's file can't be read: {error}", error=e) from e


async def checked_file(made: Path) -> dict[str, Any]:
    """The header of a file the converter made, once it's checked that llama.cpp runs the
    architecture it names, as a class may choose another as it converts."""
    meta = await read_made(made)
    arch = str(meta.get("general.architecture") or "")
    if not architectures.loads(arch):
        raise ConvertError(
            "llama.cpp {build} doesn't run {architecture} models",
            build=architectures.LOADED_BUILD,
            architecture=arch,
        )
    return meta


async def _quantize(
    programs: Programs,
    source: Path,
    out: Path,
    kind: str,
    environ: Mapping[str, str],
    on_progress: Progress,
) -> None:
    on_progress("quantize", 0.0)

    def line(text: str) -> None:
        if m := re.match(r"\[\s*(\d+)/\s*(\d+)\]", text):
            on_progress("quantize", int(m[1]) / max(int(m[2]), 1))

    args = [str(source), str(out), kind]
    code, said = await _run(programs.quantize, args, environment(environ), programs.llama, line)
    if code != 0:
        raise ConvertError("Quantizing failed: {error}", error=_last_error(said))


async def _run(
    program: Path,
    args: list[str],
    env: Mapping[str, str],
    cwd: Path,
    on_line: Callable[[str], None],
) -> tuple[int, list[str]]:
    """Run a program as a helper, each line it writes given to `on_line` (a line ended by a
    carriage return too, as a progress bar's are); its exit code and its last lines. Cancelled,
    it's stopped first."""
    process = await helpers.start(
        str(program),
        *args,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env=dict(env),
        cwd=str(cwd),
    )
    assert process.stdout is not None
    said: deque[str] = deque(maxlen=KEPT)
    rest = b""
    try:
        while chunk := await process.stdout.read(1 << 16):
            *lines, rest = re.split(rb"[\r\n]", rest + chunk)
            for raw in lines:
                if text := raw.decode(errors="replace").strip():
                    said.append(text)
                    on_line(text)
        if text := rest.decode(errors="replace").strip():
            said.append(text)
        await process.wait()
    except BaseException:
        # Stopped even when what's waiting is cancelled again.
        with contextlib.suppress(BaseException):
            await asyncio.shield(helpers.end(process))
        raise
    return process.returncode or 0, list(said)


def _last_error(said: list[str]) -> str:
    """What a program said of why it failed: its last line naming an error, else its last."""
    for s in reversed(said):
        if re.search(r"error|failed|exception", s, re.I):
            return s
    return said[-1] if said else ""
