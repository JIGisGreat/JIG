"""Chat and Embed (docs/ai/models/nodes.md), through the connection a model value names,
and the Options picked as a provider takes them (the list offered is `options.py`)."""

import re
from collections.abc import Awaitable, Callable
from typing import Any, cast

from ...node import Input, Node, Output, node
from ...operations.errors import Failed, Invalid
from ...providers import Options, Provider, ProviderError, memory
from ..common import split_thinking
from .formats import PANELS, asked, format_inputs, json_output, parsed, told
from .options import OPTION_OF, UNSET_AT_ZERO, options_list, uses
from .store import downloading

MODEL = (
    "The model to chat with; empty uses the default chat model (Preferences › AI), or with "
    "Images the default vision model when the chat model can't see"
)
IMAGES = (
    "Pictures sent with the message, for a model that can see: an image reference "
    "(image:<id>) or a file's path, or a list of them"
)
SYSTEM = "Instructions sent before the conversation. Empty sends none"
THINKING = "Let the model reason before answering. Slower; ignored by models that can't"
SEED = "0 picks a random seed. Replies are cached: change the seed for a new one"
PROFILE = (
    "A model profile's id, from List Model Profiles: options kept for the model and a use "
    "(Preferences › AI › Model Profiles), sent under the Options set here, which win. Empty for "
    "none: the model's own settings"
)
# No runtime's default window has been smaller (Ollama's, once): a prompt that fits it fits any.
SMALLEST_WINDOW = 2048


def profile_input() -> Input:
    """Chat's and Agent's Profile: a menu of the profiles for the node's Model."""
    return Input(
        str,
        suggest="model_profiles",
        suggest_by="model",
        default="",
        description=PROFILE,
    )


def with_profile(n: Node, profile: str, model: str, picked: dict[str, Any]) -> dict[str, Any]:
    """The options picked on a node laid over its profile's, for the model value it runs with
    (docs/ai/models/nodes.md#model-profiles): one gone or not for the model is said and left out."""
    theirs, why = n.ctx.ops.profile_options(profile, model)
    if why:
        n.ctx.log(str(why), "warning")
    return {**theirs, **picked}


def chat_options(picked: dict[str, Any], seed: int = 0) -> Options:
    """The options picked as a provider takes them: the stop texts and the logit biases as
    lists, Mirostat's mode a number, and an integer at 0 (or no stop text) left out, as is a seed
    of 0."""
    out: dict[str, Any] = {}
    for field, value in picked.items():
        key = OPTION_OF.get(field, field)
        if key == "stop":
            value = [line for line in str(value or "").splitlines() if line]
        elif key == "logit_bias":
            value = biases(str(value or ""))
        elif key == "mirostat":
            value = int(value)
        if value in ("", None, []) or (key in UNSET_AT_ZERO and not value):
            continue
        out[key] = value
    if seed > 0:
        out["seed"] = seed
    return cast(Options, out)


BIAS = re.compile(r"^(.+?)\s*:\s*(\S+)$")


