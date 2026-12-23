"""A chat's turns: a message sent to its agent, and the reply saved (docs/ai/agents/chats.md)."""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections.abc import AsyncIterator
from typing import Any

from .. import agents
from ..compiler import errors_in
from ..messages import Message
from ..runs import INTERACTIVE, Run
from .attachments import with_files
from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    Unavailable,
    _title,
    user,
)
from .turn_events import (
    _heard,
    _quiet,
    _reply_node,
    _reply_text,
    _steps,
    _thinking,
    _written,
    kept_error,
)


class TurnOps(OperationsBase):
    # ── Turns (docs/ai/agents/chats.md) ───────────────────────────────────────

    def _history(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """A chat's messages as a conversation for the agent: what was said and the tool calls,
        without replies that failed, each with its id (docs/ai/context.md#history-as-a-graph),
        and its summaries where they're placed (docs/ai/context.md#summaries)."""
        out = []
        for m in messages:
            if m.get("status") in ("failed", "cancelled") and not m.get("content"):
                continue
            entry: dict[str, Any] = {
                "id": m["id"],
                "role": m["role"],
                "content": m.get("content", ""),
            }
            if m.get("tool_calls"):
                entry["tool_calls"] = m["tool_calls"]
            for k in ("tool_name", "images", "summary"):
                if m.get(k):
                    entry[k] = m[k]
            entry["content"] = with_files(entry["content"], m.get("files"))
            # The widgets it showed, named, so the agent knows what the user saw.
            shown = [f"[Widget: {self.widget_name(w)}]" for w in m.get("widgets") or []]
            if shown:
                entry["content"] = "\n\n".join([entry["content"], *shown]).strip()
            out.append(entry)
        return out

    async def send_message(
        self,
        chat_id: str,
        text: str,
        edit: str | None = None,
        cause: Cause | None = None,
        images: list[str] | None = None,
        answer: dict[str, Any] | None = None,
        files: list[str] | None = None,
    ) -> dict[str, Any]:
        """Send a message in a chat, with its pictures (image references) and the files attached
        to it (`attached_files`): it's saved, and a turn runs the agent's behaviour with it and the
        history, through the queue (docs/ai/agents/chats.md). With `edit`, it's a new version of
        that message, on a branch of its own beside the old one (docs/ai/context.md#branches);
        with `answer`, it answers a widget (`answer_chat_widget`). Returns the run, the node whose
        text is the reply, and the message."""
        pictures = [p.strip() for p in images or [] if p and p.strip()]
        attached = self.attached_files(files, cause)
        if not text.strip() and not pictures and not attached:
            raise Invalid("say something first")
        async with self._turn_held(chat_id) as chat:
            cid = chat["id"]
            a, wf, values = self._chat_behaviour(chat, bool(pictures))
            kept = self.chat_images(cid)
            pictures = [await self.image_reference(p, kept, cause=cause) for p in pictures]
            with self._db():
                if edit:
                    old = await self.chats.message(cid, edit)
                    if old is None:
                        raise NotFound("that message isn't in this chat")
                    await self.chats.fork(cid, old["seq"], old["branch"])
                before = await self.chats.messages(cid, 5000)
                said = {"role": "user", "content": text, "images": pictures}
                if attached:
                    said["files"] = attached
                if answer:
                    said["answer"] = answer
                elif cause is None or cause.get("kind") == "user":
                    said["typed"] = True  # the user's own words: untrusted_places.py
                (msg,) = await self.chats.append(cid, [said])
                if not chat["title"]:
                    named = (
                        text if text.strip() else ", ".join(p.rsplit("/", 1)[-1] for p in attached)
                    )
                    chat = await self.chats.update(cid, {"title": _title(named)})
            self.keep_chat_images(cid, pictures)
            return await self._start_turn(chat, a, wf, values, msg, before, cause)

    async def regenerate_reply(self, chat_id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Run the last turn again: the reply to the last message the user sent is answered
        anew, on a branch of its own beside the old one (docs/ai/context.md#branches)."""
        async with self._turn_held(chat_id) as chat:
            with self._db():
                messages = await self.chats.messages(chat["id"], 5000)
            said = [i for i, m in enumerate(messages) if m["role"] == "user" and "summary" not in m]
            if not said:
                raise Invalid("there's nothing to answer yet")
            last = messages[said[-1]]
            a, wf, values = self._chat_behaviour(chat, bool(last.get("images")))
            with self._db():
                await self.chats.fork(chat["id"], last["seq"] + 1)
            return await self._start_turn(chat, a, wf, values, last, messages[: said[-1]], cause)

    @contextlib.asynccontextmanager
    async def _turn_held(self, chat_id: str) -> AsyncIterator[dict[str, Any]]:
        """A chat that has no turn running, its place held for the turn about to start, so a
        second Send or Regenerate meanwhile is refused. The place is let go if no turn starts
        (an error, or the request cancelled); `_start_turn` puts the turn in it."""
        with self._db():
            chat = await self.chats.get(chat_id)
        if chat is None:
            raise NotFound("no chat {chat_id}", chat_id=repr(chat_id))
        cid = chat["id"]
        if cid in self.turns:
            raise Invalid("a reply is still running: wait for it, or stop it first")
        held: dict[str, Any] = {"run": None, "reply_node": None, "message": None}
        self.turns[cid] = held
        try:
            yield chat
        finally:
            if self.turns.get(cid) is held:
                del self.turns[cid]

    def _chat_behaviour(self, chat: dict[str, Any], pictures: bool) -> tuple[Any, Any, Any]:
        """A chat's agent, and its behaviour with the values its Agent Input gives, checked to
        take pictures when the message has some."""
        a = self.agents.get(chat["agent"]) if chat["agent"] else None
        if a is None:
            raise Invalid("this chat's agent is missing: pick another in the sidebar")
        wf, values = self.agent_inputs(a)
        if pictures and not _takes_images(wf):
            raise Invalid(
                "“{name}” doesn't take pictures: link its Agent Input's Images to its Agent node, "
                "or send the message without them",
                name=wf.name,
            )
        return a, wf, values

    async def _start_turn(
        self,
        chat: dict[str, Any],
        a: Any,
        wf: Any,
        values: dict[str, Any],
        msg: dict[str, Any],
        before: list[dict[str, Any]],
        cause: Cause | None,
    ) -> dict[str, Any]:
        """Run the behaviour for the user's message `msg`, after the messages `before` it."""
        cid = chat["id"]
        inputs = {
            **values,
            "agent_message": with_files(msg["content"], msg.get("files")),
            "agent_images": msg.get("images") or [],
            "agent_history": self._history(before),
            "agent_chat": cid,
            "agent_temporary": chat["temporary"],
        }
        source = {
            "kind": "chat",
            "id": cid,
            "title": chat["title"] or "New chat",
            "agent": {"key": a.key, "name": a.name},
        }
        run, issues = self.start_run(
            wf,
            inputs,
            source=source,
            klass=INTERACTIVE,
            place={"project": chat.get("project")},
            window=self._window_of(cause or user()),
        )
        if run is None:
            errors = errors_in(issues)
            why = Message("“{name}” can't run: {errors}", name=wf.name, errors=errors)
            with self._db():
                await self.chats.append(
                    cid,
                    [
                        {
                            "role": "assistant",
                            "content": "",
                            "status": "failed",
                            "error": str(why),
                            "error_said": why.said(),
                        }
                    ],
                )
            self._chat_changed(cid, "replied", cause)
            raise Invalid("“{name}” can't run: {errors}", name=wf.name, errors=errors)
        reply_node, quiet = _reply_node(run.plan), _quiet(run.plan)
        self.turns[cid] = {
            "run": run.id,
            "reply_node": reply_node,
            "quiet": quiet,
            "message": msg["id"],
        }
        run.on_done.append(lambda r: self._later(self._turn_done(cid, r)))
        self._chat_changed(cid, "message", cause, run=run.id)
        return {
            "run": run.id,
            "reply_node": reply_node,
            "quiet": quiet,
            "message": msg,
            "chat": chat,
        }

    def stop_chat(self, chat_id: str, cause: Cause | None = None) -> bool:
        """Stop the turn running in a chat."""
        turn = self.turns.get(str(chat_id).removeprefix("chat:"))
        return bool(turn and self.runs and self.runs.cancel(turn["run"]))

    def _later(self, coro: Any) -> None:
        task = asyncio.get_running_loop().create_task(coro)
        self.background.add(task)
        task.add_done_callback(self.background.discard)

    async def settled(self) -> None:
        """Wait for work finishing after runs (saving chat replies)."""
        while self.background:
            await asyncio.gather(*list(self.background), return_exceptions=True)

    async def _turn_done(self, cid: str, run: Run) -> None:
        """Save a finished turn's reply (`_save_turn`), the chat's place held till it's saved, so a
        message sent meanwhile is refused rather than answered without the reply. Let go and
        announced even when the save fails, so the editor takes messages again."""
        turn = self.turns.get(cid)
        try:
            await self._save_turn(cid, run, turn or {})
        finally:
            if turn is not None and self.turns.get(cid) is turn:
                del self.turns[cid]
            self._chat_changed(cid, "replied", None, run=run.id)

    async def _save_turn(self, cid: str, run: Run, turn: dict[str, Any]) -> None:
        """Save a finished turn's reply: the replies and tool results in the Agent Output's
        History that have no id, which the turn added, the last one being the reply, with what
        happened on the way (docs/ai/context.md#history-as-a-graph), and the summaries in it that
        have no id (docs/ai/context.md#summaries), then embedded for search. A turn that failed
        or was stopped keeps what was written so far, and why."""
        events = _heard(run.events, turn.get("quiet") or [])
        steps = _steps(events)
        thinking = _thinking(events)
        written = _written(events, turn.get("reply_node"))
        activity = {
            "duration_ms": run.duration_ms,
            "steps": steps,
            **({"thinking": True} if thinking else {}),
        }
        base: dict[str, Any] = {"run": run.id, "activity": activity}
        summaries: list[dict[str, Any]] = []
        if thinking:
            base["thinking"] = thinking
        if written:
            base["written"] = written
        if turn.get("widgets"):
            base["widgets"] = turn["widgets"]
        if run.status == "succeeded":
            outputs = run.outputs or {}
            reply = outputs.get("agent_reply")
            reply = reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)
            after = outputs.get("agent_history")
            added = [
                {
                    k: v
                    for k, v in m.items()
                    if k in ("role", "content", "tool_calls", "tool_name", "images")
                }
                for m in (after if isinstance(after, list) else [])
                if isinstance(m, dict)
                and not m.get("id")
                and m.get("role") in ("assistant", "tool")
            ]
            summaries = [
                m
                for m in (after if isinstance(after, list) else [])
                if isinstance(m, dict) and not m.get("id") and isinstance(m.get("summary"), dict)
            ]
            own = agents.own_outputs(run.outputs, run.output_sockets)
            done = {**base, "content": reply, "status": "done", **({"outputs": own} if own else {})}
            if added and added[-1]["role"] == "assistant":
                added[-1] = {**added[-1], **done}
            else:
                added.append({"role": "assistant", **done})
        else:
            partial = _reply_text(run.events, turn.get("reply_node"))
            error = (run.error or {}) if run.status == "failed" else {}
            added = [
                {
                    "role": "assistant",
                    "content": partial,
                    **base,
                    "status": run.status,
                    **kept_error(error),
                }
            ]
        try:
            with self._db():
                saved = await self.chats.append(cid, added)
                for s in summaries:
                    covers = s["summary"].get("covers")
                    covers = [str(c) for c in covers] if isinstance(covers, list) else []
                    kept = await self.chats.summarize(cid, str(s.get("content") or ""), covers)
                    if kept is not None:
                        saved.append({"id": f"summary:{kept['id']}"})
        except (NotFound, Unavailable, Invalid):
            pass  # the chat was deleted meanwhile, or the database went away
        else:
            # The Media and images its tools gave, kept as long as the chat.
            said = [json.dumps(added, default=str)]
            self.keep_chat_media(cid, said)
            self.keep_chat_images(cid, said)
            # What was said and summarized, embedded for search
            # (docs/ai/context.md#search-by-meaning).
            self.embed_soon([turn.get("message", ""), *(m["id"] for m in saved)])


def _takes_images(wf: Any) -> bool:
    """Whether a behaviour uses the pictures it's given: Agent Input's Images linked anywhere in
    it or the groups it uses."""
    return any(lk.from_[1] == "agent_images" for g in wf.groups.values() for lk in g.links)
