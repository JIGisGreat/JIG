"""IMAP and SMTP as far as accounts need them
(docs/communication/mail/servers-and-syncing.md#accounts-and-servers): a server's address as a URL,
and signing in to it over TLS with a password or XOAUTH2, which Test Account does and the mail sync
(F11b) and sending (F11d) build on, and sending a message.

An address is `imaps://host` (TLS from the start, 993) or `imap://host` (STARTTLS, 143), and
`smtps://host` (465) or `smtp://host` (STARTTLS, 587); a port given wins. A server that won't
start TLS is refused, so a password never crosses the network in the clear, unless it's on the
engine's own host (a bridge such as Proton Mail Bridge), whose certificate, its own, isn't
checked either: on the loopback there's nothing between them to guard against."""

from __future__ import annotations

import asyncio
import ipaddress
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Literal
from urllib.parse import urlsplit

import aioimaplib
import aiosmtplib

from .. import web
from ..messages import Said
from .dav import Auth

# Each scheme's protocol, how TLS starts, and its usual port.
SCHEMES: dict[str, tuple[str, Literal["tls", "starttls"], int]] = {
    "imaps": ("imap", "tls", 993),
    "imap": ("imap", "starttls", 143),
    "smtps": ("smtp", "tls", 465),
    "smtp": ("smtp", "starttls", 587),
}
# How long connecting, and each command, may take.
TIMEOUT = 20.0


class MailError(Said, Exception):
    pass


@dataclass(frozen=True)
class Server:
    protocol: str
    host: str
    port: int
    tls: Literal["tls", "starttls"]

    @property
    def local(self) -> bool:
        return local(self.host)


def local(host: str) -> bool:
    """Whether `host` is the engine's own: `localhost` or a loopback address."""
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def server(url: str, protocol: str) -> Server:
    """The server an address names, for `protocol` (imap or smtp); MailError for one that isn't
    its URL."""
    example = f"{protocol}s://{protocol}.example.com"
    try:
        parts = urlsplit(url.strip())
        port = parts.port
    except ValueError as e:
        raise MailError(
            "the {protocol} address is a URL, such as {example}", protocol=protocol, example=example
        ) from e
    found = SCHEMES.get(parts.scheme)
    if found is None or found[0] != protocol or not parts.hostname or parts.path not in ("", "/"):
        raise MailError(
            "the {protocol} address is a URL, such as {example}", protocol=protocol, example=example
        )
    return Server(protocol, parts.hostname, port or found[2], found[1])


def _context(s: Server) -> ssl.SSLContext:
    context = ssl.create_default_context()
    if s.local:
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
    return context


def _where(s: Server) -> str:
    return f"{s.host}:{s.port}"


def _address(s: Server) -> str:
    """The server as an address, for the limits on what goes out: inside a run, signing in
    counts as a node's web request does (docs/architecture/safeguards/what-goes-out.md#what-counts),
    a refused password as a refusal and a server that can't be reached as a failed connection."""
    host = f"[{s.host}]" if ":" in s.host else s.host
    return f"{s.protocol}://{host}:{s.port}/"


def _said(lines: list[bytes]) -> str:
    """What a server said, in a line of words."""
    text = b" ".join(x for x in lines if x).decode("utf-8", "replace").strip()
    return text[:200] or "nothing"


# ── IMAP ────────────────────────────────────────────────────────────────────


async def _starttls(c: aioimaplib.IMAP4, s: Server) -> None:
    """TLS on a connection that started without it; refused when the server won't, unless it's
    on the engine's own host."""
    p = c.protocol
    assert p is not None
    if "STARTTLS" not in p.capabilities:
        if s.local:
            return
        raise MailError(
            "{where} won't start TLS, so JIG won't send it your password", where=_where(s)
        )
    loop = asyncio.get_running_loop()
    got = await asyncio.wait_for(
        p.execute(aioimaplib.Command("STARTTLS", p.new_tag(), loop=loop)), TIMEOUT
    )
    if got.result != "OK":
        raise MailError(
            "{where} couldn't start TLS: {said}", where=_where(s), said=_said(got.lines)
        )
    assert isinstance(p.transport, asyncio.Transport)
    p.transport = await asyncio.wait_for(
        loop.start_tls(p.transport, p, _context(s), server_hostname=s.host), TIMEOUT
    )
    # What it can do is asked again, as what it said before TLS can't be trusted.
    await asyncio.wait_for(p.capability(), TIMEOUT)


