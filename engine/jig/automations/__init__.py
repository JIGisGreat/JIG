"""Automations: a workflow, its input values, and the triggers that run it on its own
(docs/automation/automations.md, docs/automation/triggers.md).

This module holds the documents (`data/automations/<id>.json`), the schedule arithmetic (once,
every interval, on days and times, or a cron expression, in a time zone), descriptions of triggers
in words, and the `Scheduler`, which keeps when each trigger is due next (in
`data/automations-state.json`, so missed schedules can be told apart after a restart) and fires
them. Starting the runs is `Operations.fire_automation`, so a trigger, Run Now and the Run
Automation node start them the same way."""

from .cron import Cron, system_timezone, timezones, zone
from .documents import (
    EVENT_FIELDS,
    WEEKDAYS,
    Automation,
    Repeat,
    Target,
    Trigger,
    Unit,
    fill,
    validation_message,
)
from .due import UPCOMING, next_after, upcoming
from .scheduler import GRACE_SECONDS, HISTORY_KEPT, MAX_SLEEP, Scheduler, iso
from .words import describe, sentence, summary

__all__ = [
    "Automation",
    "Cron",
    "EVENT_FIELDS",
    "GRACE_SECONDS",
    "HISTORY_KEPT",
    "MAX_SLEEP",
    "Repeat",
    "Scheduler",
    "Target",
    "Trigger",
    "UPCOMING",
    "Unit",
    "WEEKDAYS",
    "describe",
    "fill",
    "iso",
    "next_after",
    "sentence",
    "summary",
    "system_timezone",
    "timezones",
    "upcoming",
    "validation_message",
    "zone",
]
