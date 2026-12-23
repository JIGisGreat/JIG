"""What the Mail editor reads (docs/editors/mail.md): a message's HTML as a page where nothing
can run, its own pictures in it and the web's only when asked; a folder's messages a page at a
time, in spans of time each read once; a thread's messages; and each folder's counts, kept as
messages change. `mail_server.py`'s server stands in for the account's."""

from __future__ import annotations

import time
from email.message import EmailMessage
from email.policy import SMTP

from helpers import state
from mail_server import message
from test_mail_sync import connected, found, imap_server, nothing_found, sync
from test_operations import client

from jig.mail.page import framed, page, served, web_pictures

__all__ = ["imap_server", "nothing_found"]

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 16

HTML = (
    '<html><head><meta http-equiv="refresh" content="0;url=https://t.example/r">'
    # A refresh in character references, its quoted value holding a `>`, is taken too.
    '<meta content="0;url=https://t.example/r2?a>b" http-equiv="&#82;efresh">'
    '<meta charset="utf-8">'
    '<link rel="stylesheet" href="https://t.example/s.css"></head><body>'
    '<p>Hi</p><img src="cid:Logo@Here"><img src="https://t.example/pixel.gif">'
    "<script>alert(1)</script></body></html>"
)


def with_picture() -> bytes:
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = "Shop <shop@example.com>", "me@example.com", "Sale"
    m["Message-ID"] = "<sale@example.com>"
    m.set_content("Hi")
    m.add_alternative(HTML, subtype="html")
    rich = m.get_body(preferencelist=("html",))
    assert isinstance(rich, EmailMessage)
    rich.add_related(PNG, "image", "png", cid="<Logo@Here>")
    return m.as_bytes(policy=SMTP)


def test_html_is_a_page_where_nothing_runs_and_the_webs_pictures_wait(tmp_path, imap):
    raw = with_picture()
    made = page(raw)
    assert "data:image/png;base64," in made and "cid:" not in made
    assert "<link" not in made and "refresh" not in made and "t.example/r" not in made
    assert '<meta charset="utf-8">' in made and 'content="off"' in made
    assert made.index('<base target="_blank">') < made.index("<p>Hi</p>")
    assert web_pictures(HTML) and not web_pictures('<img src="cid:x"> https://t.example/')
    assert web_pictures("<td style=\"background: url('//t.example/b.png')\">")
    imap.add("INBOX", raw)
    imap.add("INBOX", message("Plain"))
    with connected(tmp_path, imap) as c:
        sync(c)
        sale, plain = (next(m for m in found(c) if m["subject"] == s) for s in ("Sale", "Plain"))
        got = c.get(f"/api/mail/{sale['id']}").json()
        assert got["has_html"] and got["web_pictures"] and "html" not in got
        assert {"name": "Subject", "value": "Sale"} in got["headers"]
        res = c.get(f"/api/mail/{sale['id']}/page")
        assert res.status_code == 200 and res.headers["content-type"].startswith("text/html")
        csp = res.headers["content-security-policy"]
        assert csp.startswith("sandbox allow-popups allow-popups-to-escape-sandbox;")
        assert "default-src 'none'" in csp and "img-src data:;" in csp
        assert res.headers["x-content-type-options"] == "nosniff"
        assert res.headers["referrer-policy"] == "no-referrer"
        shown = c.get(f"/api/mail/{sale['id']}/page", params={"pictures": True})
        assert "img-src data: https: http:;" in shown.headers["content-security-policy"]
        assert not c.get(f"/api/mail/{plain['id']}").json()["has_html"]
        assert c.get(f"/api/mail/{plain['id']}/page").status_code == 404


def test_messages_come_a_page_at_a_time_and_by_thread(tmp_path, imap):
    first = "<first@example.com>"
    for n, (subject, reply) in enumerate(
        [("Plans", ""), ("Re: Plans", first), ("Lunch", ""), ("Re: Re: Plans", first)]
    ):
        imap.add(
            "INBOX",
            message(
                subject,
                date=f"Mon, 09 Nov 2026 0{n}:00:00 -0500",
                message_id=first if n == 0 else "",
                reply_to=reply,
            ),
        )
    with connected(tmp_path, imap) as c:
        sync(c)
        newest = [m["subject"] for m in found(c, folder="inbox", limit=0)]
        assert newest == ["Re: Re: Plans", "Lunch", "Re: Plans", "Plans"]
        top = found(c, folder="inbox", limit=2)
        page2 = found(c, folder="inbox", limit=2, before=top[-1]["date"])
        assert [m["subject"] for m in page2] == ["Re: Plans", "Plans"]
        thread = found(c, thread=first, limit=0)
        assert [m["subject"] for m in thread] == ["Re: Re: Plans", "Re: Plans", "Plans"]
        assert {m["thread"] for m in thread} == {first}


