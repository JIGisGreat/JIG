"""Send Mail's new places (docs/architecture/safeguards/untrusted-content.md#new-places-ask):
everyone a message would go to is worked out before the call's question and named in it, the
address a reply goes to (Reply-To, else From), Reply All's Cc, a contact's name and a draft's
own recipients alike."""

from __future__ import annotations

from email import message_from_bytes, policy

from helpers import state
from mail_server import message
from test_agents import Model, call, make_agent, replied, say, send, wait_for, wait_run
from test_contacts import contact
from test_mail_sending import sending, smtp_server  # noqa: F401  (fixture)
from test_mail_sync import connected, found, imap_server, sync  # noqa: F401  (fixture)

# Set to Ask: the call's one question names its places, with no second one.
MAIL = {"kind": "node", "ref": "communication.send_mail", "approval": "ask"}


def with_reply_to(raw: bytes, reply_to: str) -> bytes:
    m = message_from_bytes(raw, policy=policy.SMTP)
    m["Reply-To"] = reply_to
    return m.as_bytes()


def answered(c, n: int) -> list[dict]:
    """The next `n` questions, each answered Allow Once as it comes."""
    questions = []
    for _ in range(n):
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        questions.append(asked)
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "once"})
        wait_for(lambda a=asked: a["id"] not in str(c.get("/api/approvals").json()))
    return questions


def addresses(*values: str) -> list[dict]:
    return [{"kind": "address", "address": v} for v in values]


def test_every_recipient_is_named_in_the_calls_own_question(tmp_path, monkeypatch, imap, smtp):
    plain = message("Plans", sender="Ana <ana@lima.br>", to="me@example.com")
    imap.add("INBOX", with_reply_to(plain, "Lists <lists@example.net>"))
    imap.add(
        "INBOX",
        message("Lunch", sender="Di <di@example.org>", to="me@example.com, Bo <bo@example.org>"),
    )
    with connected(tmp_path, imap) as c:
        sending(c, smtp)
        sync(c)
        ids = {m["subject"]: m["id"] for m in found(c, folder="inbox")}
        contact(c, name="Cy Dee", emails=["cy@dee.ca"])
        draft = c.post("/api/mail/draft", json={"to": "dr@example.org", "subject": "Idea"}).json()
        Model(
            monkeypatch,
            call("send_mail", reply_to=ids["Plans"], text="Yes"),
            call("send_mail", reply_to=ids["Lunch"], reply_all=True, text="Noon"),
            call("send_mail", to="Cy Dee", subject="Hi", text="Hello"),
            call("send_mail", draft=draft["id"]),
            say("done"),
        )
        agent = make_agent(c, [MAIL])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Answer them")
        questions = answered(c, 4)
        wait_run(c, sent["run"])
        reply = replied(c, chat["id"], sent["run"])["messages_list"][-1]
        left = c.get("/api/approvals").json()["approvals"]
    assert [q["sends"] for q in questions] == [
        addresses("lists@example.net"),
        addresses("di@example.org", "bo@example.org"),
        addresses("cy@dee.ca"),
        addresses("dr@example.org"),
    ]
    assert left == [] and [s["ok"] for s in reply["activity"]["steps"]] == [True] * 4
    assert [sorted(m.recipients) for m in smtp.sent] == [
        ["lists@example.net"],
        ["bo@example.org", "di@example.org"],
        ["cy@dee.ca"],
        ["dr@example.org"],
    ]


def test_a_saved_attachment_counts_as_the_mail_when_read(tmp_path, imap):
    imap.add(
        "INBOX",
        message("Invoice", sender="Eve <eve@example.com>", attachment=("bill.pdf", b"%PDF-1.4")),
    )
    with connected(tmp_path, imap) as c:
        sync(c)
        (m,) = found(c, folder="inbox")
        res = c.post(f"/api/mail/{m['id']}/attachments", json={"folder": ""})
        assert res.status_code == 200, res.text
        ops = state(c).ops
        kept = ops.untrusted.fetched(tmp_path / "files" / "bill.pdf")
    assert kept == {"from": "eve@example.com", "subject": "Invoice"}