async def imap(url: str, auth: Auth) -> aioimaplib.IMAP4:
    """A connection to the IMAP server at `url`, signed in. Close it with `aioimaplib`'s
    `logout()`."""
    s = server(url, "imap")
    async with web.going_out(_address(s)) as going:
        c = (
            aioimaplib.IMAP4_SSL(s.host, s.port, timeout=TIMEOUT, ssl_context=_context(s))
            if s.tls == "tls"
            else aioimaplib.IMAP4(s.host, s.port, timeout=TIMEOUT)
        )
        try:
            await c.wait_hello_from_server()
            if s.tls == "starttls":
                await _starttls(c, s)
            assert c.protocol is not None
            got = await asyncio.wait_for(
                c.protocol.xoauth2(auth.username, auth.token)
                if auth.token
                else c.protocol.login(auth.username, auth.password),
                TIMEOUT,
            )
        except MailError:
            _drop(c)
            raise
        except (OSError, TimeoutError, aioimaplib.AioImapException) as e:
            _drop(c)
            going.failed()
            raise MailError(
                "Can't reach {where} over IMAP ({type})", where=_where(s), type=type(e).__name__
            ) from e
        if got is None or got.result != "OK":
            _drop(c)
            going.answered(401)
            said = _said(got.lines) if got is not None else "nothing"
            raise MailError("{where} refused the sign-in: {said}", where=_where(s), said=said)
        going.answered(200)
    return c


def _drop(c: aioimaplib.IMAP4) -> None:
    transport = c.protocol.transport if c.protocol else None
    if transport is not None:
        transport.close()


async def folder_count(url: str, auth: Auth) -> int:
    """How many folders the account has on its IMAP server: signs in, lists them, signs out."""
    c = await imap(url, auth)
    try:
        got = await c.list('""', "*")
        if got.result != "OK":
            raise MailError(
                "{url} wouldn't list the folders: {said}", url=url, said=_said(got.lines)
            )
        # Each folder is a line of its own; the last says the command is done.
        return sum(1 for line in got.lines if line.startswith(b"("))
    except (OSError, TimeoutError, aioimaplib.AioImapException) as e:
        raise MailError("{url} stopped answering ({type})", url=url, type=type(e).__name__) from e
    finally:
        try:
            await c.logout()
        except (OSError, TimeoutError, aioimaplib.AioImapException):
            _drop(c)


# ── SMTP ────────────────────────────────────────────────────────────────────


async def smtp(url: str, auth: Auth) -> aiosmtplib.SMTP:
    """A connection to the SMTP server at `url`, signed in. Close it with `quit()`."""
    s = server(url, "smtp")
    c = aiosmtplib.SMTP(
        hostname=s.host,
        port=s.port,
        use_tls=s.tls == "tls",
        start_tls=False,
        tls_context=_context(s),
        timeout=TIMEOUT,
    )
    async with web.going_out(_address(s)) as going:
        try:
            await c.connect()
            if s.tls == "starttls":
                await c.ehlo()
                if c.supports_extension("starttls"):
                    await c.starttls()
                elif not s.local:
                    raise MailError(
                        "{where} won't start TLS, so JIG won't send it your password",
                        where=_where(s),
                    )
            if auth.token:
                await c.auth_xoauth2(auth.username, auth.token)
            else:
                await c.login(auth.username, auth.password)
        except MailError:
            c.close()
            raise
        except aiosmtplib.SMTPAuthenticationError as e:
            c.close()
            going.answered(401)
            raise MailError(
                "{where} refused the sign-in: {message}", where=_where(s), message=e.message
            ) from e
        except (OSError, TimeoutError, aiosmtplib.SMTPException) as e:
            c.close()
            going.failed()
            raise MailError(
                "Can't reach {where} over SMTP ({type})", where=_where(s), type=type(e).__name__
            ) from e
        going.answered(200)
    return c


async def check_smtp(url: str, auth: Auth) -> None:
    """Signs in to the SMTP server at `url`, sending nothing."""
    c = await smtp(url, auth)
    try:
        await c.quit()
    except (OSError, TimeoutError, aiosmtplib.SMTPException):
        c.close()


async def send(url: str, auth: Auth, message: EmailMessage, sender: str) -> list[str]:
    """Sends a message through the SMTP server at `url`, to its To, Cc and Bcc (Bcc isn't sent
    in it). Returns the recipients the server refused while taking it for the others; MailError
    when it took it for none."""
    c = await smtp(url, auth)
    try:
        refused, _ = await c.send_message(message, sender=sender)
        return sorted(refused)
    except aiosmtplib.SMTPRecipientsRefused as e:
        who = ", ".join(r.recipient for r in e.recipients)
        raise MailError("The server refused the recipients: {who}", who=who) from e
    except aiosmtplib.SMTPResponseException as e:
        raise MailError(
            "The server refused the message: {code} {message}", code=e.code, message=e.message
        ) from e
    except (OSError, TimeoutError, aiosmtplib.SMTPException) as e:
        raise MailError("The server stopped answering ({type})", type=type(e).__name__) from e
    finally:
        try:
            await c.quit()
        except (OSError, TimeoutError, aiosmtplib.SMTPException):
            c.close()


async def test(imap_url: str, smtp_url: str, auth: Auth) -> int:
    """Test Account's for mail: signs in to both servers, and says how many folders."""
    if not imap_url:
        raise MailError("It has no IMAP address for its mail.")
    if not smtp_url:
        raise MailError("It has no SMTP address for sending its mail.")
    folders = await folder_count(imap_url, auth)
    await check_smtp(smtp_url, auth)
    return folders
