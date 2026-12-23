"""The Agent node: a model with tools, and the tool loop (docs/ai/agents/behaviours.md)."""

from datetime import datetime
from typing import Any

from ... import agents
from ...counted import its_own
from ...event_values import jsonable
from ...node import Input, Node, Output, node
from ...operations.errors import Failed, Invalid
from ...providers import Options, Provider, ProviderError, memory
from ...providers.base import Format
from ..common import split_thinking
from .chat import (
    IMAGES,
    SYSTEM,
    chat_options,
    check_fits,
    default_window,
    profile_input,
    user_message,
    with_profile,
)
from .formats import PANELS, asked, format_inputs, json_output, parsed, read, told
from .options import options_list


@node(
    "ai.agent",
    label="Agent",
    category="AI",
    icon="lucide:bot",
    slow=True,
    cache=False,
    replies=True,
    panels=PANELS,
)
class Agent(Node):
    """A model that can use tools, through any connection (docs/ai/agents/behaviours.md). It's
    sent the tools' descriptions with the conversation; for each call it asks for, the tool runs
    (asking you first if it changes things and its setting says so) and its result goes back to
    the model, until it answers without calling one or Max Steps is reached.

    Tools run inside this run: their nodes show under this one. History is the conversation with
    the message, the calls, their results and the reply; Calls lists the calls made. Images go
    with the message to a model that can see, and a tool's pictures with its result. With Format
    JSON, the final reply is a JSON object (matching Schema, with JSON Schema), given
    parsed as JSON; tool calls are made as ever."""

    model = Input(
        "model",
        subtype="chat",
        description="A model that can use tools; empty uses the default chat model "
        "(Preferences › AI), or with Images the default vision model when the chat model can't "
        "see",
    )
    profile = profile_input()
    system = Input(str, multiline=True, name="System Prompt", description=SYSTEM)
    message = Input(str, multiline=True, description="The message to answer")
    pictures = Input(
        "image", id="images", name="Images", default=[], hide_value=True, description=IMAGES
    )
    history = Input("messages", hide_value=True)
    tools = Input("tools")
    skills = Input("skills")
    max_steps = Input(
        int,
        default=10,
        min=1,
        soft_max=50,
        description="Rounds of tool calls before it must answer",
        panel="advanced",
    )
    thinking = Input(bool, default=False, description="Let the model reason before answering")
    today = Input(
        bool,
        default=True,
        name="Tell It the Date",
        description="End the system prompt with today's date and weekday, so “tomorrow” or "
        "“Friday” means something. The time isn't given, so the prompt stays the same all day",
        panel="advanced",
    )
    format, schema = format_inputs()
    options = options_list(panel="advanced")
    reply = Output(str)
    reply_json = json_output()
    thoughts = Output(str, id="thinking", name="Thinking")
    conversation = Output("messages", id="history", name="History")
    calls = Output("json")

    async def run(
        self,
        model: str,
        profile: str,
        system: str,
        message: str,
        images: Any,
        history: list[dict[str, Any]],
        tools: list[Any],
        skills: list[Any],
        max_steps: int,
        thinking: bool,
        today: bool,
        format: str,
        schema: Any,
        options: dict[str, Any],
    ) -> dict:
        ops, chat = self.ctx.ops, self.ctx.chat
        pictures = await ops.image_references(images, chat, self.ctx.cause)
        known = ops.resolve_skills(skills)
        # The MCP servers its tools and its skills name, listed first if they haven't been
        # (docs/ai/mcp/agent-tools.md).
        await ops.reach_mcp(tools, *(s.tools for s in known))
        resolved = ops.resolve_tools(tools)
        # A tool that can't be used is left out, and said, so the agent answers without it.
        for t in resolved:
            if not t.available:
                self.ctx.log(f"“{t.label}” can't be used as a tool: {t.why}", "warning")
        toolbox = [t for t in resolved if t.available]
        ops.note_mcp_offered(toolbox, self.ctx)  # an untrusted server's descriptions count as read
        now = datetime.now().astimezone()  # the engine's time zone, as Current Time's
        dated = f"Today is {now:%A}, {now.date().isoformat()}." if today else ""
        schemas = [t.schema() for t in toolbox]
        if known:
            schemas.append(agents.load_skill_schema(known))
        conversation = [m for m in (history or []) if isinstance(m, dict)]
        if message or pictures:
            conversation.append(user_message(message, pictures))
        if not conversation:
            raise Invalid("nothing to answer: give a message or a history")
        seen = any(m.get("images") for m in conversation)
        chosen = await ops.seeing_model(model, seen)
        provider, model = chosen.provider, chosen.name
        await ops.check_sees(chosen, conversation)
        shows: bool | None = None  # whether a tool's pictures are shown it, asked when there are
        sent = chat_options(with_profile(self, profile, chosen.value, options))
        held = asked(format, schema, sent)
        given = (told(system, held), agents.skills_prompt(known) if known else "", dated)
        prompt = "\n\n".join(p for p in given if p)
        answering = False  # asked for its reply alone, held to Format, without tools
        context_length = sent.get("context", 0)
        thoughts: list[str] = []
        calls: list[dict[str, Any]] = []
        reply = ""
        steps = max(1, max_steps)
        set_here = context_length > 0
        window = context_length or None  # with 0, Ollama's default, known once a call is sent
        for step in range(steps + 1):
            last = step == steps  # out of steps: it must answer now
            prompted = [{"role": "system", "content": prompt}] if prompt else []
            offered = None if last or answering or not schemas else schemas
            # The conversation grows with each call and result: check every round.
            tokens = memory.prompt_tokens(prompted + conversation, offered)
            schema_tokens = memory.prompt_tokens([], offered)
            check_fits(provider, model, tokens, window, set_here, schema_tokens)
            sending = await ops.with_pictures(prompted + conversation, chat, self.ctx.cause)
            # A reply is held to Format only without tools
            # (docs/ai/agents/behaviours.md#the-agent-node).
            form = held if offered is None else None
            result = await self._chat(provider, model, sending, sent, thinking, offered, form)
            if window is None and (window := await default_window(provider, model, tokens)):
                check_fits(provider, model, tokens, window, set_here, schema_tokens)
            content, thought = result["content"], result["thinking"]
            content, thought = split_thinking(content, thought)
            if thought:
                thoughts.append(thought)
            wanted = [] if last else result["tool_calls"]
            if not content.strip() and not wanted and (written := result["tokens"] or 0):
                # A runtime drops what it can't read as words or a call, such as a call in a form
                # its parser for the model doesn't know (gemma4 and qwen3.5 in Ollama, often).
                among = ", its thinking among them" if thought else ""
                raise Failed(
                    "{model} ended its turn with no reply and no call, though it wrote {written} "
                    "tokens{among}: {label} couldn't read them, which is most often a tool call "
                    "in a form it doesn't parse",
                    model=model,
                    written=written,
                    among=among,
                    label=provider.label,
                )
            if held and not wanted and offered is not None and read(content, held)[1]:
                # It answered with tools offered, so its answer wasn't held to Format and isn't
                # JSON as asked: asked again for it alone, without tools, held to Format.
                self.ctx.log(
                    "Its reply wasn't JSON as Format asks, so it was asked for again, held to it",
                    "info",
                )
                answering = True
                continue
            entry: dict[str, Any] = {"role": "assistant", "content": content}
            if wanted:
                entry["tool_calls"] = wanted
            entry.update(result.get("state") or {})  # what the service needs back, if any
            conversation.append(entry)
            reply = content
            if not wanted:
                break
            for call in wanted:
                fn = call.get("function") or {}
                done = await ops.use_tool(
                    toolbox, str(fn.get("name") or ""), fn.get("arguments"), self.ctx, known
                )
                # A skill loaded lends its tools from the next round to the turn's end.
                for t in done.get("lent") or []:
                    toolbox.append(t)
                    schemas.append(t.schema())
                ops.note_mcp_offered(done.get("lent") or [], self.ctx)
                calls.append(
                    {
                        k: jsonable(done[k])
                        for k in ("tool", "label", "arguments", "ok", "error", "denied", "result")
                        if k in done
                    }
                )
                result_message = {
                    "role": "tool",
                    "tool_name": done["tool"],
                    "content": done["content"],
                }
                if done.get("images"):
                    if shows is None:
                        # To a model that can see, or that was given pictures and so may.
                        sees = await ops.sees(chosen)
                        shows = sees is True or (sees is None and seen)
                    if shows:
                        result_message["images"] = done["images"]
                conversation.append(result_message)
        return {
            "reply": reply,
            "json": parsed(reply, held, model),
            "thinking": "\n\n".join(thoughts),
            "history": conversation,
            "calls": calls,
        }

    async def _chat(
        self,
        provider: Provider,
        model: str,
        messages: list[dict[str, Any]],
        options: Options,
        thinking: bool,
        tools: list[dict[str, Any]] | None,
        format: Format,
    ) -> dict[str, Any]:
        try:
            with its_own():
                said = await provider.chat(
                    model,
                    messages,
                    options=options,
                    think=thinking,
                    tools=tools,
                    format=format,
                    on_chunk=lambda channel, text: self.ctx.stream(
                        text, "thinking" if channel == "thinking" else "text"
                    ),
                )
            return dict(said)
        except ProviderError as e:
            raise Failed(str(e)) from e
