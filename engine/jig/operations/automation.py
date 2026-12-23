"""Automations (docs/automation/automations.md)."""

from __future__ import annotations

import difflib
import time
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from .. import agents, automations
from ..automations import Automation
from ..messages import Message, Value, said_of, sent
from ..names import named
from ..runs import BACKGROUND, INTERACTIVE, Run
from .base import Cause, Invalid, NotFound, OperationsBase, describe, user

# The most runs one automation may start in a minute, before it's paused
# (docs/automation/automations.md#runs).
MOST_RUNS_PER_MINUTE = 30


def _runs_something(a: Automation) -> bool:
    """Whether it has a workflow or an agent chosen to run."""
    return bool(a.run.workflow or a.run.agent)


class AutomationOps(OperationsBase):
    # ── Automations (docs/automation/automations.md) ──────────────────────────

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        # When each automation started its runs in the last minute, Run Now's too (`_too_busy`).
        self._fired: dict[str, list[float]] = {}

    def _automation(self, auto_id: str) -> Automation:
        a = self.automations.get(auto_id.strip())
        if a is None:
            why = self.automations.broken.get(auto_id.strip())
            if why:
                raise NotFound(
                    "automation {auto_id} can't be read: {why}", auto_id=repr(auto_id), why=why
                )
            raise NotFound("no automation {auto_id}", auto_id=repr(auto_id))
        return a

    def automation_info(self, a: Automation) -> dict[str, Any]:
        """An automation as the editor shows it: the document, its triggers in words with their
        coming run times, what it runs, and its recent runs."""
        now = datetime.now(UTC)
        triggers = []
        soonest: float | None = None
        names = {c.id: c.name for c in self.calendars.items.values()}
        names |= {m.id: m.name for m in self._mail_accounts()}
        names |= {s.id: s.name for s in self.sites.list()}
        for t in a.triggers:
            words = automations.describe(t, names)
            info: dict[str, Any] = {**t.dump(), "text": str(words), "said": words.said()}
            if t.kind == "schedule":
                due = self.automations.next_due(a.id, t.id)
                info["next"] = due
                # A disabled automation won't run, so it has no next runs to list.
                info["upcoming"] = (
                    [d.timestamp() for d in automations.upcoming(t, now)] if a.enabled else []
                )
                if a.enabled and due is not None and (soonest is None or due < soonest):
                    soonest = due
            triggers.append(info)
        target = (
            self.agent_target_info(a.run)
            if a.run.agent is not None
            else self.target_info(a.run.workflow)
            if a.run.workflow
            else None
        )
        history = self.automations.history(a.id)
        return {
            **a.dump(),
            "triggers": triggers,
            "summary": automations.sentence(summary := automations.summary(a, names)),
            "summary_said": sent(summary),
            "target": target,
            "next": soonest,
            "last": history[0] if history else None,
            "history": history,
        }

    def list_automations(self) -> dict[str, Any]:
        """Every automation, by name, and the files that couldn't be read."""
        items = sorted(self.automations.items.values(), key=lambda a: a.name.lower())
        return {
            "automations": [self.automation_info(a) for a in items],
            "broken": [
                {"id": k, "error": str(v), "error_said": said_of(v)}
                for k, v in self.automations.broken.items()
            ],
            "timezone": automations.system_timezone(),
            "events": automations.EVENT_FIELDS,
        }

    def get_automation(self, auto_id: str) -> dict[str, Any]:
        return self.automation_info(self._automation(auto_id))

    def _validate_automation(self, data: dict[str, Any]) -> Automation:
        try:
            return Automation.model_validate(data)
        except ValidationError as e:
            raise Invalid(automations.validation_message(e)) from e

    def _check_target(
        self, target: automations.Target | None, before: automations.Target | None = None
    ) -> None:
        """Refuse a workflow or agent that doesn't exist as an automation's or a task's target is
        set, with the nearest key when one is close: saved, it would only fail when it ran (a
        model gave Create Automation `lib:default_summarize:root`). One that went missing since,
        kept by a change of something else or brought back by undo, is left as it is."""
        if target is None:
            return
        if target.agent is not None:
            key, keys = target.agent, [a.key for a, _ in self.agents.list()]
            if not key or (before is not None and before.agent == key) or key in keys:
                return
            what = "agent"
        else:
            key = target.workflow or ""
            if not key or (before is not None and before.workflow == key):
                return
            try:
                self.runnable(key)
                return
            except (NotFound, Invalid):
                keys = [a["key"] for a in self.library.assets()]
            what = "workflow"
        close = difflib.get_close_matches(key, keys, 1, 0.6)
        hint = f" Did you mean {close[0]!r}?" if close else ""
        raise Invalid(
            "there's no {what} {key} to run, so nothing was saved.{hint}",
            what=what,
            key=repr(key),
            hint=hint,
        )

    def _stop_runs_of(self, auto_id: str) -> None:
        """Stop the runs of an automation that are queued or running."""
        assert self.runs is not None
        for r in list(self.runs.runs.values()):
            if not r.finished and (r.source.get("kind"), r.source.get("id")) == (
                "automation",
                auto_id,
            ):
                self.cancel_run(r.id)

    def _started_by_itself(self, cause: Cause | None, kind: str, ident: str) -> bool:
        """Whether the run `cause` names, or one that started it or started that one, is a run
        of this automation (`kind` "automation") or task (`kind` "task")."""
        if self.runs is None or not cause:
            return False
        return any(
            (r.source.get("kind"), r.source.get("id")) == (kind, ident)
            for r in self.runs.ancestry(cause.get("run"))
        )

    def _run_via(self, cause: Cause | None, kind: str, ident: str, name: str) -> dict[str, Any]:
        """A source's `via`, the run that asked for this one, refusing a start that comes back
        to its own automation or task through a chain of runs."""
        if self._started_by_itself(cause, kind, ident):
            raise Invalid("“{name}” would start a run of itself", name=name)
        return {"via": cause["run"]} if cause and cause.get("run") else {}

    def _too_busy(self, a: Automation, cause: Cause | None) -> Value | None:
        """Count a start of `a`; when it's the one past `MOST_RUNS_PER_MINUTE` in the last minute,
        pause the automation (disabled, its queued and running runs stopped) and say why in Info
        and its history: a loop between automations, or mail answering mail, would otherwise run
        for ever (QA-33, QA-98)."""
        now = self.automations.clock()
        fired = self._fired.setdefault(a.id, [])
        fired[:] = [t for t in fired if now - t < 60]
        if len(fired) < MOST_RUNS_PER_MINUTE:
            fired.append(now)
            return None
        fired.clear()
        why = Message(
            "“{name}” was paused: it started more than {n} runs in a minute, which looks like "
            "a loop. Turn it on again once it's fixed.",
            name=a.name,
            n=MOST_RUNS_PER_MINUTE,
        )
        where = {"automation": {"id": a.id, "name": a.name}}
        # Run Now's caller is answered with why, and says so itself: one toast, not two.
        self.log.error(str(why), **where, notify=cause is None)
        self.automations.record(
            a.id,
            {
                "at": now,
                "status": "failed",
                "trigger": "paused",
                "error": str(why),
                "error_said": why.said(),
            },
        )
        paused = a.model_copy(update={"enabled": False, "awaiting_run": False})
        self._automation_saved(paused, f"Paused the automation “{a.name}”: a loop", {"kind": "jig"})
        return why

    def _automation_saved(self, a: Automation, message: str, cause: Cause | None) -> dict:
        was = self.automations.get(a.id)
        if not a.enabled and was is not None and was.enabled:
            self._stop_runs_of(a.id)  # turning it off stops what it has running
        self.automations.put(a)
        self._done(message, cause, automation={"id": a.id, "name": a.name})
        self._changed("automations", id=a.id, action="saved", by=describe(cause or user()))
        return self.automation_info(a)

    def create_automation(self, data: dict[str, Any], cause: Cause | None = None) -> dict:
        """A new automation from a document (docs/automation/automations.md#shape). An `id` that's
        taken is refused; without one, it gets a new one."""
        data = named(dict(data))
        if data.get("id") and self.automations.get(str(data["id"])):
            raise Invalid("there's already an automation {id}", id=repr(data["id"]))
        if "project" not in data:  # it runs in the project it's made in
            data = {**data, "project": self._place(cause or user()).get("project")}
        a = self._validate_automation(data)
        if not data.get("id"):  # one with its id is brought back by undo
            self._check_target(a.run)
        if "enabled" not in data and not _runs_something(a):
            # Nothing to run, so its triggers could only fail: off until it's given something.
            a = a.model_copy(update={"enabled": False, "awaiting_run": True})
        elif a.enabled:
            a = a.model_copy(update={"awaiting_run": False})
        done = self._automation_saved(a, f"Created the automation “{a.name}”", cause)
        self.written(f"automation:{a.id}", cause)  # made after reading: its runs start so too
        self._join_made(cause, keys=[f"automation:{a.id}"])
        return done

    def update_automation(
        self, auto_id: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict:
        """Change an automation: the fields given replace its own, `triggers` and `inputs` whole."""
        old = self._automation(auto_id)
        changes = named(dict(changes), old.name)
        a = self._validate_automation({**old.dump(), **changes, "id": old.id})
        if "awaiting_run" in changes:
            pass  # as given: undo putting back what it was
        elif "enabled" in changes:
            a = a.model_copy(update={"awaiting_run": False})  # said, so never turned on by itself
        elif old.awaiting_run and _runs_something(a):
            # Made off for having nothing to run, now given something: on, this once
            # (docs/automation/automations.md#runs).
            a = a.model_copy(update={"enabled": True, "awaiting_run": False})
        if a == old:
            return self.automation_info(a)  # nothing changed, so nothing is recorded
        self._check_target(a.run, old.run)
        self.written(f"automation:{a.id}", cause)
        return self._automation_saved(a, f"Changed the automation “{a.name}”", cause)

    def enable_automation(self, auto_id: str, enabled: bool, cause: Cause | None = None) -> dict:
        old = self._automation(auto_id)
        a = old.model_copy(update={"enabled": bool(enabled), "awaiting_run": False})
        verb = "Enabled" if a.enabled else "Disabled"
        return self._automation_saved(a, f"{verb} the automation “{a.name}”", cause)

    def delete_automation(self, auto_id: str, cause: Cause | None = None) -> str:
        a = self.automations.get(auto_id.strip())
        if not self.automations.delete(auto_id.strip()):
            raise NotFound("no automation {auto_id}", auto_id=repr(auto_id))
        name = a.name if a else auto_id
        self._done(f"Deleted the automation “{name}”", cause, automation={"id": auto_id})
        self._changed("automations", id=auto_id, action="deleted", by=describe(cause or user()))
        self._forget(f"automation:{auto_id.strip()}", cause=cause)
        return auto_id

    def run_automation(self, auto_id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Run Now: run it at once, enabled or not, as an interactive run. Returns `run` (its
        id) or `error`."""
        a = self._automation(auto_id)
        self._run_via(cause, "automation", a.id, a.name)
        manual = automations.Trigger(id="manual", kind="startup")
        return self.fire_automation(a, manual, {"time": automations.iso(time.time())}, cause)

    def fire_automation(
        self,
        a: Automation,
        trigger: automations.Trigger,
        event: dict[str, Any],
        cause: Cause | None = None,
        outside: list[dict[str, str]] | None = None,
    ) -> dict[str, Any]:
        """Start an automation's run: from a trigger (a background run), or Run Now (`cause`
        given: an interactive one). Skipped when its last run hasn't finished and its overlap
        says so; Run Now always queues. `outside`: what the trigger's event read from outside,
        noted for the run (a Calendar event trigger's invitation)."""
        assert self.runs is not None
        manual = cause is not None
        kind = "manual" if manual else trigger.kind
        source = {
            "kind": "automation",
            "id": a.id,
            "name": a.name,
            "trigger": {"id": trigger.id, "kind": kind},
            # The run that asked for this one, so a chain of them that comes back is found.
            **self._run_via(cause, "automation", a.id, a.name),
        }
        where = {"automation": {"id": a.id, "name": a.name}, "origin": source}
        at = time.time()
        # A Calendar event trigger's run names the occurrence it ran for, which the Event editor
        # shows (docs/editors/event.md#layout).
        about = (
            {"event": event["event"]}
            if trigger.kind == "calendar_event" and event.get("event")
            else {}
        )
        if not manual and a.overlap == "skip":
            busy = any(
                not r.finished
                and r.source.get("kind") == "automation"
                and r.source.get("id") == a.id
                for r in self.runs.runs.values()
            )
            if busy:
                self.log.info(f"Skipped “{a.name}”: its last run hasn't finished", **where)
                self.automations.record(
                    a.id, {"at": at, "status": "skipped", "trigger": kind, **about}
                )
                self._changed("automations", id=a.id, action="ran")
                skipped = Message("its last run hasn't finished")
                return {"run": None, "skipped": str(skipped), "skipped_said": skipped.said()}

        if (busy_why := self._too_busy(a, cause)) is not None:
            error = {"error": str(busy_why), "error_said": said_of(busy_why)}
            self._changed("automations", id=a.id, action="ran")
            return {"run": None, **error}

        def failed(why: Value) -> dict[str, Any]:
            # Run Now's caller is answered with why and reports it, so only a trigger's notifies.
            note = {"notify": True} if a.notify != "never" and not manual else {}
            self.log.error(f"“{a.name}” couldn't run: {why}", **where, **note)
            error = {"error": str(why), "error_said": said_of(why)}
            self.automations.record(
                a.id, {"at": at, "status": "failed", "trigger": kind, **error, **about}
            )
            self._changed("automations", id=a.id, action="ran")
            return {"run": None, **error}

        run, error = self.start_target(
            a.run,
            a.inputs,
            event,
            source,
            INTERACTIVE if manual else BACKGROUND,
            place={"project": a.project},
            # Run Now shows in the window it was asked from; a trigger's run has none.
            window=self._window_of(cause) if cause is not None else None,
        )
        if run is None:
            return failed(error or Message("it didn't start"))
        run.notify = a.notify
        # A message or a form's fields are their sender's: an agent in the run asks before its
        # side effects (docs/architecture/safeguards/untrusted-content.md#what-counts-as-outside).
        if trigger.kind == "mail_received" and not manual:
            self.note_run_read(run.id, [agents.mail_read(event)])
        elif trigger.kind == "form_submitted" and not manual:
            self.note_run_read(run.id, [{"kind": "form", "form": str(event.get("form") or "")}])
        elif outside and not manual:
            self.note_run_read(run.id, outside)
        self.note_run_read(run.id, self.untrusted.made(f"automation:{a.id}"))  # its writer's reads
        self.automations.record(
            a.id, {"run": run.id, "at": at, "status": "queued", "trigger": kind, **about}
        )

        def finished(r: Run) -> None:
            self.automations.record(
                a.id,
                {
                    "run": r.id,
                    "status": r.status,
                    "duration_ms": r.duration_ms,
                    **(
                        {"error": r.error.get("message"), "error_said": r.error.get("said")}
                        if r.error
                        else {}
                    ),
                },
            )
            self._changed("automations", id=a.id, action="ran")

        run.on_done.append(finished)
        self._changed("automations", id=a.id, action="ran")
        return {"run": run.id}

    def missed_schedule(
        self, a: Automation, t: automations.Trigger, due: float, event: str = ""
    ) -> None:
        when = automations.iso(due)
        self.log.info(
            f"Skipped “{a.name}” due at {when}: JIG wasn't running",
            automation={"id": a.id, "name": a.name},
        )
        about = {"event": event} if event else {}
        self.automations.record(a.id, {"at": due, "status": "missed", "trigger": t.kind, **about})
