"""Notify (docs/architecture/operations/window.md#notify): a workflow, an agent or a script tells
the user something. Kept, it's one of the tray's notifications (`notifications.py` lists and
dismisses it), in `notifications.json`, the newest `MOST_NOTICES` of them; Toast Only, it's a
`notify` event on `/api/events`, a toast in the window the request or run came from, or in every
window from none. Either can name what clicking it shows, as Show takes it (`showing.py`), and
the sound it makes (docs/editors/window/tray.md#sounds): its kind's, none, or one of `SOUNDS`.

Play Sound is a `sound` event on `/api/events`, for the window the request or run came from, or
every window from none, as a toast alone is; the window plays it with the pack it has chosen.

A Show from no window, an automation's, becomes one: "‹Automation› wants to show ‹it›"."""

from __future__ import annotations

import functools
import re
import time
import uuid
from collections import OrderedDict
from typing import Any

from .base import Cause, Invalid, OperationsBase, describe, user

# Workflows' notifications kept, the newest first; older ones go.
MOST_NOTICES = 100
LONGEST_TITLE = 200
LONGEST_TEXT = 2000
# An Iconify icon's name, as the window draws it (lucide:bell).
ICON = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*:[a-z0-9]+(-[a-z0-9]+)*")

# The sounds every pack of the window's library has, by uisfx.com's names, in its order: the
# editor's `src/lib/app/sounds/library.ts` (the files in `static/sounds/<pack>/`, which a test
# keeps them to).
SOUNDS = (
    *("hover", "press", "release", "double-click", "focus", "long-press"),
    *("select", "deselect", "toggle-on", "toggle-off", "check", "uncheck"),
    *("delete", "cancel", "undo", "redo", "copy", "paste"),
    *("open", "close", "back", "forward", "expand", "collapse"),
    *("drag-start", "drop", "snap", "swipe", "reorder", "invalid-drop"),
    *("send", "receive", "notification", "mention", "typing", "reaction"),
    *("success", "error", "warning", "info", "blocked", "retry"),
    *("start", "stop", "progress-step", "complete", "queued", "checkpoint"),
    *("loading", "processing", "recording", "connecting", "scanning", "streaming"),
    *("play", "pause", "seek", "volume-change", "skip-next", "skip-previous"),
    *("connect", "disconnect", "lock", "unlock", "wake", "sleep"),
    *("reward", "level-up", "achievement", "streak", "badge", "bonus"),
    *("add-to-cart", "remove-from-cart", "checkout", "purchase", "coupon", "refund"),
)
# A notification's sound besides the 78: its kind's (empty), or none.
NO_SOUND = "none"
# The runs' lines remembered, so each run logs a line once however often it says it (`1d42`).
MOST_SAID = 1000


def sound_name(sound: str) -> str:
    """A sound's name as a menu shows it: “Toggle On”, “Add to Cart”."""
    small = {"to", "from"}
    words = sound.split("-")
    return " ".join(w if i and w in small else w.capitalize() for i, w in enumerate(words))


def _checked_sound(sound: str, kinds: bool) -> str:
    sound = sound.strip()
    if sound in SOUNDS or (kinds and sound in ("", NO_SOUND)):
        return sound
    raise Invalid("{sound} isn't one of the window's sounds, as notification is", sound=repr(sound))


