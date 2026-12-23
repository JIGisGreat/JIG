"""Sending mail (docs/communication/mail/changing-and-sending.md#sending), through the same
operations as the Mail editor: Send Mail, and Save Draft for a message the user sends themselves.
Both are side effects, asked about when an agent calls them, with what it gave in the question."""

from typing import Any

from ... import agents
from ...node import Input, Node, Output, Panel, node
from .mail import ACCOUNT, MESSAGE

PEOPLE = (
    "Email addresses (Ana <ana@example.com>) or contacts' names, separated by commas, or a "
    "list of them or of contacts from Find Contacts"
)
FORWARD_AS = [("attachment", "As Attachment"), ("inline", "Inline")]
# Both nodes' folds of a reply's, a forward's and a draft's inputs
# (docs/graph/nodes/menus-and-panels.md#panels).
PANELS = (Panel("reply", "Reply"), Panel("forward", "Forward"), Panel("draft", "Draft"))


def _inputs() -> tuple[Input, ...]:
    return (
        Input(
            str,
            default="",
            suggest="accounts",
            description=ACCOUNT + "; empty for the replied, forwarded or draft message's, or "
            "the only account with mail",
        ),
        Input(str, default="", description=f"Who it's for: {PEOPLE}"),
        Input(str, default="", description=f"Copied to: {PEOPLE}"),
        Input(str, default="", description=f"Copied to, unseen by the others: {PEOPLE}"),
        Input(
            str,
            default="",
            description="Its subject; empty gives a reply Re: and a forward Fwd: and theirs",
        ),
        Input(str, default="", multiline=True, description="Its text"),
        Input(
            str,
            default="",
            multiline=True,
            description="HTML sent beside the text, for apps that show it; empty for text only",
        ),
        Input("json", default=[], description="A list of files' paths to attach; [] for none"),
        Input(
            str,
            default="",
            description=MESSAGE + ", to reply to: threaded, To its sender when To is empty",
            panel="reply",
        ),
        Input(
            bool,
            default=False,
            description="Replying, Cc the message's other recipients",
            panel="reply",
        ),
        Input(
            bool,
            default=True,
            description="Replying, quote the message below the text",
            panel="reply",
        ),
        Input(str, default="", description=MESSAGE + ", to forward", panel="forward"),
        Input(
            "enum",
            options=FORWARD_AS,
            description="Forward it as an attachment or quoted",
            panel="forward",
        ),
        Input(
            str,
            default="",
            description="A draft's id, from Find Messages in Drafts, that this replaces: "
            "its attachments and its place in a thread are kept",
            panel="draft",
        ),
        Input(
            "json",
            default=[],
            description="Replacing a draft, the names of its attachments to leave out; [] for none",
            panel="draft",
        ),
    )


IDS = (
    "account",
    "to",
    "cc",
    "bcc",
    "subject",
    "text",
    "html",
    "attachments",
    "reply_to",
    "reply_all",
    "quote",
    "forward",
    "forward_as",
    "draft",
    "drop_attachments",
)


@node(
    "communication.send_mail",
    label="Send Mail",
    category="Communication",
    side_effects="Sends mail",
    slow=True,
    search=("email", "reply", "forward"),
    panels=PANELS,
)
class SendMail(Node):
    """Send a message, which can't be undone: from an account to To, Cc and Bcc, with its
    subject, text (and HTML beside it), and files attached; a reply or a forward of a message.
    A copy is kept in Sent. With Draft and nothing else, the draft is sent as it is; either
    way it's deleted from Drafts. Outputs the copy's id in Sent, its Message-ID, everyone it
    went to and those the server refused."""

    account, to, cc, bcc, subject, text, html, attachments = _inputs()[:8]
    reply_to, reply_all, quote, forward, forward_as, draft, drop_attachments = _inputs()[8:]
    message = Output(str, id="id", name="ID")
    message_id = Output(str)
    recipients = Output("json")
    refused = Output("json")

    @classmethod
    async def sends(cls, values: dict[str, Any], ops: Any) -> list[dict[str, str]] | None:
        # Everyone it goes to, a reply's and a draft's too, for an agent's question.
        return [agents.address_place(a) for a in await ops.mail_recipients(**values)]

    async def run(self, **given: Any) -> dict:
        done = await self.ctx.ops.send_mail(**{k: given[k] for k in IDS}, cause=self.ctx.cause)
        return {k: done[k] for k in ("id", "message_id", "recipients", "refused")}


@node(
    "communication.save_draft",
    label="Save Draft",
    category="Communication",
    side_effects="Changes mail",
    search=("email", "compose"),
    panels=PANELS,
)
class SaveDraft(Node):
    """Put a message in the account's Drafts folder, for the user to look over and send: as
    Send Mail makes it, replacing Draft when it's given. Outputs its id and Message-ID."""

    account, to, cc, bcc, subject, text, html, attachments = _inputs()[:8]
    reply_to, reply_all, quote, forward, forward_as, draft, drop_attachments = _inputs()[8:]
    message = Output(str, id="id", name="ID")
    message_id = Output(str)

    async def run(self, **given: Any) -> dict:
        done = await self.ctx.ops.save_draft(**{k: given[k] for k in IDS}, cause=self.ctx.cause)
        return {"id": done["id"], "message_id": done["message_id"]}
