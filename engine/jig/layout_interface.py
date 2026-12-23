"""A widget's interface (docs/editors/layout-editor/interface-and-bindings.md#its-interface), as a
group's inputs and outputs are: its **parameters**, set per placement; its **outputs**, values it
gives, each bound to what it gives as a property is; and its **events**, that something happened in
it (a control's event, a data source's run finished). A dashboard wires them to other placements
(docs/editors/dashboard/apps.md). Also the ids every part of a layout has."""

from __future__ import annotations

import re
import uuid
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    field_validator,
    model_serializer,
    model_validator,
)

from .bindings import Binding
from .messages import Wrong
from .storage import ID_PATTERN

# A component type, a socket type: an identifier the editor knows.
NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


def short_id() -> str:
    return uuid.uuid4().hex[:8]


def check_id(v: str) -> str:
    if not ID_PATTERN.fullmatch(v):
        raise ValueError(f"invalid id {v!r}")
    return v


# The id of a parameter, an output, an event, a data source or a component: unique within its
# layout, among its own kind.
ItemId = Annotated[str, AfterValidator(check_id)]


def _socket_type(v: str) -> str:
    if not NAME_PATTERN.match(v):
        raise ValueError(f"invalid socket type {v!r}")
    return v


# How many fields a List parameter's items may have, and how long a field's name may be.
MAX_FIELDS = 12
MAX_FIELD_NAME = 40


def _plain(text: str) -> str:
    """A name as fields and parameters are matched by it: case, spaces, `_` and `-` aside."""
    return "".join(c for c in text.lower() if c not in " _-")


class ListField(BaseModel):
    """A field of a List parameter's items
    (docs/editors/layout-editor/interface-and-bindings.md#list-parameters): its name, which an
    item's value is kept under and a component reads it by, and what it holds, which says how it's
    edited: text, a link (a web address or a page of the site), a picture or an icon, as a
    component's properties of those kinds are."""

    name: str
    kind: Literal["text", "link", "picture", "icon"] = "text"

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        text = " ".join(v.split())
        if not text:
            raise ValueError("a field has a name")
        if len(text) > MAX_FIELD_NAME:
            raise ValueError(f"a field's name is {MAX_FIELD_NAME} characters at most")
        return text


class Parameter(BaseModel):
    """One of the widget's parameters, like a group's input: typed with a socket type, set per
    placement on a dashboard. A List's `fields` name its items' fields; with none, each item is
    text. Left out of the file when there are none."""

    id: ItemId = Field(default_factory=short_id)
    name: str = "Parameter"
    type: str = "string"
    default: Any = None
    description: str = ""
    fields: list[ListField] = Field(default_factory=list)

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        return _socket_type(v)

    @model_validator(mode="after")
    def _fields(self) -> Parameter:
        if self.type != "list":
            self.fields = []
        if len(self.fields) > MAX_FIELDS:
            raise Wrong("a list's items have {n} fields at most", n=MAX_FIELDS)
        seen: set[str] = set()
        for f in self.fields:
            if _plain(f.name) in seen:
                raise Wrong("a list's items have one field named {name}", name=repr(f.name))
            seen.add(_plain(f.name))
        return self

    @model_serializer(mode="wrap")
    def _dump(self, handler: Any) -> dict[str, Any]:
        out = handler(self)
        if not self.fields:
            out.pop("fields", None)
        return out


class Output(BaseModel):
    """A value the widget gives, like a group's output: typed with a socket type, and bound to
    what it gives (a control's value, a data source's output, a parameter). Unbound, it gives
    nothing."""

    id: ItemId = Field(default_factory=short_id)
    name: str = "Output"
    type: str = "string"
    description: str = ""
    value: Binding | None = None

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        return _socket_type(v)


class Event(BaseModel):
    """That something happened in the widget: a control's event (`component`, `event`, one of
    its descriptor's events) or a data source's run finishing (`source`). Unset, when what it
    named was removed, it never happens, but what's wired to it stays."""

    id: ItemId = Field(default_factory=short_id)
    name: str = "Event"
    description: str = ""
    component: str | None = None
    event: str | None = None
    source: str | None = None

    @model_validator(mode="after")
    def _one(self) -> Event:
        if (self.component is None) != (self.event is None):
            raise Wrong("a control's event names the control and its event")
        if self.component is not None and self.source is not None:
            raise Wrong("an event is a control's or a data source's, not both")
        return self