def biases(text: str) -> list[list[Any]]:
    """Logit Bias's lines as llama.cpp takes them, `[word, bias]`, false for never; a ValueError
    for a line that isn't `word: bias`."""
    out: list[list[Any]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        found = BIAS.match(line.strip())
        how = found[2].lower() if found else ""
        if found and how == "never":
            out.append([found[1], False])
            continue
        try:
            bias = float(how)
        except ValueError:
            bias = None
        if not found or bias is None or not -100 <= bias <= 100:
            raise Invalid(
                "Logit Bias's line {line} isn't a word, a colon and a number from -100 to 100, or "
                "never",
                line=repr(line.strip()),
            )
        out.append([found[1], bias])
    return out


async def default_window(provider: Provider, model: str, tokens: int) -> int | None:
    """Without a Context Length, the window the runtime gave a chat just sent: Ollama's from
    /api/ps, JIG's its worker's (docs/ai/models/replies-and-embeddings.md#context-length). None
    when a prompt of about `tokens` fits any default (no need to ask) or the runtime doesn't say."""
    if tokens <= SMALLEST_WINDOW:
        return None
    try:
        return await provider.window(model)
    except ProviderError:
        return None


def too_big(
    provider: Provider, model: str, tokens: int, window: int, set_here: bool, tools: int = 0
) -> str | None:
    """Why a prompt of about `tokens` doesn't fit `window`, or None when it does: what doesn't
    fit isn't seen, and Ollama cuts the start, the user's message with it."""
    if tokens <= window:
        return None
    given = (
        f"its Context Length of {window:,}"
        if set_here
        else f"the {window:,} {provider.label} gives it when Context Length is 0"
    )
    enough = 1 << max(0, round(tokens * 1.5) - 1).bit_length()  # room for the reply
    fewer = f", or give it fewer tools (they're about {tools:,} of them)" if tools else ""
    return (
        f"{model} was sent about {tokens:,} tokens, more than {given}, so it can't see all of "
        f"it. Set Context Length to {enough:,}{fewer}"
    )


def check_fits(
    provider: Provider,
    model: str,
    tokens: int,
    window: int | None,
    set_here: bool,
    tools: int = 0,
):
    """Fail if a prompt of about `tokens` doesn't fit `window` (None: not known)."""
    if window and (why := too_big(provider, model, tokens, window, set_here, tools)):
        raise Failed(why)


def user_message(text: str, pictures: list[str]) -> dict[str, Any]:
    """A user's message, its pictures as references
    (docs/ai/models/replies-and-embeddings.md#images-in-messages)."""
    return {"role": "user", "content": text, **({"images": pictures} if pictures else {})}


@node(
    "ai.chat",
    label="Chat",
    category="AI",
    icon="lucide:message-square",
    slow=True,
    replies=True,
    panels=PANELS,
)
class Chat(Node):
    """Chat with a model, through any connection. The reply streams onto the node as it's
    written. Images go with the prompt, to a model that can see. With Format JSON, the reply is
    a JSON object (matching Schema, with JSON Schema), given parsed as JSON.

    Messages is the history plus this prompt and the reply; the system prompt isn't part of
    it, so a follow-up Chat sets its own."""

    model = Input("model", subtype="chat", description=MODEL)
    profile = profile_input()
    system = Input(str, multiline=True, name="System Prompt", description=SYSTEM)
    prompt = Input(str, multiline=True, description="The message to send it")
    pictures = Input(
        "image", id="images", name="Images", default=[], hide_value=True, description=IMAGES
    )
    history = Input("messages", hide_value=True)
    thinking = Input(bool, default=False, description=THINKING)
    seed = Input(
        int, default=0, min=0, description=SEED, connections=uses("seed"), panel="advanced"
    )
    format, schema = format_inputs()
    options = options_list(panel="advanced")
    response = Output(str)
    reply_json = json_output()
    thoughts = Output(str, id="thinking", name="Thinking")
    messages = Output("messages")

    @classmethod
    def cached_with(cls, ops: Any, values: dict[str, Any]) -> Any:
        """Its profile's options as they are now."""
        return ops.model_profile_held(values.get("profile", "")) if ops is not None else None

    async def run(
        self,
        model: str,
        profile: str,
        system: str,
        prompt: str,
        images: Any,
        history: list[dict[str, Any]],
        thinking: bool,
        seed: int,
        format: str,
        schema: Any,
        options: dict[str, Any],
    ) -> dict:
        ops, chat = self.ctx.ops, self.ctx.chat
        pictures = await ops.image_references(images, chat, self.ctx.cause)
        history = list(history or [])
        turn = [user_message(prompt, pictures)] if prompt or pictures else []
        conversation = [*history, *turn]
        if not conversation:
            raise Invalid("nothing to send: give a prompt or a history")
        seen = any(m.get("images") for m in conversation)
        chosen = await ops.seeing_model(model, seen)
        provider, model = chosen.provider, chosen.name
        await ops.check_sees(chosen, conversation)
        sent = chat_options(with_profile(self, profile, chosen.value, options), seed)
        held = asked(format, schema, sent)
        system = told(system, held)
        messages = [{"role": "system", "content": system}] if system else []
        messages += conversation

        context_length = sent.get("context", 0)
        tokens = memory.prompt_tokens(messages)
        check_fits(provider, model, tokens, context_length, True)
        try:
            result = await provider.chat(
                model,
                await ops.with_pictures(messages, chat, self.ctx.cause),
                options=sent,
                think=thinking,
                on_chunk=lambda channel, text: self.ctx.stream(
                    text, "thinking" if channel == "thinking" else "text"
                ),
                format=held,
            )
        except ProviderError as e:
            raise Failed(str(e)) from e
        if not context_length:
            window = await default_window(provider, model, tokens)
            check_fits(provider, model, tokens, window, False)
        response, thoughts = result["content"], result["thinking"]
        response, thoughts = split_thinking(response, thoughts)
        return {
            "response": response,
            "json": parsed(response, held, model),
            "thinking": thoughts,
            "messages": [*conversation, {"role": "assistant", "content": response}],
        }


@node("ai.embed", label="Embed", category="AI", icon="lucide:scatter-chart", slow=True)
class Embed(Node):
    """A text's embedding from an embedding model: a list of numbers placed so that texts alike
    in meaning are near each other. Compare it with Similarity, or store it in a record and find
    similar ones with Search Records by Vector. Without a default, JIG's own nomic-embed-text is
    used, downloaded the first time."""

    model = Input(
        "model",
        subtype="embedding",
        description=(
            "An embedding model; empty uses the default (Preferences › AI), or JIG's own, "
            "nomic-embed-text"
        ),
    )
    text = Input(str, multiline=True, description="The text to embed")
    vector = Output("json")
    dimensions = Output(int)

    async def run(self, model: str, text: str) -> dict:
        vector = await embedder(self, model)(text)
        return {"vector": vector, "dimensions": len(vector)}


def embedder(n: Node, model: str) -> Callable[[str], Awaitable[list[float]]]:
    """Texts embedded by `model` for the node `n`: JIG's own model's download shown on it, a
    text cut to fit warned of, and a model's error the node's."""

    def cut(kept: int) -> None:
        first = f"its first {kept:,} tokens" if kept else "its beginning"
        n.ctx.log(
            f"The text was longer than the model takes, so only {first} were embedded: "
            "split it to embed the rest",
            "warning",
        )

    async def embed(text: str) -> list[float]:
        try:
            return await n.ctx.ops.embed(model, text, downloading(n), n.ctx.cause, cut)
        except ProviderError as e:
            raise Failed(str(e)) from e

    return embed
