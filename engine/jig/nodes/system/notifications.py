"""The tray's notifications (docs/editors/window/tray.md): what the window's tray lists and
what dismissing one does, through the same operations."""

from typing import Any

from ...node import Input, Node, Output, node


def told_outside(notices: Any) -> list[dict[str, str]]:
    """What of the tray's notifications is others' words, for the chat to count as read from
    outside (docs/architecture/safeguards/untrusted-content.md#what-counts-as-outside): a mail's
    sender and subject; a reminder of an invitation's or a subscribed calendar's event, a synced
    list's task and a chat's title, as the engine checks them; and a notice raised by a run that
    had read from outside."""
    found: list[dict[str, str]] = []
    for n in notices if isinstance(notices, list) else []:
        if not isinstance(n, dict):
            continue
        kind, title = n.get("kind"), str(n.get("title") or "")
        if kind == "mail":
            found.append(
                {
                    "kind": "mail",
                    "from": str(n.get("from") or ""),
                    "subject": str(n.get("subject") or ""),
                }
            )
        elif kind == "reminder":
            organizer = n.get("organizer")
            found.append(
                {"check": "event", "calendar": str(n.get("calendar") or ""),
                 "organizer": "?" if organizer is None else str(organizer), "title": title}
            )  # fmt: skip
        elif kind == "task":
            found.append({"check": "task", "list": str(n.get("list") or ""), "title": title})
        elif kind == "chat":
            found.append({"check": "chat", "chat": str(n.get("chat") or "")})
        elif kind == "notice" and n.get("read"):
            found.append({"kind": "notice", "from": str(n.get("from") or ""), "title": title})
    return found


@node("system.list_notifications", label="List Notifications", category="System", cache=False)
class ListNotifications(Node):
    """The tray's notifications, newest first: new mail in an account's Inbox, calendar reminders
    that fired, your open tasks whose due date has come, chats with replies you haven't seen, and
    what workflows told you with Notify. Each has an id, its kind (mail, reminder, task, chat or
    notice), when (`at`, seconds since the epoch) and what it's about: the account and how many
    messages, the event, the task and its list, the chat and how many replies, or a notice's
    title, text, icon, what clicking it shows (`show`) and who sent it (`from`)."""

    notifications = Output("json")
    count = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return told_outside((outputs or {}).get("notifications"))

    async def run(self) -> dict:
        found = await self.ctx.ops.list_notifications()
        return {"notifications": found, "count": len(found)}


@node(
    "system.dismiss_notifications",
    label="Dismiss Notifications",
    category="System",
    side_effects="Dismisses notifications",
)
class DismissNotifications(Node):
    """See notifications, by id from List Notifications, as the tray's × does: an account's
    mail up to now, a chat's replies, a task until its due date changes, a reminder or a notice
    for good. With All on, every one listed. Outputs the ids dismissed."""

    ids = Input("json", default=[], description="The notifications' ids")
    every = Input(bool, name="All", default=False, description="Every one listed")
    dismissed = Output("json")

    async def run(self, ids: list, every: bool) -> dict:
        chosen = None if every else [str(i) for i in ids or []]
        done = await self.ctx.ops.dismiss_notifications(chosen, self.ctx.cause)
        return {"dismissed": done["dismissed"]}
