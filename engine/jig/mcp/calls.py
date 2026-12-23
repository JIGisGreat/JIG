"""An MCP tool's call (docs/ai/mcp/call-mcp-tool.md): its arguments checked against the tool's
input schema before it's sent, and what it gives back made JIG's values: structured content as
the result, its text, its images kept as image references and its audio as Media, each clip a
file in the cache's `mcp-audio/`, swept as images are once nothing names it."""

from __future__ import annotations

import base64
import binascii
import json
import mimetypes
from collections.abc import Callable
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, best_match
from jsonschema.validators import validator_for
from mcp_types import (
    AudioContent,
    BlobResourceContents,
    CallToolResult,
    EmbeddedResource,
    ImageContent,
    ResourceLink,
    TextContent,
    TextResourceContents,
    Tool,
)

from .. import references
from ..messages import Message

# What the sweep looks for in what's kept, to keep a clip a run or an area still names: its
# file's path ends in it.
AUDIO_PREFIX = "mcp-audio/"


# Audio's types and their files' endings, where Python's `mimetypes` doesn't know them all.
ENDINGS = {
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/ogg": ".ogg",
    "audio/opus": ".opus",
    "audio/flac": ".flac",
    "audio/webm": ".webm",
    "audio/mp4": ".m4a",
    "audio/aac": ".aac",
}


class Clips(references.Kept):
    """Sound in the cache, a file each named by its content: the audio MCP tools gave, and
    Speak Text's speech (`operations/speech.py`)."""

    def put(self, data: bytes, mime_type: str) -> Path:
        mime = mime_type.split(";")[0].strip().lower()
        ext = ENDINGS.get(mime) or mimetypes.guess_extension(mime) or ".audio"
        path = self.folder / f"{references.content_id(data)}{ext}"
        self.write(path, data)
        return path

    def find(self, found: str, also: Any = ()) -> Path | None:
        if not references.ID.fullmatch(found):
            return None
        return next(iter(sorted(self.folder.glob(f"{found}.*"))), None)


def arguments_of(value: Any) -> dict[str, Any] | Message:
    """A call's arguments as an object: an object, JSON text of one, or nothing for none."""
    if value in (None, ""):
        return {}
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return Message("Arguments are an object of the tool's arguments by name, as JSON")
    if not isinstance(value, dict):
        return Message("Arguments are an object of the tool's arguments by name")
    return value


def unfit(tool: Tool, args: dict[str, Any]) -> Message | None:
    """Why arguments don't fit a tool's input schema, the error nearest the cause, or None when
    they do. A schema that isn't one is the server's mistake, left for it to answer."""
    schema = tool.input_schema or {}
    try:
        kind = validator_for(schema, default=Draft202012Validator)
        kind.check_schema(schema)
    except SchemaError:
        return None
    error = best_match(kind(schema).iter_errors(args))
    if error is None:
        return None
    where = "/".join(str(p) for p in error.absolute_path)
    if where:
        return Message(
            "{tool}'s argument {where} doesn't fit: {error}",
            tool=tool.name,
            where=where,
            error=error.message,
        )
    return Message("{tool}'s arguments don't fit: {error}", tool=tool.name, error=error.message)


def _bytes(data: str) -> bytes | None:
    try:
        return base64.b64decode(data, validate=True)
    except (binascii.Error, ValueError):
        return None


class Outcome:
    """What a call gave, as the node's outputs. `keep_image` keeps a picture's bytes, returning
    its reference, and raises ValueError for what isn't one; `clips` keeps audio."""

    def __init__(self, keep_image: Callable[[bytes], str], clips: Clips):
        self.keep_image = keep_image
        self.clips = clips
        self.texts: list[str] = []
        self.images: list[str] = []
        self.audio: list[dict[str, Any]] = []

    def _image(self, data: str, mime_type: str) -> dict[str, Any]:
        raw = _bytes(data)
        if raw is None:
            return {"type": "image", "mime_type": mime_type, "error": "not base64"}
        try:
            ref = self.keep_image(raw)
        except ValueError as e:
            return {"type": "image", "mime_type": mime_type, "error": str(e)}
        self.images.append(ref)
        return {"type": "image", "image": ref, "mime_type": mime_type}

    def _audio(self, data: str, mime_type: str) -> dict[str, Any]:
        raw = _bytes(data)
        if raw is None:
            return {"type": "audio", "mime_type": mime_type, "error": "not base64"}
        recipe = {"source": str(self.clips.put(raw, mime_type)), "steps": []}
        self.audio.append(recipe)
        return {"type": "audio", "media": recipe, "mime_type": mime_type}

    def _resource(self, r: TextResourceContents | BlobResourceContents) -> dict[str, Any]:
        mime = r.mime_type or ""
        if isinstance(r, TextResourceContents):
            self.texts.append(r.text)
            return {"type": "resource", "uri": r.uri, "mime_type": mime, "text": r.text}
        if mime.startswith("image/"):
            return {**self._image(r.blob, mime), "uri": r.uri}
        if mime.startswith("audio/"):
            return {**self._audio(r.blob, mime), "uri": r.uri}
        size = len(_bytes(r.blob) or b"")
        return {"type": "resource", "uri": r.uri, "mime_type": mime, "size": size}

    def item(self, c: Any) -> dict[str, Any]:
        if isinstance(c, TextContent):
            self.texts.append(c.text)
            return {"type": "text", "text": c.text}
        if isinstance(c, ImageContent):
            return self._image(c.data, c.mime_type)
        if isinstance(c, AudioContent):
            return self._audio(c.data, c.mime_type)
        if isinstance(c, EmbeddedResource):
            return self._resource(c.resource)
        if isinstance(c, ResourceLink):
            out = {"type": "resource_link", "uri": c.uri, "name": c.name}
            return out | {k: v for k in ("title", "description") if (v := getattr(c, k))}
        return {"type": str(getattr(c, "type", "unknown"))}

    def outputs(self, result: CallToolResult) -> dict[str, Any]:
        """Result (the structured content, else every item of the content), Text, Images and
        Audio (one clip's Media, several joined end to end, or None)."""
        items = [self.item(c) for c in result.content]
        structured = result.structured_content
        audio: Any = None
        if len(self.audio) == 1:
            audio = self.audio[0]
        elif self.audio:
            audio = list(self.audio)
        return {
            "result": structured if structured is not None else items,
            "text": "\n\n".join(self.texts),
            "images": list(self.images),
            "audio": audio,
        }


def failure(result: CallToolResult) -> str:
    """What a tool said went wrong, from its text."""
    said = [c.text for c in result.content if isinstance(c, TextContent) and c.text.strip()]
    return "\n".join(said) or "it gave no reason"
