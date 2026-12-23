"""Accounts for mail (docs/communication/mail/servers-and-syncing.md#accounts-and-servers): IMAP and
SMTP addresses as URLs, found from the table, the domain's autoconfig or Thunderbird's ISPDB,
XOAUTH2's scopes, and Test Account signing in to both. Small IMAP and SMTP servers on the loopback,
where TLS isn't required, stand in for the user's, in a thread of their own."""

from __future__ import annotations

import asyncio
import base64
import threading
from collections.abc import Iterator

import httpx2 as httpx
import pytest
from test_accounts import Dav, signed_in_google
from test_operations import client, one

from jig.accounts import autoconfig, http, mail, oauth
from jig.accounts.dav import Auth

FOLDERS = ("INBOX", "Sent", "Drafts")


class MailServers:
    """An IMAP and an SMTP server on 127.0.0.1 taking `me@example.com` with the password `pw`
    or the token `access-1`; what each was told is kept. `starttls` has them offer STARTTLS
    (and fail it, since there's no certificate)."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        # Its connections, closed as it stops.
        self.clients: set[asyncio.StreamWriter] = set()
        self.said: list[str] = []
        self.starttls = False
        self.listening: list[asyncio.Server] = []
        self.imap_port = self.smtp_port = 0
        ready = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(ready,), daemon=True)
        self.thread.start()
        ready.wait(5)

    def _run(self, ready: threading.Event) -> None:
        asyncio.set_event_loop(self.loop)

        async def start() -> None:
            imap = await asyncio.start_server(self._imap, "127.0.0.1", 0)
            smtp = await asyncio.start_server(self._smtp, "127.0.0.1", 0)
            self.listening = [imap, smtp]
            self.imap_port = imap.sockets[0].getsockname()[1]
            self.smtp_port = smtp.sockets[0].getsockname()[1]
            ready.set()

        self.loop.run_until_complete(start())
        self.loop.run_forever()
        for server in self.listening:
            server.close()
        for w in self.clients:
            w.close()
        self.loop.run_until_complete(asyncio.sleep(0))
        self.loop.close()

    def stop(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(5)

    @staticmethod
    def good(user: str, secret: str) -> bool:
        return user == "me@example.com" and secret in ("pw", "access-1")

    def caps(self) -> str:
        return "IMAP4rev1 AUTH=XOAUTH2" + (" STARTTLS" if self.starttls else "")

    async def _imap(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self.clients.add(w)
        w.write(b"* OK ready\r\n")
        while line := (await r.readline()).decode().strip():
            self.said.append(f"imap {line}")
            tag, _, rest = line.partition(" ")
            command, _, args = rest.partition(" ")
            command = command.upper()
            if command == "CAPABILITY":
                w.write(f"* CAPABILITY {self.caps()}\r\n{tag} OK done\r\n".encode())
            elif command == "STARTTLS":
                w.write(f"{tag} BAD no certificate here\r\n".encode())
            elif command in ("LOGIN", "AUTHENTICATE"):
                if command == "LOGIN":
                    user, _, password = args.partition(" ")
                    ok = self.good(user.strip('"'), password.strip('"'))
                else:
                    sasl = base64.b64decode(args.split()[1]).decode().split("\1")
                    ok = self.good(sasl[0][5:], sasl[1].removeprefix("auth=Bearer "))
                w.write(
                    f"{tag} OK signed in\r\n".encode()
                    if ok
                    else f"{tag} NO [AUTHENTICATIONFAILED] Invalid credentials\r\n".encode()
                )
            elif command == "LIST":
                for f in FOLDERS:
                    w.write(f'* LIST (\\HasNoChildren) "/" {f}\r\n'.encode())
                w.write(f"{tag} OK listed\r\n".encode())
            elif command == "LOGOUT":
                w.write(f"* BYE\r\n{tag} OK bye\r\n".encode())
                await w.drain()
                break
            else:
                w.write(f"{tag} BAD unknown\r\n".encode())
            await w.drain()
        w.close()

    async def _smtp(self, r: asyncio.StreamReader, w: asyncio.StreamWriter) -> None:
        self.clients.add(w)
        w.write(b"220 fake ESMTP\r\n")
        while line := (await r.readline()).decode().strip():
            self.said.append(f"smtp {line}")
            word = line.split()[0].upper()
            if word in ("EHLO", "HELO"):
                tls = "250-STARTTLS\r\n" if self.starttls else ""
                w.write(f"250-fake\r\n{tls}250 AUTH PLAIN XOAUTH2\r\n".encode())
            elif word == "STARTTLS":
                w.write(b"454 TLS not available\r\n")
            elif word == "AUTH":
                method, given = line.split()[1].upper(), base64.b64decode(line.split()[2]).decode()
                if method == "PLAIN":
                    _, user, secret = given.split("\0")
                else:
                    parts = given.split("\1")
                    user, secret = parts[0][5:], parts[1].removeprefix("auth=Bearer ")
                ok = self.good(user, secret)
                w.write(b"235 OK\r\n" if ok else b"535 5.7.8 Bad credentials\r\n")
            elif word == "QUIT":
                w.write(b"221 bye\r\n")
                await w.drain()
                break
            else:
                w.write(b"502 no\r\n")
            await w.drain()
        w.close()


@pytest.fixture(name="servers")
def mail_servers() -> Iterator[MailServers]:
    s = MailServers()
    yield s
    s.stop()


@pytest.fixture(name="dav")
def dav_server(monkeypatch):
    server = Dav()
    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(server))
    return server


def urls(s: MailServers) -> dict[str, str]:
    return {"imap": f"imap://127.0.0.1:{s.imap_port}", "smtp": f"smtp://127.0.0.1:{s.smtp_port}"}


# ── Addresses ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("url", "protocol", "server"),
    [
        ("imaps://imap.example.com", "imap", ("imap.example.com", 993, "tls")),
        ("imap://imap.example.com", "imap", ("imap.example.com", 143, "starttls")),
        ("imap://localhost:1143/", "imap", ("localhost", 1143, "starttls")),
        ("smtps://smtp.example.com", "smtp", ("smtp.example.com", 465, "tls")),
        ("smtp://smtp.example.com", "smtp", ("smtp.example.com", 587, "starttls")),
        ("smtp://smtp.example.com:25", "smtp", ("smtp.example.com", 25, "starttls")),
    ],
)
def test_addresses_are_urls_whose_scheme_says_how_tls_starts(url, protocol, server):
    s = mail.server(url, protocol)
    assert (s.host, s.port, s.tls) == server


@pytest.mark.parametrize(
    ("url", "protocol"),
    [
        ("imap.example.com", "imap"),
        ("https://imap.example.com", "imap"),
        ("smtps://smtp.example.com", "imap"),
        ("imaps://imap.example.com/INBOX", "imap"),
        ("imaps://imap.example.com:99999", "imap"),
    ],
)
def test_anything_else_is_refused(url, protocol):
    with pytest.raises(mail.MailError, match="is a URL"):
        mail.server(url, protocol)


def test_only_the_engines_own_host_is_local():
    assert mail.local("localhost") and mail.local("127.0.0.1") and mail.local("::1")
    assert not mail.local("imap.example.com") and not mail.local("192.168.1.2")


# ── Finding the servers ─────────────────────────────────────────────────────

CONFIG = """<?xml version="1.0"?>
<clientConfig version="1.1"><emailProvider id="example.org">
  <incomingServer type="pop3"><hostname>pop.example.org</hostname><port>995</port>
    <socketType>SSL</socketType></incomingServer>
  <incomingServer type="imap"><hostname>plain.%EMAILDOMAIN%</hostname><port>143</port>
    <socketType>plain</socketType></incomingServer>
  <incomingServer type="imap"><hostname>imap.%EMAILDOMAIN%</hostname><port>993</port>
    <socketType>SSL</socketType></incomingServer>
  <outgoingServer type="smtp"><hostname>smtp.example.org</hostname><port>2525</port>
    <socketType>STARTTLS</socketType></outgoingServer>
