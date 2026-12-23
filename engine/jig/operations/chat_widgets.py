"""Widgets in a chat's messages (docs/editors/chat/widgets.md): a saved widget by its key, or one
an agent made for the chat, a layout document kept in the message record."""

from __future__ import annotations

import json
from typing import Any

from .. import layouts
from ..layout_interface import short_id
from .base import Cause, Invalid, NotFound, OperationsBase

# The most widgets one message shows.
MOST = 10
# The most characters an answer's controls' values take, as JSON.
MOST_ANSWER = 100_000
# What a chat-only widget doesn't keep: it's no file of the user's, no asset and in no project
# (its sources run in the chat's).
NOT_KEPT = ("format", "key", "asset", "catalogue", "project")


class ChatWidgetOps(OperationsBase):
    # ── Widgets in chats (docs/editors/chat/widgets.md) ───────────────────────

    def widget_name(self, item: dict[str, Any]) -> str:
        """A message's widget as a model or a reader is told of it: its name, a saved one's as
        it's saved now, or its key once it's gone."""
        doc = item.get("layout")
        if isinstance(doc, dict):
            return str(doc.get("name") or "Widget")
        saved = self.layouts.get(item["widget"]) if item.get("widget") else None
        return saved.name if saved else str(item.get("widget") or "")

    def chat_widget(
        self,
        widget: str = "",
        layout: dict[str, Any] | None = None,
        params: Any = None,
        agent: str | None = None,
    ) -> dict[str, Any]:
        """A widget as a message keeps it: `widget`, a saved widget's key, or `layout`, a layout
        document checked as Create Layout checks one; with its parameters' values by id (`params`,
        each named by its id or its name) and an id of its own in the message. One an agent
        shows names it (`agent`): what a layout it made runs, or a saved one it gave parameters,
        is what the agent could (`run_chat_widget_source`)."""
        widget = (widget or "").strip()
        if bool(widget) == bool(layout):
            raise Invalid("a widget in a chat is a saved widget or a layout, one of them")
        if widget:
            w = self.layouts.get(widget)
            if w is None:
                raise NotFound("no widget {ref}", ref=repr(widget))
            out: dict[str, Any] = {"widget": w.key}
        else:
            if not isinstance(layout, dict):
                raise Invalid("a layout is a layout document, as Get Layout gives one")
            w = self._layout_model({k: v for k, v in layout.items() if k not in NOT_KEPT})
            for _, key in w.holds():
                if self.layouts.get(key) is None:
                    raise NotFound("“{name}” shows a widget that's missing", name=w.name)
            out = {"layout": w.model_dump(mode="json")}
        if agent:
            out["agent"] = agent
        if w.type != "widget":
            raise Invalid("“{name}” isn't a widget", name=w.name)
        return {"id": short_id(), **out, "params": self._widget_params(w, params)}

    @staticmethod
    def _widget_params(w: layouts.Layout, params: Any) -> dict[str, Any]:
        if params in (None, "", {}):
            return {}
        if not isinstance(params, dict):
            raise Invalid("a widget's parameters are an object, each value by its name or id")
        by = {p.id: p.id for p in w.parameters} | {p.name: p.id for p in w.parameters}
        out: dict[str, Any] = {}
        for k, v in params.items():
            if k not in by:
                raise Invalid("“{name}” has no parameter {param}", name=w.name, param=repr(k))
            out[by[k]] = v
        return out

    async def show_widget_in_chat(
        self,
        chat_id: str,
        widget: str = "",
        layout: dict[str, Any] | None = None,
        params: Any = None,
        turn: bool = False,
        agent: str | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Show a widget in a chat (`chat_widget`'s, `agent` the one that made it). With `turn`,
        from the chat's own turn running, it joins the reply as it's saved; otherwise it's an
        agent's message of its own. Returns the chat, the widget's id and the message's, none
        while it waits for the reply."""
        cid = str(chat_id or "").strip().removeprefix("chat:")
        item = self.chat_widget(widget, layout, params, agent)
        running = self.turns.get(cid)
        if turn and running is not None:
            waiting = running.setdefault("widgets", [])
            if len(waiting) >= MOST:
                raise Invalid("a message shows {n} widgets at most", n=MOST)
            waiting.append(item)
            return {"chat": cid, "widget": item["id"], "message": None}
        with self._db():
            (m,) = await self.chats.append(cid, [{"role": "assistant", "widgets": [item]}])
        self._done(f"Showed the widget “{self.widget_name(item)}” in a chat", cause)
        self._chat_changed(cid, "message", cause)
        return {"chat": cid, "widget": item["id"], "message": m["id"]}

    async def run_chat_widget_source(
        self,
        chat_id: str,
        message_id: str,
        widget_id: str,
        source: str,
        inputs: dict[str, Any] | None = None,
        manual: bool = True,
        secret: list[str] | None = None,
        path: list[str] | None = None,
        asked: bool = False,
    ) -> dict[str, Any]:
        """Run a data source of a widget a chat's message shows, with the inputs its bindings
        give: only what the saved message names, a saved widget as it's saved now. It runs in the
        chat's project (a saved widget in its own, if it has one), and the queue and the log name
        the chat. `path`, `secret` and `manual` as a dashboard's placement has them
        (`run_placement`). A layout an agent made, or a saved widget it gave parameters, runs only
        what the agent could run as its tool unasked (`runs_unasked`), by itself or pressed,
        as the agent wrote what a press runs; anything else waits for the user's Run, which
        names the workflow (`asked`). Returns the run's id, or None and the workflow it `waits`
        to run."""
        chat, m, item, w = await self._shown_widget(chat_id, message_id, widget_id)
        cid = chat["id"]
        where = {
            "kind": "chat",
            "id": cid,
            "title": chat["title"] or "New chat",
            "message": m["id"],
            "widget": widget_id,
            "name": w.name,
        }
        w = self.nested_layout(w, path or [])
        s = w.source(source)
        agent = item.get("agent")
        # The agent's rule: a layout it made, or a saved one it gave parameters.
        ruled = agent and (item.get("layout") or item.get("params"))
        # A node source waits too: the agent's tools are workflows and nodes it was given, not
        # what a widget it made names.
        if s and ruled and not asked and (s.node or not self.runs_unasked(agent, cid, s.workflow)):
            return {"run": None, "waits": self._waits_for(s.workflow or f"node:{s.node}")}
        if s and ruled:  # a place it sends to that the agent hasn't asks (untrusted_places.py)
            where["ruled"] = {"agent": agent, "workflow": s.workflow or "", "node": s.node or ""}
        run = self._run_source(w, source, inputs or {}, manual, where, secret, chat["project"])
        return {"run": run}

    async def _shown_widget(
        self, chat_id: str, message_id: str, widget_id: str
    ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], layouts.Layout]:
        """A widget a chat's message shows: the chat, the message, its item there and the
        widget, a saved one as it's saved now."""
        cid = str(chat_id or "").strip().removeprefix("chat:")
        with self._db():
            chat = await self.chats.get(cid)
            if chat is None:
                raise NotFound("no chat {chat_id}", chat_id=repr(chat_id))
            m = await self.chats.message(cid, message_id)
        if m is None:
            raise NotFound("the chat has no message {message}", message=repr(message_id))
        item = next((x for x in m.get("widgets") or [] if x.get("id") == widget_id), None)
        if item is None:
            raise NotFound("the message shows no widget {widget}", widget=repr(widget_id))
        if item.get("widget"):
            w = self._layout(item["widget"])
            if w.type != "widget":
                raise Invalid("“{name}” isn't a widget", name=w.name)
        else:
            w = self._layout_model(item.get("layout") or {})
        return chat, m, item, w

    async def answer_chat_widget(
        self,
        chat_id: str,
        message_id: str,
        widget_id: str,
        event: str,
        values: Any = None,
        controls: Any = None,
        edit: str | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """The user's answer to a widget a chat's message shows
        (docs/editors/chat/widgets.md#answering): one of its events happened, so its outputs' values
        (`values`, by output id) are sent as the user's next message, the widget's name and the
        event's over them as JSON by the outputs' names, and the agent replies (`send_message`). The
        message keeps its controls' values (`controls`, by scope: "" its own, else the path to a
        widget it shows) so the widget shows what was sent; `edit`, an earlier answer, sends this as
        a new version of it. Returns what `send_message` does."""
        chat, m, _, w = await self._shown_widget(chat_id, message_id, widget_id)
        e = next((x for x in w.events if x.id == event), None)
        if e is None:
            raise Invalid("“{name}” has no event {event}", name=w.name, event=repr(event))
        given = values if isinstance(values, dict) else {}
        named = {o.name: given[o.id] for o in w.outputs if o.id in given}
        if not isinstance(controls, dict):
            controls = {}
        answer = {"message": m["id"], "widget": widget_id, "event": e.id, "controls": controls}
        if len(json.dumps(answer, ensure_ascii=False)) > MOST_ANSWER:
            raise Invalid("the widget's answer is too long to send")
        text = f"[Widget: {w.name}, {e.name}]"
        if named:
            text += "\n" + json.dumps(named, ensure_ascii=False)
        return await self.send_message(chat["id"], text, edit, cause, answer=answer)

    async def keep_chat_widget(
        self, chat_id: str, message_id: str, widget_id: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Keep a widget an agent made for a chat as a layout of the user's
        (docs/editors/chat/widgets.md#keeping-one), made as Create Layout makes one, in the chat's
        project. The message names its key (`kept`) beside its own copy, which it still shows,
        so the chat stays as the agent made it. One kept already, and still there, is given
        again. Returns the layout, as Get Layout does, and whether this `made` it."""
        chat, m, item, w = await self._shown_widget(chat_id, message_id, widget_id)
        if item.get("widget"):
            raise Invalid("“{name}” is a saved widget already", name=w.name)
        had = self.layouts.get(item["kept"]) if item.get("kept") else None
        if had is not None:
            return {**self.layout_info(had), "made": False}
        data = {k: v for k, v in (item.get("layout") or {}).items() if k not in NOT_KEPT}
        data.pop("id", None)
        done = self.create_layout({**data, "project": chat["project"]}, cause)
        widgets = [
            {**x, "kept": done["key"]} if x.get("id") == widget_id else x for x in m["widgets"]
        ]
        with self._db():
            await self.chats.set_widgets(chat["id"], m["id"], widgets)
        self._chat_changed(chat["id"], "message", cause)
        return {**done, "made": True}

    def _waits_for(self, workflow: str) -> str:
        """What a source runs, as the user knows it: its workflow's or node's name, else its
        key."""
        return self.source_target(workflow).get("name") or workflow
