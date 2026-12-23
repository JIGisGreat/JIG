"""Triggers in words (docs/automation/triggers.md), each a message the editor translates
(docs/architecture/i18n/engine.md#the-engines-messages): whole phrases, with what's chosen in parts,
a mail trigger's account or a schedule's time zone, as a phrase around the one before it."""

from __future__ import annotations

from ..messages import Clocked, Dated, Listed, Message, counted, msg, plural
from .cron import system_timezone
from .documents import Automation, Trigger, _local

WEEKDAY_WORDS = (
    msg("Mon"),
    msg("Tue"),
    msg("Wed"),
    msg("Thu"),
    msg("Fri"),
    msg("Sat"),
    msg("Sun"),
)
# Every n of a unit, and every one: plural forms, `n` picking one.
EVERY = {
    "minutes": plural("every minute", "every {n} minutes"),
    "hours": plural("every hour", "every {n} hours"),
    "days": plural("every day", "every {n} days"),
}
# A Calendar event trigger by when it fires, at what edge, and whether it names events.
EVENT = {
    ("as", "start", False): msg("as events start"),
    ("as", "start", True): msg("as “{match}” events start"),
    ("as", "end", False): msg("as events end"),
    ("as", "end", True): msg("as “{match}” events end"),
    ("before", "start", False): msg("{amount} before events start"),
    ("before", "start", True): msg("{amount} before “{match}” events start"),
    ("before", "end", False): msg("{amount} before events end"),
    ("before", "end", True): msg("{amount} before “{match}” events end"),
    ("after", "start", False): msg("{amount} after events start"),
    ("after", "start", True): msg("{amount} after “{match}” events start"),
    ("after", "end", False): msg("{amount} after events end"),
    ("after", "end", True): msg("{amount} after “{match}” events end"),
}
# A File changed trigger's changes, as "when a file is created or deleted" has them.
CHANGES = {"created": msg("created"), "changed": msg("changed"), "deleted": msg("deleted")}


def _amount(n: int) -> Message:
    if n % 60 == 0:
        return counted("{n} hour", "{n} hours", n=n // 60)
    return counted("{n} minute", "{n} minutes", n=n)


def _event_time(t: Trigger, names: dict[str, str] | None) -> Message:
    """A Calendar event trigger in words: "15 minutes before “Standup” events start in Work"."""
    n = abs(t.offset)
    edge = "end" if t.at == "end" else "start"
    match = t.match.strip()
    when = "as" if n == 0 else "before" if t.offset < 0 else "after"
    text = Message(EVENT[when, edge, bool(match)], amount=_amount(n), match=match)
    if t.calendars:
        named = [(names or {}).get(c, c) for c in t.calendars]
        return Message("{when} in {calendars}", when=text, calendars=Listed(named))
    return text


def _mail(t: Trigger, names: dict[str, str] | None) -> Message:
    """A Mail received trigger in words: "when mail comes to the Inbox of Work from
    @example.com, with “Invoice” in the subject"."""
    text = (
        Message("when mail comes to the Inbox")
        if t.folder.lower() == "inbox"
        else Message("when mail comes to “{folder}”", folder=t.folder)
    )
    if t.accounts:
        named = [(names or {}).get(a, a) for a in t.accounts]
        text = Message("{mail} of {accounts}", mail=text, accounts=Listed(named, either=True))
    if t.senders:
        text = Message("{mail} from {senders}", mail=text, senders=Listed(t.senders, either=True))
    if subject := t.subject.strip():
        text = (
            Message("{mail}, subject “{subject}”", mail=text, subject=subject)
            if t.subject_is
            else Message("{mail}, with “{subject}” in the subject", mail=text, subject=subject)
        )
    return text


def _file(t: Trigger) -> Message:
    """A File changed trigger in words: "when a file is created or changed in “~/Inbox” and its
    subfolders, named *.pdf"."""
    if not t.folder:
        return Message("when a file changes in a folder not chosen yet")
    if not t.changes:
        return Message("never (no changes chosen)")
    if len(t.changes) == 3:
        text = Message("when a file changes in “{folder}”", folder=t.folder)
    else:
        changes = Listed((Message(CHANGES[c]) for c in t.changes), either=True)
        text = Message("when a file is {changes} in “{folder}”", changes=changes, folder=t.folder)
    if t.depth < 0:
        text = Message("{file} or its subfolders", file=text)
    elif t.depth == 1:
        text = Message("{file} or a subfolder", file=text)
    elif t.depth > 1:
        text = Message("{file} or subfolders {n} deep", file=text, n=t.depth)
    if t.pattern:
        text = Message("{file}, named {pattern}", file=text, pattern=t.pattern)
    return text


def _form(t: Trigger, names: dict[str, str] | None) -> Message:
    """A Form submitted trigger in words: "when a visitor sends “Contact” on Blog"."""
    text = (
        Message("when a visitor sends “{form}”", form=t.match)
        if t.match
        else Message("when a visitor sends a form")
    )
    if t.sites:
        named = [(names or {}).get(s, s) for s in t.sites]
        text = Message("{form} on {sites}", form=text, sites=Listed(named, either=True))
    return text


def _days(t: Trigger) -> Message:
    days = set(t.days)
    if not days and not t.times:
        return Message("never (no days or times)")
    if not days:
        return Message("never (no days)")
    if not t.times:
        return Message("never (no times)")
    times = Listed(Clocked(x) for x in t.times)
    if days == set(range(7)):
        return Message("every day at {times}", times=times)
    if days == set(range(5)):
        return Message("weekdays at {times}", times=times)
    if days == {5, 6}:
        return Message("weekends at {times}", times=times)
    named = Listed(Message(WEEKDAY_WORDS[d]) for d in sorted(days))
    return Message("{days} at {times}", days=named, times=times)


def describe(t: Trigger, names: dict[str, str] | None = None) -> Message:
    """A trigger in words, lower-case: "weekdays at 08:00", "at start-up". `names` names the
    calendars a Calendar event trigger takes, the accounts a Mail received one does and the sites
    a Form submitted one does, by id."""
    if t.kind == "startup":
        return Message("at start-up")
    if t.kind == "calendar_event":
        return _event_time(t, names)
    if t.kind == "mail_received":
        return _mail(t, names)
    if t.kind == "file_changed":
        return _file(t)
    if t.kind == "form_submitted":
        return _form(t, names)
    if t.repeat == "once":
        text = Message("once, on {when}", when=Dated(_local(t.at or "")))
    elif t.repeat == "interval":
        text = counted(*EVERY[t.unit], n=t.every)
        if t.unit == "days" and t.start:
            text = Message(
                "{every} at {time}", every=text, time=Clocked(f"{_local(t.start):%H:%M}")
            )
    elif t.repeat == "days":
        text = _days(t)
        if text.key.startswith("never ("):
            return text
    else:
        text = Message("by cron: {cron}", cron=t.cron)
    if t.timezone and t.timezone != system_timezone():
        return Message("{when} ({zone})", when=text, zone=t.timezone)
    return text


def summary(a: Automation, names: dict[str, str] | None = None) -> Message | Listed:
    """Its triggers in words, "weekdays at 08:00 and at start-up", a sentence's start once it's
    shown (`sentence`)."""
    if not a.triggers:
        return Message("Only when run by hand")
    return Listed(describe(t, names) for t in a.triggers)


def sentence(words: Message | Listed) -> str:
    """Words as they start a sentence."""
    text = str(words)
    return text[:1].upper() + text[1:]