</emailProvider></clientConfig>"""


def test_an_autoconfig_file_gives_the_first_server_over_tls():
    assert autoconfig.read(CONFIG.encode(), "me@example.org") == {
        "imap": "imaps://imap.example.org",
        "smtp": "smtp://smtp.example.org:2525",
    }
    assert autoconfig.read(b"<not xml", "me@example.org") == {}


def test_the_domains_own_autoconfig_comes_before_the_ispdb(monkeypatch):
    asked: list[str] = []

    def answer(r: httpx.Request) -> httpx.Response:
        asked.append(str(r.url))
        if r.url.host == "autoconfig.thunderbird.net":
            return httpx.Response(200, content=CONFIG.encode())
        return httpx.Response(404)

    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(answer))
    found = asyncio.run(autoconfig.discover("me@example.org"))
    assert found["imap"] == "imaps://imap.example.org"
    assert asked == [
        "https://autoconfig.example.org/mail/config-v1.1.xml?emailaddress=me%40example.org",
        "https://example.org/.well-known/autoconfig/mail/config-v1.1.xml",
        # Thunderbird's ISPDB is asked only the domain.
        "https://autoconfig.thunderbird.net/v1.1/example.org",
    ]


def test_new_accounts_find_their_mail_servers(tmp_path, dav):
    c = client(tmp_path)
    icloud = c.post("/api/accounts", json={"kind": "standard", "email": "me@icloud.com"}).json()
    assert icloud["uses"] == ["calendars", "contacts", "mail"]
    assert (icloud["imap"], icloud["smtp"]) == (
        "imaps://imap.mail.me.com",
        "smtp://smtp.mail.me.com",
    )
    google = c.post("/api/accounts", json={"kind": "google", "email": "me@gmail.com"}).json()
    assert google["imap"] == "imaps://imap.gmail.com"
    ms = c.post("/api/accounts", json={"kind": "microsoft", "email": "me@outlook.com"}).json()
    assert (
        ms["uses"] == ["calendars", "contacts", "mail"]
        and ms["smtp"] == "smtp://smtp.office365.com"
    )
    # Nothing found at the domain: left empty, to be typed.
    other = c.post("/api/accounts", json={"kind": "standard", "email": "me@example.com"}).json()
    assert (other["imap"], other["smtp"]) == ("", "")


def test_mail_addresses_are_checked_and_a_new_one_signs_oauth_out(tmp_path, dav):
    c = client(tmp_path)
    c.post("/api/accounts", json={"kind": "standard", "name": "Work"})
    res = c.patch("/api/accounts/work", json={"imap": "https://imap.example.com"})
    assert res.status_code == 400 and "imaps://imap.example.com" in res.json()["detail"]
    assert c.patch("/api/accounts/work", json={"smtp": "smtps://smtp.example.com"}).is_success
    signed_in_google(c, dav)
    c.patch("/api/accounts/gmail", json={"imap": "imaps://imap.example.com"})
    assert c.get("/api/accounts").json()["accounts"][1]["status"] == "needs_sign_in"


def test_mail_asks_for_each_services_scopes():
    assert "https://mail.google.com/" in oauth.scopes("google", ("mail",))
    assert oauth.scopes("microsoft", ("mail",))[-2:] == [
        "https://outlook.office.com/IMAP.AccessAsUser.All",
        "https://outlook.office.com/SMTP.Send",
    ]


# ── Signing in ──────────────────────────────────────────────────────────────


def mail_account(c, s: MailServers) -> None:
    c.post("/api/accounts", json={"kind": "standard", "email": "me@example.com", "name": "Work"})
    c.patch("/api/accounts/work", json={"uses": ["mail"], **urls(s)})


def test_test_account_signs_in_to_imap_and_smtp(tmp_path, dav, servers):
    c = client(tmp_path, environ={"WORK_PASSWORD": "pw"})
    mail_account(c, servers)
    got = c.post("/api/accounts/work/test").json()
    assert got.pop("said")["id"] == "Connected: {found}."
    assert got == {
        "ok": True,
        "message": "Connected: 3 folders.",
        "calendars": None,
        "address_books": None,
        "folders": 3,
    }
    assert any(x.startswith("imap ") and "LIST" in x for x in servers.said)
    assert "smtp QUIT" in servers.said
    # Nothing was sent.
    assert not any(x.startswith(("smtp MAIL", "smtp DATA")) for x in servers.said)


def test_with_calendars_too_it_says_everything_found(tmp_path, dav, servers):
    c = client(tmp_path, environ={"WORK_PASSWORD": "pw"})
    mail_account(c, servers)
    c.patch(
        "/api/accounts/work",
        json={"uses": ["calendars", "contacts", "mail"], "carddav": "https://dav.test/dav/"},
    )
    got = c.post("/api/accounts/work/test").json()
    assert got["message"] == "Connected: 2 calendars, 1 address book and 3 folders."


def test_a_wrong_password_or_a_missing_address_says_so(tmp_path, dav, servers):
    c = client(tmp_path, environ={"WORK_PASSWORD": "wrong"})
    mail_account(c, servers)
    got = c.post("/api/accounts/work/test").json()
    assert not got["ok"] and "refused the sign-in: [AUTHENTICATIONFAILED]" in got["message"]
    c.patch("/api/accounts/work", json={"smtp": ""})
    assert c.post("/api/accounts/work/test").json()["message"] == (
        "It has no SMTP address for sending its mail."
    )
    c.patch(
        "/api/accounts/work",
        json={"imap": f"imap://127.0.0.1:{_closed_port()}", "smtp": urls(servers)["smtp"]},
    )
    got = c.post("/api/accounts/work/test").json()
    assert got["message"].startswith("Can't reach 127.0.0.1:") and "over IMAP" in got["message"]


def test_a_wrong_smtp_password_is_refused_there(servers):
    auth = Auth("me@example.com", "wrong")
    with pytest.raises(mail.MailError, match="refused the sign-in: 5.7.8 Bad credentials"):
        asyncio.run(mail.check_smtp(urls(servers)["smtp"], auth))


def test_oauth_accounts_sign_in_with_xoauth2(servers):
    auth = Auth(username="me@example.com", token="access-1")
    assert asyncio.run(mail.folder_count(urls(servers)["imap"], auth)) == 3
    asyncio.run(mail.check_smtp(urls(servers)["smtp"], auth))
    assert any("AUTHENTICATE XOAUTH2" in x for x in servers.said)
    assert any(x.startswith("smtp AUTH XOAUTH2") for x in servers.said)


def test_a_server_elsewhere_that_wont_start_tls_gets_no_password(servers, monkeypatch):
    monkeypatch.setattr(mail, "local", lambda host: False)
    auth = Auth("me@example.com", "pw")
    for url in urls(servers).values():
        with pytest.raises(mail.MailError, match="won't start TLS"):
            asyncio.run(mail.check_smtp(url, auth) if "smtp" in url else mail.imap(url, auth))
    assert not any("LOGIN" in x or "AUTH" in x.split()[1:2] for x in servers.said)


def test_on_the_engines_own_host_starttls_is_used_when_offered(servers):
    servers.starttls = True
    with pytest.raises(mail.MailError, match="couldn't start TLS"):
        asyncio.run(mail.imap(urls(servers)["imap"], Auth("me@example.com", "pw")))


def test_the_node_gives_the_folders(tmp_path, dav, servers):
    with client(tmp_path, environ={"WORK_PASSWORD": "pw"}) as c:
        mail_account(c, servers)
        got = one(c, "communication.test_account", {"account": "work"}, "folders", "int")
        assert got["outputs"]["r"] == 3


def _closed_port() -> int:
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]
