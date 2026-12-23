"""A reply as JSON (docs/ai/models/replies-and-embeddings.md#json-replies): Chat's and the Agent
node's Format and Schema, the JSON output, what the model is told, and its reply read and checked.
Each provider holds the reply to the format as its service can (`providers/`); this module holds no
nodes."""

import json
import re
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, best_match
from jsonschema.validators import validator_for

from ...messages import Message
from ...node import Input, Output, Panel
from ...operations.errors import Failed, Invalid
from ...providers.base import Format, Options

FORMATS = [("text", "Text"), ("json", "JSON"), ("schema", "JSON Schema")]
AS_JSON = ("format", ["json", "schema"])

FORMAT = (
    "Text for a reply in words; JSON for a JSON object, or JSON Schema for one that "
    "matches Schema, given parsed as JSON. The model is held to it where its server can, and "
    "the reply is checked"
)
SCHEMA = (
    "A JSON schema the reply must match, such as "
    '{"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}'
)

# A reply wrapped whole in a Markdown code block, as a model not held to JSON often writes it.
FENCED = re.compile(r"^```[\w-]*\s*\n(.*?)\n?```$", re.DOTALL)


# Chat's and Agent's panels (docs/graph/nodes/menus-and-panels.md#panels): Format's and Schema's,
# and their less used settings'.
FORMAT_PANEL = Panel("output_format", "Output Format")
PANELS = (FORMAT_PANEL, Panel("advanced", "Advanced"))


def format_inputs() -> tuple[Input, Input]:
    """Format, and the Schema only its last choice uses: JSON typed as text, or a JSON value
    linked, which arrives as its text. Both in the Output Format panel."""
    return (
        Input("enum", options=FORMATS, default="text", description=FORMAT, panel=FORMAT_PANEL.id),
        Input(
            str,
            multiline=True,
            default="",
            usage_by_menu=("format", ["schema"]),
            description=SCHEMA,
            panel=FORMAT_PANEL.id,
        ),
    )


def json_output() -> Output:
    """The reply parsed, shown while Format asks for JSON."""
    return Output("json", id="json", name="JSON", usage_by_menu=AS_JSON)


def asked(format: str, schema: Any, options: Options) -> Format:
    """What a provider is asked for: None for text, "json", or the schema, checked. A Grammar
    option shapes the reply too, so it can't be given with JSON."""
    if format not in ("json", "schema"):
        return None
    if options.get("grammar"):
        raise Invalid("Grammar and a JSON Format both shape the reply: remove one of them")
    if format == "json":
        return "json"
    if isinstance(schema, str) and schema.strip():
        try:
            schema = json.loads(schema)
        except ValueError as e:
            raise Invalid("Schema isn't JSON: {error}", error=str(e)) from e
    if not isinstance(schema, dict) or not schema:
        raise Invalid("Format is JSON Schema, so give a Schema: a JSON schema object")
    try:
        validator_for(schema, default=Draft202012Validator).check_schema(schema)
    except SchemaError as e:
        raise Invalid("Schema isn't a valid JSON schema: {error}", error=e.message) from e
    return schema


def told(system: str, format: Format) -> str:
    """The system prompt ending with what the reply must be, so a model that isn't held to it
    knows, and one that is writes what it's held to."""
    if not format:
        return system
    said = "Answer with JSON only, no other words"
    if isinstance(format, dict):
        said += f", matching this JSON schema: {json.dumps(format, ensure_ascii=False)}"
    return "\n\n".join(p for p in (system, said + ".") if p)


def read(text: str, format: Format, model: str = "") -> tuple[Any, Message | None]:
    """A reply's JSON, and why it isn't what was asked for (None when it is), naming `model`. A
    whole reply in a code block is read inside it."""
    body = text.strip()
    began = body[:200] + ("…" if len(body) > 200 else "")
    if fenced := FENCED.match(body):
        body = fenced.group(1).strip()
    try:
        value = json.loads(body)
    except ValueError as e:
        why = "{model}'s reply isn't JSON, as Format asks ({error}). It began: {began}"
        return None, Message(why, model=model, error=str(e), began=began)
    if isinstance(format, dict):
        checks = validator_for(format, default=Draft202012Validator)(format)
        if (error := best_match(checks.iter_errors(value))) is not None:
            return None, Message(
                "{model}'s reply doesn't match the Schema at {where}: {error}. It began: {began}",
                model=model,
                where="/".join(str(p) for p in error.absolute_path) or "its top level",
                error=error.message,
                began=began,
            )
    return value, None


def parsed(text: str, format: Format, model: str) -> Any:
    """The reply's JSON, failing the node when it isn't what was asked for."""
    if not format:
        return None
    value, why = read(text, format, model)
    if why is not None:
        raise Failed(why)
    return value