class NotifyOps(OperationsBase):
    async def notify(
        self,
        title: str,
        text: str = "",
        icon: str = "",
        show: str = "",
        editor: str = "",
        toast_only: bool = False,
        cause: Cause | None = None,
        sound: str = "",
    ) -> dict[str, Any]:
        """Tell the user something: `title`, and under it `text`, with `icon` (an Iconify name;
        empty for a bell). Clicking it shows `show` or `editor`, as Show takes them, if given.
        Kept in the tray until it's dismissed, or with `toast_only` a toast alone, in the window
        of the request or run that asks, or every window from none. `sound` is the one it makes
        in place of a notification's: empty for that, `none` for none, or one of `SOUNDS`; the
        user's switches and Do Not Disturb still decide. Returns the notification with its id
        (empty for a toast) and `kept`."""
        cause = cause or user()
        title, text, icon = title.strip(), text.strip(), icon.strip()
        if not title:
            raise Invalid("A notification needs a title")
        if len(title) > LONGEST_TITLE or len(text) > LONGEST_TEXT:
            raise Invalid(
                "A notification's title takes {title} characters at most, its text {text}",
                title=LONGEST_TITLE,
                text=LONGEST_TEXT,
            )
        if icon and not ICON.fullmatch(icon):
            raise Invalid("{icon} isn't an icon's name, as lucide:bell is", icon=repr(icon))
        sound = _checked_sound(sound, True)
        target = None
        if show.strip() or editor.strip():
            target = await self._show_target(show.strip(), editor.strip())
        notice = {"title": title, "text": text, "icon": icon, "show": target, "sound": sound}
        return self._raise_notice(notice, toast_only, cause)

    def play_sound(self, sound: str, cause: Cause | None = None) -> dict[str, Any]:
        """Play one of the window's sounds, `sound` by its name in `SOUNDS`, with the pack the
        window has chosen, in the window of the request or run that asks, or every window from
        none (an automation's run, or a tab closed since). Mute, Do Not Disturb and the user's
        switch for it decide there. Returns the sound and `heard`, whether a window was open."""
        cause = cause or user()
        sound = _checked_sound(sound, False)
        window = self._window_of(cause)
        if window is not None and not self._windows[window]:
            window = None
        for listener in list(self.listeners):
            listener({"type": "sound", "window": window, "sound": sound})
        heard = any(n > 0 for n in self._windows.values())
        self._log_once(f"Played the sound “{sound}”", cause)
        return {"sound": sound, "heard": heard}

    @functools.cached_property
    def _lines_logged(self) -> OrderedDict[tuple[str, str], None]:
        """The lines Play Sound and Notify logged for runs, the newest `MOST_SAID`."""
        return OrderedDict()

    def _log_once(self, line: str, cause: Cause) -> None:
        """Log `line`, once a run: Play Sound or Notify in a repeat zone, or a run of a frequent
        automation, writes it once rather than once a pass. A request's is always logged."""
        run = str(cause.get("run") or "") if cause.get("kind") == "run" else ""
        if run:
            if (run, line) in self._lines_logged:
                return
            self._lines_logged[(run, line)] = None
            while len(self._lines_logged) > MOST_SAID:
                self._lines_logged.popitem(last=False)
        self.log.info(line, by=describe(cause))

    def _raise_notice(
        self, notice: dict[str, Any], toast_only: bool, cause: Cause
    ) -> dict[str, Any]:
        notice = {**notice, "from": self._asker(cause), "at": time.time()}
        if cause.get("kind") == "run" and self.untrusted.read(self.scope_for(cause.get("run")))[0]:
            # Raised after reading from outside: an agent that lists it later reads others' words
            # (docs/architecture/safeguards/untrusted-content.md#what-counts-as-outside).
            notice["read"] = True
        by = describe(cause)
        if toast_only:
            window = self._window_of(cause)
            # A window closed since is no window: every one shows it.
            if window is not None and not self._windows[window]:
                window = None
            for listener in list(self.listeners):
                listener({"type": "notify", "window": window, "notice": notice})
            self._log_once(f"Notified “{notice['title']}”", cause)
            return {"id": "", **notice, "kept": False}
        nid = f"notice:{uuid.uuid4().hex[:12]}"
        n = self.notices
        n.notes[nid] = notice
        for old in sorted(n.notes, key=lambda k: n.notes[k]["at"])[:-MOST_NOTICES]:
            del n.notes[old]
        self._save_notices(n)
        self._changed("notifications", action="added", ids=[nid], by=by)
        self._log_once(f"Notified “{notice['title']}”", cause)
        return {"id": nid, **notice, "kept": True}

    def _asker(self, cause: Cause) -> str:
        """Who tells: a run's agent, its automation (or what else started it), or its
        workflow, "A workflow" for one without a name; empty for the user's own request. The
        window says a notification is theirs (docs/editors/window/tray.md#the-notifications), so one
        can't pass for JIG's own."""
        if cause.get("kind") != "run":
            return ""
        run = self.runs.get(str(cause.get("run") or "")) if self.runs else None
        source = run.source if run is not None else {}
        agent = source.get("agent")
        if isinstance(agent, dict) and agent.get("name"):
            return str(agent["name"])
        if source.get("kind") != "user" and source.get("name"):
            return str(source["name"])
        return str((cause.get("workflow") or {}).get("name") or "A workflow")

    def _offer_show(self, target: dict[str, Any], cause: Cause) -> None:
        """What a run with no window to show it in, an automation's, wanted to show, kept in the
        tray for the user to show when they choose. A request's isn't: nobody's run asked."""
        if cause.get("kind") != "run":
            return
        who = self._asker(cause)
        notice = {
            "title": f"{who} wants to show “{target['name']}”",
            "text": "",
            "icon": "",
            "show": target,
            "wants": who,
        }
        self._raise_notice(notice, False, cause)
