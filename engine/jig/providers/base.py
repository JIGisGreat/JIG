"""What every provider does (docs/ai/models/connections.md): one interface the engine reaches
models through, whatever runs them. A provider is a connection's adapter, made for each use
from the connection's address and key, so it holds nothing between calls.

Messages are in one form for every provider, Ollama's, which is what a `messages` value holds:
`{"role", "content"}`, with an assistant's `tool_calls` (`[{"function": {"name",
"arguments"}}]`, arguments an object) and a tool's result as `{"role": "tool", "tool_name",
"content"}`. An adapter turns them into its service's form and back.

Errors are `ProviderError`, with a message meant for the user."""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, ClassVar, NotRequired, TypedDict

from ..messages import Message, Said, counted
from . import memory

if TYPE_CHECKING:
    from ..settings import Settings
    from .demand import Demand


class ProviderError(Said, Exception):
    pass


class Unreachable(ProviderError):
    """A connection that didn't answer, said with where its address is set; `short()` without
    that, for Preferences' own Test Connection, where the user already is. Raised with `name`,
    `url` and `type` among its values."""

    def short(self) -> Message:
        if "Is Ollama running?" in self.key:
            return Message(
                "Can't reach {name} at {url} ({type}). Is Ollama running?", **self.values
            )
        return Message("Can't reach {name} at {url} ({type}).", **self.values)


class Unsupported(ProviderError):
    """What a provider can't do (an unload through a cloud API)."""


class Options(TypedDict, total=False):
    """A chat's settings, each left out for the model's own (docs/ai/models/nodes.md#options):
    sampling, `max_tokens` (the reply's), `context` (the window it runs in, which only local
    models take), `stop` texts, penalties, `seed`, and `effort` ("low", "medium" or "high"),
    how much a reasoning model thinks; then llama.cpp's own samplers, its `grammar` and
    `logit_bias` (`[word, bias]` pairs, false for never). A provider sends those in its
    `options`."""

    temperature: float
    top_p: float
    top_k: int
    min_p: float
    max_tokens: int
    context: int
    stop: list[str]
    repeat_penalty: float
    repeat_last_n: int
    presence_penalty: float
    frequency_penalty: float
    typical_p: float
    top_n_sigma: float
    xtc_probability: float
    xtc_threshold: float
    dry_multiplier: float
    dry_base: float
    dry_allowed_length: int
    dry_penalty_last_n: int
    mirostat: int
    mirostat_tau: float
    mirostat_eta: float
    dynatemp_range: float
    dynatemp_exponent: float
    grammar: str
    logit_bias: list[list[Any]]
    seed: int
    effort: str


# Every option, in the order the nodes offer them.
OPTIONS: tuple[str, ...] = tuple(Options.__annotations__)


class Reply(TypedDict):
    """A chat's whole reply: its text and its thinking, the tool calls it asks for (in the
    messages' form, each with the `id` the service gave it), why it stopped (`stop`, `length`,
    `tool_calls`, or the service's own word), and the tokens it wrote when the provider says.

    `state` is what the service needs back on the assistant's message to go on from it, as its
    signed thinking during tool calls: fields to keep on that message in the conversation,
    named for the kind (`anthropic`, `google`), which other kinds ignore."""

    content: str
    thinking: str
    tool_calls: list[dict[str, Any]]
    finish: str | None
    tokens: int | None
    state: NotRequired[dict[str, Any]]


# Words in a model's name that say what it's for, when its service doesn't (OpenAI's list).
IMAGE_WORDS = ("dall-e", "gpt-image", "imagen", "flux", "stable-diffusion", "sdxl")
NEITHER_WORDS = ("whisper", "tts", "transcribe", "moderation", "realtime", "audio")


def kinds_by_name(name: str) -> list[str]:
    """What a model is for, of `types.MODEL_KINDS`, told from its name: an embedding or image
    model by the words in it, one for sound or moderation as none of them, and a chat model
    otherwise."""
    n = name.lower()
    if "embed" in n:
        return ["embedding"]
    if any(w in n for w in IMAGE_WORDS):
        return ["image"]
    if any(w in n for w in NEITHER_WORDS):
        return []
    return ["chat"]


# A reply asked for as JSON (docs/ai/models/replies-and-embeddings.md#json-replies): "json" for any
# JSON object, or a JSON schema it must match; None for text.
Format = str | dict[str, Any] | None


def closed(schema: dict[str, Any]) -> dict[str, Any]:
    """A copy of a JSON schema with every object that doesn't say otherwise closed
    (`additionalProperties: false`), as Anthropic's and OpenAI's strict structured outputs
    require. Walked with a stack, since a schema may nest deeply."""
    out = copy.deepcopy(schema)
    stack: list[Any] = [out]
    while stack:
        part = stack.pop()
        if not isinstance(part, dict):
            continue
        if (part.get("type") == "object" or "properties" in part) and (
            "additionalProperties" not in part
        ):
            part["additionalProperties"] = False
        for key in ("properties", "patternProperties", "$defs", "definitions"):
            if isinstance(part.get(key), dict):
                stack.extend(part[key].values())
        for key in ("anyOf", "allOf", "oneOf", "prefixItems"):
            if isinstance(part.get(key), list):
                stack.extend(part[key])
        stack.extend(part.get(k) for k in ("items", "additionalProperties", "not"))
    return out


# Each piece of a reply as it streams: ("content" or "thinking", text).
OnChunk = Callable[[str, str], None]
# Told the tokens kept of a text too long to embed whole, cut to fit; 0 when they aren't said.
OnCut = Callable[[int], None]


