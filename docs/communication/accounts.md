# Accounts

> Status: **Implemented** (v0.2): accounts saved beside the model connections; their servers found from an email address; passwords and client secrets as environment variables; OAuth with PKCE for Google and Microsoft; Test Account over CalDAV, CardDAV, IMAP and SMTP; Preferences › Connections › Accounts; and the account nodes. Calendars ([calendar/syncing.md](calendar/syncing.md)), contacts ([contacts.md](contacts.md#address-books)) and mail ([mail/servers-and-syncing.md](mail/servers-and-syncing.md#accounts-and-servers)) use them: mail's IMAP and SMTP addresses are found from the email address, Google and Microsoft sign in to them with XOAUTH2, and Test Account tries both. Microsoft Graph ([below](#microsoft-graph)) reaches a Microsoft account's calendars, contacts and To Do lists, with an access token per resource and Test Account over Graph, behind an adapter the sync loop chooses by the account.

An **account** is how JIG reaches the user's calendars, contacts and mail on another service. It's one place for a service's addresses and sign-in, used by every protocol the service speaks. Accounts are built as model connections are ([ai/models/connections.md](../ai/models/connections.md)), with the same saved list, cards, keys as variables and Test. They're listed apart because they aren't models.

## What an account has

- **A name and an id.** The id is made from its first name and kept through renames, as a connection's is.
- **Its kind** ([below](#kinds)).
- **What it's for:** calendars, contacts and mail, each on or off, among those its kind can do.
- **Its servers:** a CalDAV and a CardDAV address, and an IMAP and an SMTP address ([mail/servers-and-syncing.md](mail/servers-and-syncing.md#accounts-and-servers)); or a JMAP one in place of IMAP and SMTP. They're found from the email address when it's added ([below](#finding-the-servers)), or typed.
- **How it signs in:** a username (its email address unless set) and a password, or [OAuth](#oauth). The password is an **environment variable**, as a connection's key is, named for the account (`WORK_PASSWORD`). It's typed in Preferences and saved as that variable, sealed with the secrets ([architecture/sign-in/secrets.md](../architecture/sign-in/secrets.md#secrets)). So a project can override it ([library/projects.md](../library/projects.md#settings)), and it's never in a node's values, a workflow or the log.
- **Saved** in `settings.json` under `accounts`, beside the connections. Delete Everything removes them.

## Kinds

| Kind | Reaches | Signs in with |
|---|---|---|
| **Standard** | Any server over CalDAV and CardDAV, IMAP and SMTP, or JMAP: Nextcloud, Radicale, Baïkal, Fastmail, iCloud, Stalwart, a mail server of the user's own | A password, or the service's app password (iCloud's, Fastmail's); for JMAP, an API token too |
| **Google** | Google Calendar and Contacts over CalDAV and CardDAV; Gmail over IMAP and SMTP | OAuth |
| **Microsoft** | Outlook and Microsoft 365 mail over IMAP and SMTP; their calendars, contacts and To Do lists, which aren't served over CalDAV or CardDAV, through Microsoft Graph ([below](#microsoft-graph)), so its card has no CalDAV or CardDAV address and refuses one | OAuth |

Each protocol is an adapter behind one interface, as each model service is, so JMAP or Microsoft Graph is one adapter more. Calendars, task lists and address books are synced through one interface (`accounts/syncing.py`), its adapter chosen by the account's kind. The sync loop asks it the same four things whatever the server is ([below](#microsoft-graph)).

## Finding the servers

Add Account takes the email address and the kind, and starts with every use its kind can do.

- **Google's and Microsoft's** servers are always the same.
- **A Standard account's** come from a table of services that don't publish theirs where people sign in (iCloud, Fastmail). Else they come from the domain's `/.well-known/caldav` and `/.well-known/carddav` (RFC 6764). An address is kept where something answers there as a server would: a redirect, which is followed, a sign-in asked for, or the answer itself.
- **Its mail's** are looked for as Thunderbird does ([mail/servers-and-syncing.md](mail/servers-and-syncing.md#accounts-and-servers)).

What isn't found is left empty, and its card opens on that field.

**Test Account** follows CalDAV's and CardDAV's own discovery: the address's principal, its home set, then the calendars or address books in it. For mail it signs in to IMAP and lists the folders, then to SMTP, sending nothing. It says how many it found (*Connected: 2 calendars, 1 address book and 14 folders.*) or what went wrong:

- the server can't be reached;
- it refused the sign-in;
- it isn't a CalDAV or CardDAV server;
- it won't start TLS;
- or the password's variable isn't set.

After a test, its calendars and address books are looked for at once, rather than within the hour. Test Account sends the password, or the token, to the account's addresses, so its node is a side effect, whose calls an agent asks approval for ([ai/tools/approving.md](../ai/tools/approving.md)).

## OAuth

Google and Microsoft refuse passwords from other programs, so their accounts sign in with OAuth 2.0: the authorization code flow, with PKCE.

- **The user's own client.** A service trusts a program it has registered, and a self-hosted JIG can't ship one. So the user registers their own: a Google Cloud project's *Desktop app* client, or a Microsoft Entra app for *Mobile and desktop applications*. They give its client id in Preferences › Connections › Accounts, and for Google its secret too, as a variable named for the account (`GMAIL_CLIENT_SECRET`). Preferences shows the address to add to the client's redirects. The scopes Sign In asks for are delegated permissions, which a work or school tenant's administrator may have to allow for the Entra app.
- **Sign In** opens the service's consent page in a new tab. It asks for what the account is for:
  - Google's calendar, CardDAV and `https://mail.google.com/` scopes;
  - Microsoft's `IMAP.AccessAsUser.All` and `SMTP.Send` for mail, and Graph's `User.Read` with `Calendars.ReadWrite` and `Tasks.ReadWrite` for calendars, or `Contacts.ReadWrite` for contacts;
  - always sign-in and, for Microsoft, offline access.

  It comes back to `/api/accounts/oauth/callback` on the address the window is on, which must be one of the client's redirects. `http://localhost` with any port works for both services' desktop clients; a name on the network is added in their console. The callback is open without a session, since a browser coming back from another site doesn't send JIG's cookie. What lets it in is the `state` it carries, made for that sign-in, kept ten minutes and used once. The tab then says it's signed in.
- **Tokens.** The refresh token is kept in `settings.json` under `account_tokens`, sealed with the data key as the secrets are, and sealed again with a new recovery key. It's never put in the environment, where programs and nodes would see it. Access tokens are kept in memory and renewed a minute before they expire: Google's one for every use, and Microsoft's one per resource ([below](#microsoft-graph)). A new client id, a use added, or a new server address signs the account out, so a token goes only where the user agreed it would.
- **Refused.** A refresh token the service no longer honours signs the account out: *Needs Sign-in*, with a toast and an entry in Info. What uses the account waits until the user signs in again. A new client id, or a use added, signs it out too, since the consent given didn't cover it.

## Preferences › Connections › Accounts

There's a card for each account, as Connections has. Its header shows the name, kind, what it's for, and *Connected* or *Failed* after a test, else *Needs Sign-in* or *No password*. It opens on its settings:

- Name, Email Address, and a switch for each use;
- the CalDAV and CardDAV addresses, and the IMAP and SMTP addresses;
- Username, Password Variable and Password, or Client ID and Client Secret;
- **Sign In** (*Sign In Again* once signed in);
- **Test Account**, which says what it found or what went wrong;
- **Calendars in JIG**: those found on its server, with a switch each ([calendar/syncing.md](calendar/syncing.md));
- **Task lists in JIG**: its calendars of tasks, the same way ([calendar/tasks-over-caldav.md](calendar/tasks-over-caldav.md));
- planned, **Folders in JIG** ([mail/servers-and-syncing.md](mail/servers-and-syncing.md#folders));
- **Remove**.

**Add Account** takes the email address above it and a kind from its menu, finds the servers, and opens the card on the field it still needs.

## Operations and nodes

The logic is the engine's (`engine/jig/accounts/`, `operations/accounts.py`). Over it are `/api/accounts` and the nodes in Communication › Accounts ([architecture/operations/README.md](../architecture/operations/README.md)):

- **List Accounts** gives each account with `left_out`, its calendars switched off (`what` is `tasks` for a task list's, `contacts` for an address book left out).
- **Add Account**.
- **Change Account**: its fields as sockets or Changes.
- **Remove Account**: it's signed out. Its password's variable stays. Its calendars' and address books' copies in JIG go with it.
- **Test Account**: OK, Message, and how many calendars, address books and folders.
- **Sign In to Account** returns the consent page's address, coming back to its Address (empty for `http://localhost` and JIG's port).

Consent is the user's to give, in a browser, so an agent can ask for it but not give it. The callback has no node, and the account is ready once the user has agreed.

## Microsoft Graph

> Status: **Implemented**: signing in, the requests, Test Account and the adapter, then Outlook's calendars, contacts and To Do lists.

Outlook's and Microsoft 365's calendars, contacts and tasks aren't served over CalDAV or CardDAV. So a Microsoft account reaches them through Microsoft Graph's REST API (`https://graph.microsoft.com/v1.0`). Its mail stays on IMAP and SMTP.

Graph is an adapter behind the loop that calendars, address books and task lists already share ([calendar/syncing.md](calendar/syncing.md)). It answers the loop's questions as CalDAV does: what changed, these items, write this one, delete that one. A Graph item's id stands where CalDAV has an href, and its etag where CalDAV has an ETag. What JIG keeps doesn't change: an event's record holds iCalendar and a contact its vCard, made from Graph's JSON and turned back. So the editors, nodes, triggers and backups work as they do.

- **Signing in.** Calendars and contacts are uses of the Microsoft kind. They ask for Graph's scopes ([OAuth](#oauth)) beside mail's; tasks come with calendars, as CalDAV's do. Microsoft gives an access token for one resource at a time. So the code is redeemed for the first use's resource, and the refresh token is exchanged for one token per resource, each asking for that resource's scopes alone: `outlook.office.com` for IMAP and SMTP, `graph.microsoft.com` for Graph. Each is kept in memory and renewed as Google's is. A use added signs the account out. Its token goes to Graph only: the account takes no CalDAV or CardDAV address, and one typed before is dropped when the accounts load.
- **Requests** read a collection whole by `@odata.nextLink`, followed only while it stays on `graph.microsoft.com`.
  - They wait out `Retry-After`, Graph's throttling (429, or 503 and 504), up to two minutes and five tries, then say Graph is busy. Without `Retry-After`, each wait doubles.
  - A failure gives the request and Graph's error code and message.
  - Many items are read twenty to a request (`$batch`, each named by its place, since Outlook's ids can differ by case alone). One throttled within the batch is asked again once its wait has passed.
- **A change made in JIG** is a PATCH of the fields that differ from the server's copy. The copy is read first and turned into iCalendar the same way, so what Outlook has that JIG doesn't use, an HTML body among it, is left alone on the server.
  - A new item is a POST, and Graph names it. When its next requests (its extension, occurrences or photo) are refused, it's kept where it was made, still to send, so the next sync finishes it rather than making it twice.
  - An item whose version moved since JIG read it is a conflict, which keeps the server's copy as CalDAV's does. The PATCH also carries the server's etag in `If-Match`.
  - Attendees are shown and never sent, so a change invites no one.
- **Test Account** asks for `/me`, then counts calendars and To Do lists as they're found, so a refusal shows. For contacts it counts the default contacts and each contact folder: *Connected: 3 calendars, 1 task list and 2 address books.*
- **What has no place** in Outlook stays in JIG, as a task's assignee does over CalDAV: a second reminder, a fourth email address, a label of the user's own. Info says so once per item. A repeat rule Outlook can't hold is refused when it's saved in a Microsoft calendar, saying why.
- **Tried** against `tests/graph_server.py`, a fake Graph that pages, throttles and keeps etags and delta links as Graph does, and against a real Outlook.com account.

| Graph | In JIG |
|---|---|
| `/me/calendars` | Calendars, with their colours; one that `canEdit` doesn't allow can't be changed in JIG |
| Events | iCalendar: subject, body (its text, the HTML kept), start and end with their zones, all day, location, attendees and organizer (shown, not invited), `showAs` as TRANSP, `sensitivity` as CLASS, categories, the one reminder as a VALARM. Zones are Windows' names (`Eastern Standard Time`), read and written through CLDR's `windowsZones` table, kept as data; repeats are `patternedRecurrence` as an RRULE, with exceptions and cancelled occurrences |
| `/me/contacts` and `/me/contactFolders` | Address books: the default folder, which the folders' list leaves out, as *Contacts*, then each folder |
| Contacts | vCard 3.0: the name shown, given and family names, up to three email addresses, phones (one mobile, any home and business), a home, business and other address, organization and job title, birthday (year 1604 for one without its year), notes, one website, categories as groups, the photo by `/photo/$value` |
| `/me/todo/lists` | Task lists, under Task lists in JIG as CalDAV's are; flagged email's can only be read |
| To Do's tasks | VTODO: title, notes (an HTML body read as its text, and kept), due (a day, or a time on the user's clock), status by category (`notStarted` planned and open, `inProgress` active, `completed` done and cancelled; `waitingOnOthers` and `deferred` read as active and planned), importance (high critical and high, normal medium and none, low low), categories as tags, completed. JIG's own status, priority, UID and parent go in an open extension, `ca.jig.task`, each believed while To Do's own field agrees |

### Finding changes

**Calendars.** A calendar's changes are found by comparing every event's changeKey, as CalDAV's ETags are compared on a server without sync tokens. Graph's delta for events is calendarView's, which needs a window of time and gives each occurrence rather than the series, so it isn't used.

- Exchange keeps a series' changed occurrences in the series, so changing one moves the series' changeKey. The series is then read again with its `exceptionOccurrences` and `cancelledOccurrences`, which become VEVENTs with a RECURRENCE-ID, and EXDATEs.
- A series that can't be read again this way waits for the next sync, rather than coming in without them.
- An occurrence changed or cancelled in JIG is found among the series' instances by its day, and changed or deleted there.
- Two thousand events come in about three seconds the first time, and a sync with nothing changed takes a third of a second.

**Contacts and tasks.** Contact folders and To Do lists find their changes by delta query. The delta link is kept as a sync token is; when it's forgotten, the sync starts again.

- A contact comes whole, and its photo is asked for apart. A contact's change also sends `displayName`, which Graph otherwise remakes.
- To Do's delta takes no query, so each task changed is read again with its extensions.
- To Do has no subtasks, so a subtask in JIG is a task of its own there, with its parent in the extension. Its steps, reminders and repeats are left alone.
- Two thousand contacts or tasks come in about a second and a half.

## Open questions

- **JMAP for calendars and contacts** (JMAP Calendars is still an Internet-Draft), as mail has it ([mail/servers-and-syncing.md](mail/servers-and-syncing.md#jmap)).
- **DNS SRV records** (RFC 6764's `_caldavs._tcp`), for a domain that publishes them without `/.well-known/` addresses; the engine has no DNS client for them yet.
- **An account per project**: whether a project lists accounts as it lists other things, or only overrides their passwords.
