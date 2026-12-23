"""Accounts (docs/communication/accounts.md#operations-and-nodes), through the same operations as
Preferences › Connections › Accounts."""

from typing import Any

from ...accounts import KINDS, USES
from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import FIELDS, changes_with

ACCOUNT = "An account's id, from List Accounts"
VARIABLE = (
    "The name of the environment variable holding it, such as WORK_PASSWORD; the value itself "
    "is set as that variable, in Preferences › Environment or with Set Variable"
)


@suggestions("accounts")
async def account_ids(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": a["id"], "label": a["name"], "detail": a["label"]} for a in ops.list_accounts()
    ]


@node("communication.list_accounts", label="List Accounts", category="Communication", cache=False)
class ListAccounts(Node):
    """The accounts on other services JIG reaches calendars, contacts and mail through: each
    one's id, name, kind, email address, what it's used for (uses), its CalDAV and CardDAV
    addresses, its IMAP and SMTP addresses, username, the variables holding its password or
    client secret and whether they're set, whether it's signed in, and status, what it still
    needs (needs_sign_in, no_password, or null). Passwords and tokens are never given."""

    accounts = Output("json")
    ids = Output("json")

    def run(self) -> dict:
        found = self.ctx.ops.list_accounts()
        return {"accounts": found, "ids": [a["id"] for a in found]}


@node(
    "communication.add_account",
    label="Add Account",
    category="Communication",
    side_effects="Adds an account",
    slow=True,
)
class AddAccount(Node):
    """A new account on another service, its servers found from its email address where they
    can be. A Standard account's password is then set as the variable it names (WORK_PASSWORD);
    a Google or Microsoft one needs its client id and Sign In to Account. Outputs its id."""

    kind = Input(
        "enum",
        options=[(k, v.label) for k, v in KINDS.items()],
        default="standard",
        description="The kind of service: standard for any CalDAV, CardDAV, IMAP and SMTP "
        "server, google, or microsoft",
    )
    email = Input(str, description="Its email address, which its servers are found from")
    account_name = Input(
        str, id="name", name="Name", description="Its name; empty names it for its email address"
    )
    account = Output(str)

    async def run(self, kind: str, email: str, name: str) -> dict:
        made = await self.ctx.ops.add_account(kind.strip(), email, name, self.ctx.cause)
        return {"account": made["id"]}


@node(
    "communication.change_account",
    label="Change Account",
    category="Communication",
    side_effects="Changes an account",
)
class ChangeAccount(Node):
    """Change an account: the fields picked as sockets, and Changes, what to set (name; email;
    uses, a list among calendars, contacts and mail; caldav and carddav, its servers'
    addresses; imap and smtp, its mail servers' (imaps://host or imap://host for STARTTLS,
    smtps://host or smtp://host); jmap, its JMAP address (https://host, or its session's URL),
    used for mail in place of both when given; username, empty for its email address; password and
    client_secret, the names of the variables holding them; client_id, from the user's own
    OAuth client). A new client, a new use or a new address signs an OAuth account out. Its id
    and kind stay. Outputs its id."""

    account = Input(str, suggest="accounts", description=ACCOUNT)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="The account's name"),
            Input(str, id="email", default="", description="Its email address"),
            Input(
                "json",
                id="uses",
                default=list(USES),
                description="What it's used for: a list among calendars, contacts and mail",
            ),
            Input(str, id="caldav", name="CalDAV", default="", description="Its CalDAV address"),
            Input(str, id="carddav", name="CardDAV", default="", description="Its CardDAV address"),
            Input(
                str,
                id="imap",
                name="IMAP",
                default="",
                description="Its IMAP address: imaps://host, or imap://host for STARTTLS",
            ),
            Input(
                str,
                id="smtp",
                name="SMTP",
                default="",
                description="Its SMTP address: smtps://host, or smtp://host for STARTTLS on 587",
            ),
            Input(
                str,
                id="jmap",
                name="JMAP",
                default="",
                description="Its JMAP address, https://host or its session's URL, used for mail "
                "in place of IMAP and SMTP when given",
            ),
            Input(str, id="username", default="", description="Empty for its email address"),
            Input(
                str, id="password", default="", description="Its password's variable. " + VARIABLE
            ),
            Input(str, id="client_id", name="Client ID", default="", description="Its client id"),
            Input(
                str,
                id="client_secret",
                default="",
                description="Its client secret's variable. " + VARIABLE,
            ),
        ],
        description=FIELDS,
    )
    out = Output(str, id="account", name="Account")

    def run(self, account: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = self.ctx.ops.change_account(
            account.strip(), changes_with(changes, fields), self.ctx.cause
        )
        return {"account": done["id"]}


@node(
    "communication.remove_account",
    label="Remove Account",
    category="Communication",
    side_effects="Removes an account",
)
class RemoveAccount(Node):
    """Remove an account, signed out. Its password's and client secret's variables stay.
    Outputs its id."""

    account = Input(str, suggest="accounts", description=ACCOUNT)
    out = Output(str, id="account", name="Account")

    def run(self, account: str) -> dict:
        gone = self.ctx.ops.remove_account(account.strip(), self.ctx.cause)
        return {"account": gone["id"]}


@node(
    "communication.test_account",
    label="Test Account",
    category="Communication",
    icon="lucide:plug-zap",
    side_effects="Signs in to the account's servers",
    slow=True,
)
class TestAccount(Node):
    """Whether an account signs in: OK, and Message, how many calendars, address books and mail
    folders it found or what went wrong. It sends the account's password, or its token, to its
    CalDAV, CardDAV, IMAP and SMTP addresses, and sends no mail."""

    account = Input(str, suggest="accounts", description=ACCOUNT)
    out = Output(str, id="account", name="Account")
    ok = Output(bool, name="OK")
    message = Output(str)
    calendars = Output(int)
    address_books = Output(int)
    folders = Output(int)

    async def run(self, account: str) -> dict:
        got = await self.ctx.ops.test_account(account.strip())
        return {
            "account": account.strip(),
            "ok": got["ok"],
            "message": got["message"],
            "calendars": got["calendars"] or 0,
            "address_books": got["address_books"] or 0,
            "folders": got["folders"] or 0,
        }


@node(
    "communication.sign_in_account",
    label="Sign In to Account",
    category="Communication",
    icon="lucide:log-in",
    cache=False,
)
class SignInToAccount(Node):
    """The consent page for a Google or Microsoft account, for the user to open in a browser and
    agree to: the account is signed in once they have. Only the user can agree, so give them the
    address rather than opening it."""

    account = Input(str, suggest="accounts", description=ACCOUNT)
    address = Input(
        str,
        description="JIG's address in the browser the user agrees in, which the service sends "
        "them back to; empty for http://localhost and JIG's port",
    )
    url = Output(str, name="URL")

    def run(self, account: str, address: str) -> dict:
        return {"url": self.ctx.ops.sign_in_account(account.strip(), address)["url"]}