class Provider:
    """A connection's adapter. Subclasses set what describes their kind and implement what
    their service can do; what it can't raises `Unsupported`, with why."""

    kind: ClassVar[str]
    label: ClassVar[str]
    # What a new connection of the kind is named, and so its id: `label` unless set.
    named: ClassVar[str] = ""
    # What Preferences says of the address under its field.
    hint: ClassVar[str] = ""
    # The address an empty URL means, and the environment variable a new connection's key is
    # read from ("" when the service takes none).
    address: ClassVar[str] = ""
    key_variable: ClassVar[str] = ""
    # The variable that, set on a first start, makes a connection of the kind then
    # (docs/ai/models/connections.md): its key's unless set.
    found_by: ClassVar[str] = ""
    # Whether its models run on a machine it manages: loading and unloading mean something.
    manages: ClassVar[bool] = False
    # Whether Add Connection offers it: JIG's own is always there, once.
    addable: ClassVar[bool] = True
    # Whether its list says which models can see (`vision` among their kinds); an
    # OpenAI-compatible server's doesn't, so pictures are sent and its server says.
    tells_vision: ClassVar[bool] = True
    # The chat options it sends, of `OPTIONS`; the rest are left out, and dimmed where they're
    # given (docs/ai/models/nodes.md#options).
    options: ClassVar[frozenset[str]] = frozenset()

    @classmethod
    def default_url(cls, settings: Settings) -> str:
        """What an empty address means: the service's own, or the variable a kind reads it from
        (Ollama's `OLLAMA_HOST`)."""
        return cls.address

    def __init__(self, name: str, url: str, key: str | None = None):
        self.name = name
        self.url = url
        self.key = key or None
        # On this machine, a connection that loads models shares its GPU with the others: its
        # id, the loads made by demand (docs/ai/models/runtime.md#loading-by-demand), and Keep
        # Models Loaded in seconds. Elsewhere, its server's own.
        self.connection = ""
        self.demand: Demand | None = None
        self.keep: float | None = None

    def _dropped(self, e: Exception) -> ProviderError:
        """A reply that had started and stopped: it answered, so it isn't unreachable."""
        return ProviderError(
            "The connection to {name} dropped mid-reply ({type}). Try again.",
            name=self.name,
            type=type(e).__name__,
        )

    async def models(self) -> list[dict[str, Any]]:
        """Its models, each `{name, size, family, parameters, quantization, modified, digest}`,
        those it doesn't know as None, and `kinds` when the list says what each is for."""
        raise NotImplementedError

    async def kinds(self, model: dict[str, Any]) -> list[str]:
        """What one of `models()` is for, of `types.MODEL_KINDS`
        (docs/ai/models/connections.md#the-model-value): what the list said, or what its name
        tells."""
        return model.get("kinds") or kinds_by_name(model["name"])

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        *,
        options: Options | None = None,
        think: bool = False,
        on_chunk: OnChunk | None = None,
        tools: list[dict[str, Any]] | None = None,
        format: Format = None,
    ) -> Reply:
        """Stream a chat. With `think`, a model that can reason first does, and one that can't
        answers without. With `tools` (function schemas), it may ask for calls instead of
        answering (docs/ai/agents/behaviours.md). With `format`, its reply is held to JSON as
        far as its service can hold it (docs/ai/models/replies-and-embeddings.md#json-replies),
        never with tools."""
        raise NotImplementedError

    async def embed(self, model: str, text: str, on_cut: OnCut | None = None) -> list[float]:
        """A text's embedding (docs/ai/models/replies-and-embeddings.md#embeddings); `on_cut` is
        told when it was too long and only its beginning was embedded."""
        raise Unsupported("{name} can't embed texts", name=self.name)

    async def loaded(self) -> list[dict[str, Any]]:
        """The models loaded now, each `{name, size, vram, context, until}`: memory in bytes,
        the context it was loaded with and when it'll be unloaded."""
        raise Unsupported("{name} doesn't say which models are loaded", name=self.name)

    async def window(self, model: str) -> int | None:
        """The context window `model` runs in now, when the provider decides it and says."""
        return None

    async def fitting(self, model: str) -> int | None:
        """The context `model` runs with when a call sets none, chosen as what fits on this
        machine (docs/ai/context.md#the-context-window). None when it isn't chosen so."""
        return None

    async def details(self, model: str) -> dict[str, Any]:
        """What's known of a model's shape, for what it costs (docs/editors/agents.md#sidebar-n):
        `{family, parameters, quantization, format, capabilities, context_length, kv}`, `kv`
        from `memory.kv_cache`."""
        raise Unsupported("{name} doesn't describe its models", name=self.name)

    async def split(self, model: str, size: int, kv: tuple[int, int] | None) -> memory.Split:
        """Where `model`'s memory goes once loaded (docs/ai/models/model-settings.md), from its
        `size` and its `kv` (`details`'): all on the GPU, at f16, unless its runtime's settings
        say otherwise, which Ollama's can't be read for."""
        return memory.Split(size, kv)

    async def load(self, model: str) -> None:
        raise Unsupported("{name} doesn't load models: its service does", name=self.name)

    async def unload(self, model: str) -> None:
        raise Unsupported("{name} doesn't unload models: its service does", name=self.name)

    async def make_room(self, model: str) -> bool:
        """Give `model`'s room on the GPU to another (docs/ai/models/runtime.md#loading-by-demand):
        True when it was unloaded, False when it was moved out of the GPU and stays loaded."""
        await self.unload(model)
        return True

    async def test(self) -> Message:
        """Whether it answers, in words: raises `ProviderError` when it doesn't."""
        n = len(await self.models())
        return counted("Connected: {n} model.", "Connected: {n} models.", n=n)