def row(n: int, folder: str, date: float | None, **fields) -> dict:
    return {
        "ref": f"m{n}",
        "account": "work",
        "folder": folder,
        "uid": n,
        "thread": f"<{n}@example.com>",
        "subject": f"Message {n}",
        "date": date,
        "read": True,
        "flagged": False,
        "search": f"message {n}",
        "from_text": "",
        "to_text": "",
        "text": "",
        **fields,
    }


def test_spans_are_each_read_once_and_counts_kept_as_messages_change(tmp_path):
    day, now = 86400.0, time.time()
    # One in each span (a week, eight weeks, a year, ten years), one older, one undated.
    ages = [1, 30, 200, 2000, 5000]
    rows = [row(n, "INBOX", now - a * day, flagged=n % 2 == 0) for n, a in enumerate(ages)]
    rows += [row(5, "INBOX", None, flagged=True), row(6, "Archive", now, read=False)]
    with client(tmp_path) as c:
        ops, portal = state(c).ops, c.portal
        assert portal is not None

        def call(fn, *args, **kw):
            async def go():
                with ops._db():
                    return await fn(*args, **kw)

            return portal.call(go)

        mail = ops.mail
        call(mail.put_many, rows)

        def subjects(**kw) -> list[str]:
            places = [{"account": "work", "folders": ["INBOX"]}]
            return [r["subject"].split()[1] for r in call(mail.find, places, **kw)]

        assert subjects() == ["0", "1", "2", "3", "4", "5"]
        assert subjects(limit=2) == ["0", "1"]
        assert subjects(flagged=True) == ["0", "2", "4", "5"]
        assert subjects(flagged=True, limit=3) == ["0", "2", "4"]
        assert subjects(flagged=True, before=now - 100 * day) == ["2", "4", "5"]
        assert subjects(subject="message 4") == ["4"]
        assert subjects(thread="<3@example.com>") == ["3"]
        # Counts: kept by the database as messages are added, changed, moved and removed.
        assert call(mail.counts, "work") == {
            "INBOX": {"messages": 6, "unread": 0},
            "Archive": {"messages": 1, "unread": 1},
        }
        call(mail.merge_many, [{"ref": "m0", "fields": {"read": False}}])
        call(mail.merge_many, [{"ref": "m1", "fields": {"folder": "Archive"}}])
        call(mail.merge_many, [{"ref": "m2", "fields": {"text": "words"}}])
        call(mail.put_many, [row(6, "Archive", now, read=True), row(7, "Trash", now)])
        call(mail.delete_many, ["m3"])
        kept = {
            "INBOX": {"messages": 4, "unread": 1},
            "Archive": {"messages": 2, "unread": 0},
            "Trash": {"messages": 1, "unread": 0},
        }
        assert call(mail.counts, "work") == kept
        assert call(mail.delete_folder, "work", "Trash") == ["m7"]
        del kept["Trash"]
        assert call(mail.counts, "work") == kept
        # An index from before counts were kept is counted once.
        call(mail._run, "DELETE mail_count")  # noqa: SLF001
        mail.forget_tables()
        assert call(mail.counts, "work") == kept
        call(mail.delete_account, "work")
        assert call(mail.counts, "work") == {}
        assert call(mail._run, "SELECT * FROM mail_count WHERE account = 'work'") == []  # noqa: SLF001


def test_the_policy_and_the_page_start_come_before_the_senders_markup():
    """Whatever comes before a `<head>` or `<html>`, or looks like one in a comment, is parsed
    after the policy, not before it."""
    for markup in (
        '<img src="https://a.example/x.png"><html><body>hi</body></html>',
        '<!-- <html> --><img src="https://a.example/x.png"><p>hi</p>',
        '<img src="https://a.example/x.png"><head></head>',
    ):
        shown = served(markup, False)
        assert shown.startswith('<meta http-equiv="Content-Security-Policy"')
        assert shown.endswith(markup)
        assert framed(markup).startswith('<meta name="referrer"')
    assert served("<!DOCTYPE html><p>x</p>", False).startswith("<!DOCTYPE html><meta http-equiv")
