"""A repository's language model in safetensors, to download and convert
(docs/ai/models/converting.md): whether a folder of it is one, from its
`config.json`'s architecture, and the files converting it needs, its shards, config, tokenizer and
chat template, read before anything is downloaded, and whether it sees (its projector made too);
or a LoRA adapter's, with its base model's config, read from the hub. Converting them is
`converting.py`'s and `converting_lora.py`'s."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Awaitable, Callable, Collection, Mapping
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import Any

from . import converting, converting_lora, git_models, hub

# The most of a settings file read: a config, a tokenizer's config or a shards' index.
LIMIT = 8 * 1024 * 1024
INDEX = "model.safetensors.index.json"
# What a tokenizer and its template are kept in, beside the config and the weights.
KEPT = (".json", ".model", ".tiktoken", ".jinja", ".txt", ".vocab")
# Mistral's own copy of the weights, beside transformers' shards, which the converter reads.
MISTRAL = "consolidated"
# What a download's files are kept in until they're converted: `<model>.convert/`.
FOLDER = ".convert"


# A small JSON file of the repository's, read whole.
Read = Callable[[dict[str, Any]], Awaitable[Any]]
# A LoRA adapter's base model's config, by its repository on the hub.
ReadBase = Callable[[str], Awaitable[Any]]


@dataclass
class Convertible:
    """A repository's folder of a language model in safetensors: named for the repository (or
    its folder), its architecture, why it can't be converted (`error`), the files converting
    it needs, and its own code (`.py` files), downloaded only when it's allowed, which its
    tokenizer or config may need (`own_code`, they name a class of its own); whether its
    projector is made too (`sees`). A LoRA adapter's (`adapter`) names its base model's
    repository (`base`), whose config (`base_config`) it's converted against."""

    name: str
    architecture: str
    error: converting.ConvertError | None = None
    files: list[dict[str, Any]] = field(default_factory=list)
    code: list[dict[str, Any]] = field(default_factory=list)
    own_code: bool = False
    sees: bool = False
    adapter: bool = False
    base: str = ""
    base_config: dict[str, Any] | None = None

    @property
    def size(self) -> int:
        return sum(int(f.get("size") or 0) for f in self.files)


async def offer(
    src: hub.Source, listed: list[dict[str, Any]], read: Read, read_base: ReadBase
) -> Convertible | None:
    """What converting the model in the folder pasted (or the repository's top) needs; None when
    it isn't a language model in safetensors (no `config.json` naming an architecture beside
    safetensors files) or a LoRA adapter (its config beside its safetensors file). A hub's error
    reading its settings is a `SourceError`."""
    if src.url:
        return None
    folder = _folder(src, listed)
    here = {PurePosixPath(f["path"]).name: f for f in listed if _parent(f["path"]) == folder}
    if converting_lora.CONFIG in here and converting_lora.WEIGHTS in here:
        return await _adapter(_name(src, folder), here, read, read_base)
    weights = [f for n, f in here.items() if n.endswith(".safetensors")]
    if "config.json" not in here or not weights:
        return None
    config = await read(here["config.json"])
    try:
        architecture = converting.named(config, "config.json")
    except converting.ConvertError:
        return None
    found = Convertible(_name(src, folder), architecture)
    try:
        converting.checked(converting.text_named(config))
    except converting.ConvertError as e:
        found.error = e
        return found
    found.sees = converting.sees(config)
    indexed = indexed_by(await read(here[INDEX])) if INDEX in here else None
    read_by = set(converted([PurePosixPath(f["path"]).name for f in weights], indexed))
    weights = [f for f in weights if PurePosixPath(f["path"]).name in read_by]
    kept = [f for n, f in here.items() if n.lower().endswith(KEPT)]
    found.files = sorted([*weights, *kept], key=lambda f: f["path"])
    found.code = sorted((f for n, f in here.items() if n.endswith(".py")), key=lambda f: f["path"])
    if found.code:
        tokenizer = here.get("tokenizer_config.json")
        named_by = [config, await read(tokenizer) if tokenizer else {}]
        found.own_code = any(isinstance(c, dict) and c.get("auto_map") for c in named_by)
    return found


