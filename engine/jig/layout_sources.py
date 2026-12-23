"""A layout's data sources (docs/editors/layout-editor/layout-document.md): what each runs, a
saved workflow or one node, with its inputs' bindings and when it runs by itself."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import (
    BaseModel,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

from .bindings import Binding
from .layout_interface import ItemId, short_id
from .messages import Wrong

# The shortest a data source's timer may be, as a workflow form's (dashboards.MIN_EVERY).
MIN_EVERY = 10


class DataSource(BaseModel):
    """A workflow the widget runs (a workflow key, `lib:<workflow>:<group>`), or a node (`node`,
    its type's id, run as a workflow of that one node,
    docs/editors/layout-editor/layout-document.md#a-node-as-a-data-source), with a binding for each
    input it sets, and when it runs by itself, as a workflow form's: only when asked (Refresh, or a
    control's action), when the widget is shown, or on a timer while it's shown."""

    id: ItemId = Field(default_factory=short_id)
    name: str = "Data"
    workflow: str = ""
    node: str = ""
    inputs: dict[str, Binding] = Field(default_factory=dict)
    # A new one runs only when asked, as a workflow does, until the user says otherwise.
    update: Literal["manual", "load", "timer"] = "manual"
    every: int = Field(default=300, ge=MIN_EVERY)

    @model_validator(mode="after")
    def _one(self) -> DataSource:
        if self.workflow and self.node:
            raise Wrong("data source {id} runs a workflow or a node, not both", id=repr(self.id))
        return self

    @model_serializer(mode="wrap")
    def _kept(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        # A node only when it runs one, so a workflow's source reads as it always has.
        out = handler(self)
        if not out.get("node"):
            out.pop("node", None)
        return out

    @property
    def chosen(self) -> bool:
        """Whether it has something to run: a workflow or a node."""
        return bool(self.workflow or self.node)
