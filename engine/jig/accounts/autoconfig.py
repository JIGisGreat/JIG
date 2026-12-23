"""Finding an account's IMAP and SMTP servers from its email address
(docs/communication/mail/servers-and-syncing.md#accounts-and-servers), as Thunderbird does: Google's
and Microsoft's are fixed; a Standard account's come from a table of services, else the domain's own
autoconfig (`autoconfig.<domain>`, then its `/.well-known/` address), else Thunderbird's ISPDB,
which is asked only the domain. A server reached without TLS is never offered."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from urllib.parse import quote

from . import http

GOOGLE = {"imap": "imaps://imap.gmail.com", "smtp": "smtps://smtp.gmail.com"}
MICROSOFT = {"imap": "imaps://outlook.office365.com", "smtp": "smtp://smtp.office365.com"}

# Services whose servers the lookups below don't find, or find slowly, by domain.
KNOWN: dict[str, dict[str, str]] = {
    **dict.fromkeys(
        ("icloud.com", "me.com", "mac.com"),
        {"imap": "imaps://imap.mail.me.com", "smtp": "smtp://smtp.mail.me.com"},
    ),
    **dict.fromkeys(
        ("fastmail.com", "fastmail.fm"),
        {
            "imap": "imaps://imap.fastmail.com",
            "smtp": "smtps://smtp.fastmail.com",
            "jmap": "https://api.fastmail.com/jmap/session",
        },
    ),
    **dict.fromkeys(("gmail.com", "googlemail.com"), GOOGLE),
}

ISPDB = "https://autoconfig.thunderbird.net/v1.1/"

# Each protocol's scheme for a socket type, and the port it has unless given.
SCHEME = {
    ("imap", "SSL"): ("imaps", 993),
    ("imap", "STARTTLS"): ("imap", 143),
    ("smtp", "SSL"): ("smtps", 465),
    ("smtp", "STARTTLS"): ("smtp", 587),
}


def where(email: str) -> list[str]:
    """The addresses asked, in order, for an email address's domain."""
    domain = email.rpartition("@")[2].strip().lower()
    return [
        f"https://autoconfig.{domain}/mail/config-v1.1.xml?emailaddress={quote(email.strip())}",
        f"https://{domain}/.well-known/autoconfig/mail/config-v1.1.xml",
        f"{ISPDB}{quote(domain)}",
    ]


def read(xml: bytes, email: str) -> dict[str, str]:
    """The IMAP and SMTP addresses in an autoconfig file (Thunderbird's clientConfig), each the
    first it lists over TLS."""
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return {}
    local, _, domain = email.strip().rpartition("@")
    found: dict[str, str] = {}
    for tag, protocol in (("incomingServer", "imap"), ("outgoingServer", "smtp")):
        for s in root.iter(tag):
            if s.get("type") != protocol or protocol in found:
                continue
            host = (s.findtext("hostname") or "").strip()
            host = host.replace("%EMAILDOMAIN%", domain).replace("%EMAILLOCALPART%", local)
            scheme = SCHEME.get((protocol, (s.findtext("socketType") or "").strip().upper()))
            if not host or scheme is None or "%" in host:
                continue
            try:
                port = int((s.findtext("port") or "").strip() or scheme[1])
            except ValueError:
                continue
            found[protocol] = f"{scheme[0]}://{host}" + ("" if port == scheme[1] else f":{port}")
    return found


async def discover(email: str) -> dict[str, str]:
    """The IMAP and SMTP addresses for a Standard account's email address, where they can be
    found: the first lookup that gives both, else what one gave."""
    domain = email.rpartition("@")[2].strip().lower()
    if not domain:
        return {}
    if domain in KNOWN:
        return dict(KNOWN[domain])
    best: dict[str, str] = {}
    async with http.client(follow_redirects=True) as c:
        for url in where(email):
            try:
                res = await c.get(url)
            except http.FAILED:
                continue
            if res.status_code != 200:
                continue
            got = read(res.content, email)
            if len(got) == 2:
                return got
            best = best or got
    return best