async def _adapter(
    name: str, here: dict[str, dict[str, Any]], read: Read, read_base: ReadBase
) -> Convertible:
    """A LoRA adapter's folder: its base model's architecture, from that model's config on the
    hub, or why it can't be converted."""
    found = Convertible(name, "", adapter=True)
    try:
        base = converting_lora.checked(await read(here[converting_lora.CONFIG]), name)
        found.base = converting_lora.on_hub(base)
        try:
            config = await read_base(base)
        except hub.SourceError as e:
            raise converting.ConvertError(
                "Its base model {base}'s config can't be read: {error}", base=base, error=str(e)
            ) from e
        found.architecture = converting.named(config, base)
        converting.checked(converting.text_named(config))
        found.base_config = config
    except converting.ConvertError as e:
        found.error = e
        return found
    found.files = [here[converting_lora.CONFIG], here[converting_lora.WEIGHTS]]
    return found


def _name(src: hub.Source, folder: str) -> str:
    return PurePosixPath(folder).name if folder else src.repo.rsplit("/", 1)[-1]


def _folder(src: hub.Source, listed: list[dict[str, Any]]) -> str:
    """The folder pasted: `path` when it's one, a file's own folder when it names a file."""
    path = src.path.strip("/")
    if path and any(f["path"] == path for f in listed):
        return _parent(path)
    return path


def _parent(path: str) -> str:
    parent = str(PurePosixPath(path).parent)
    return "" if parent == "." else parent


def indexed_by(index: Any) -> set[str]:
    """The shards a `model.safetensors.index.json` names, none when it isn't one."""
    weight_map = index.get("weight_map") if isinstance(index, dict) else None
    if not isinstance(weight_map, dict):
        return set()
    return {v for v in weight_map.values() if isinstance(v, str)}


def converted(names: list[str], indexed: Collection[str] | None) -> list[str]:
    """Of a folder's safetensors files, by name, those the converter reads, what Download and
    Convert downloads and Convert Model's room is counted from: the shards its index names
    (`indexed`; every file when it names none of them), else all but Mistral's own copy of the
    weights when there are others."""
    if indexed is not None:
        return [n for n in names if n in indexed] or names
    return [n for n in names if not n.startswith(MISTRAL)] or names


async def _whole(chunks: AsyncIterator[bytes]) -> dict[str, Any]:
    got = bytearray()
    async for chunk in chunks:
        got += chunk
        if len(got) > LIMIT:
            raise ValueError("it's too large to be a model's settings")
    return {"value": json.loads(got)}


def reader(peek: hub.Peek, listing: git_models.Listing | None) -> Read:
    """How a repository's settings are read: from the start of their downloads, as headers are,
    or a file in Git itself from its clone, fetched then, as a listing has only the smallest."""

    async def read(f: dict[str, Any]) -> Any:
        if listing is None or f["sha256"]:
            return (await peek(f, _whole))[0]["value"]
        text = await git_models.read_text(listing, f"{listing.commit}:{f['path']}")
        try:
            return json.loads(text)
        except ValueError as e:
            name = PurePosixPath(f["path"]).name
            raise hub.SourceError("{name}: {error}", name=name, error=e) from e

    return read


def base_reader(environ: Mapping[str, str]) -> ReadBase:
    """How a LoRA adapter's base model's config is read: its `config.json` alone, from the hub
    `HF_ENDPOINT` sets, as its adapter names a repository there."""

    async def read_base(repo: str) -> Any:
        src = hub.Source(hub=hub.hub_address(environ), repo=repo)
        return (await hub.peeker(src, environ)({"path": "config.json"}, _whole))[0]["value"]

    return read_base
