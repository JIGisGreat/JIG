# Automated attacks

> Status: Implemented (`account/throttle.py`, `account/gate.py`, `account/browsers.py`, `security.py`, `sites/inbound.py`, `operations/forms.py`, `access.py`; the editor's `app/account/`, `editors/info/security-log.svelte.ts`).

Someone else using a JIG: a script guessing its password, flooding a site's forms, or reading what crosses the network. This page covers sign-in held against scripted guessing, the public server's forms limited, the security log that records what matters, a browser not seen before told of, and the warning when JIG is reached over plain HTTP.

## Sign-in

**Every way in is counted.** Each way to prove who you are shares one count of wrong tries ([sign-in/signing-in.md](../sign-in/signing-in.md#wrong-tries)): the sign-in page and the API's `POST /api/account/sign-in` (they're one endpoint), recovery codes in place of the authenticator's code, setup's code, unlocking the secrets, and every change that asks for the password and a code again (the password, the authenticator, recovery, making an API token, Sign Out Other Browsers, Delete Everything). JIG has no PINs.

**Per address and from everywhere.** Each has both limits, as the sign-in page decided:

| Limit | What happens |
|---|---|
| An address's third wrong try in an hour | Each next one waits, from 5 seconds, tripling up to 5 minutes |
| Ten from an address in a day | It's refused for six hours |
| Twenty from every address together in an hour | Addresses that haven't signed in before take turns, one checked try every 30 seconds among them all |
| Sixty from every address together in a day | The same turns, against a slow spread from many addresses that never reaches twenty in an hour |

So a script with one address gets a few dozen guesses a day, and one with a fresh address for every guess gets one a turn, at most 2,880 a day, against a password and a six-digit code that changes every 30 seconds, sent together. The owner, from an address they've signed in from before, never takes turns, so no flood from elsewhere keeps them out; from a new address they're checked on their turn.

**API tokens.** A token is 32 random bytes, so guessing one is hopeless and a wrong one isn't counted with the wrong tries: a flood of them can't lock the owner out. But a flood of them is a scan, so:

- An address that sends 30 wrong tokens in ten minutes has its wrong tokens refused for ten minutes, with `429` and `Retry-After` (on a WebSocket, a close with `1013`, try again later, which the editor retries, not `4401`, which signs it out). The token is looked up first: a right one from that address is let in, as a request without a token, a browser's session, is, so a scan from the owner's own address can't lock their scripts out.
- Wrong tokens from every address together, 300 in an hour, are told of in the security log, once an hour.
- The count is cheap and bounded: each request costs the same however many addresses have sent wrong tokens, and at most 100,000 addresses are remembered, the one seen longest ago forgotten first.

A session's cookie is 32 random bytes too. One that's ended is what a browser sends after signing out, so a wrong cookie is never counted: it's answered `401` and the sign-in page shows.

**Tested by script.** The engine's tests guess as a script would: one address as fast as it's answered for a day, a fresh address for every guess for a day, a slow spread under the hour's limit, and wrong tokens from one address and many (`test_throttle.py`, `test_security_log.py`). `npm run attacks` guesses at a running engine over HTTP too, from many addresses and from one that makes up `X-Forwarded-For` ([checking.md](checking.md#the-attack-script)).

## Forms

A published page's [Form](../../library/sites/forms.md#forms) is the one way a visitor reaches JIG, so its limits are a site's defence against a flood. What the public server takes:

| Limit | At most |
|---|---|
| A submission's body | 64 KB, a line 1,000 characters and a text 10,000 |
| From one visitor to a site | 5 in ten minutes |
| Visitors to a site | 100 in an hour; one counted already is still taken |
| One form | 100 in an hour, from however many visitors |
| One site | 1,000 in a day |
| Waiting for the engine to take | 1,000 a site |
| Kept in a site's submissions table | 10,000 |

A visitor is an address, or an IPv6 address's /64 for their own limit. The site's count of visitors uses the /56 instead, the network a home is usually given, so one home with many /64s of its own is one visitor there, not many that fill the site's hundred; the trade-off is that a /56 shared by several households (some providers give one to a building) counts as one. A submission past a limit is sent back to its page to say it wasn't sent, with no reason a bot could learn from.

**A site's submissions are capped.** Once its table keeps 10,000 records (`forms.MOST_KEPT`), the engine marks the site's inbox full and takes no more:

- **The visitor** sending a form is answered `503` with a plain page: *This site isn't taking forms just now. Please try again later.*
- **The owner** is told once, in Info at warning level and in the tray: *“Blog”'s forms are full*, saying it keeps 10,000 and takes no more until some are deleted from its submissions table.
- **What was waiting** stays in the inbox, not lost, and a site found full is looked at once in a pass, however many wait. Every 30 seconds the engine looks at a full site's table again; once it's 1,000 under the cap, so a deletion or two at it doesn't tell the owner over and over, it unmarks the site, takes what waited and says in Info that it takes forms again.

## The security log

**What matters to who's using JIG, kept apart.** Each of these is an entry of its own, with its kind (`security`), a line of `security.jsonl` in the logs folder (`security.py`) and a line of `jig.log` for whoever's at the machine:

| Kind | When |
|---|---|
| `signed_in` | A sign-in, with its address and browser ("Firefox on Linux") |
| `new_browser` | A sign-in from a browser not seen before, a warning ([below](#new-browsers)) |
| `wrong_tries` | An address's third wrong try in an hour |
| `blocked` | An address blocked after ten |
| `many_wrong_tries` | Every address's wrong tries reaching twenty in an hour, or sixty in a day |
| `wrong_tokens` | An address refused for wrong API tokens (three entries an hour for an address, then one count an hour), or 300 from every address in an hour |
| `token_made`, `token_revoked` | An API token made or revoked, by its name |
| `session_ended` | A browser signed out by another, or by Sign Out Everywhere or Sign Out Other Browsers, naming the browser that did it ([sign-in/sessions.md](../sign-in/sessions.md#sessions)) |
| `password_changed` | The password changed |
| `signer_trusted` | A key trusted to sign packages, with its fingerprint |
| `mcp_trusted`, `mcp_untrusted` | An MCP server trusted or no longer trusted, by its name ([untrusted-content.md](untrusted-content.md#trusted-mcp-servers)) |
| `secrets_unlocked` | The secrets going from locked to unlocked, by whichever way: signing in, the unlock bar, a change that asks for the password, or the key file at start. Not when they were unlocked already, nor at setup |
| `limit_met`, `limit_answered` | A run paused at a limit on what goes out, and the user's Go On or Stop, by the run's name ([what-goes-out.md](what-goes-out.md#a-run-that-looks-like-an-attack)) |
| `limits_changed` | The limits on what goes out raised or lowered, each from and to ([what-goes-out.md](what-goes-out.md#the-limits)) |
| `plain_http` | The first request from another machine over plain HTTP since the engine started ([below](#https)) |

Each wrong try is still a warning of its own in JIG's log, with its address, as before; the security log has the bursts.

**In Info**, the header's source has **Security** beside JIG and the containers ([editors/info.md](../../editors/info.md#sources)). It shows the security log, newest at the bottom, with the same kinds filter and search: what the engine's endpoint gives (read back from `security.jsonl`, so it lasts across restarts), then each entry as it happens, which the engine sends only to a signed-in browser's event socket. Its entries are in no other log: not JIG's log (`/api/log`, Info's JIG source, the event socket's hello), nor the activity records and the node that reads them, which tokens and agents can read.

**No one but the engine writes it.** No node or operation adds to it, changes it or clears it. Info's Clear Log empties JIG's log and leaves the security log. `GET /api/account/security-log` reads it, a session's alone, as the rest of the account is: a token can't, and a token's event socket is sent none. A change to the user's data that is also in it, a signer trusted, keeps its record in the activity log as every operation has one.

**A flood can't push out what matters.** The engine keeps the last 1,000 entries and, apart, the last 300 of the bursts (wrong tries, blocks, wrong tokens, runs paused at a limit and their answers), so a scan from many addresses leaves the sign-ins, tokens, signers, unlocks and password changes where they were. A file past 2 MB is rewritten to what's kept, while running as well as at start, through a temporary file that replaces it, and a huge one is read from its end only.

## New browsers

**A browser is known by a cookie of its own**, `jig_browser_<port>`, 32 random bytes kept as their hash in the config folder's `browsers.json` (`browsers.py`). It's given at its first sign-in, or at setup, and outlasts its sessions: signing out doesn't forget it. The 200 browsers that signed in last are kept.

**A sign-in from a browser without one** is a new browser's. Only the editor's page counts as a browser: its sign-in comes with its tab's header or the browser's cookie, and only it is given the cookie and a record. A script that signs in through the API, with neither, is given no cookie or record, so it doesn't push real browsers out of the 200 kept; but every sign-in of its is told of as a new browser's is, *Signed in from a script, without a browser*, since a session made that way is as good as a browser's. A new browser's sign-in is:

- a `new_browser` warning in the security log, naming the browser and address;
- a notification in the tray ([editors/window/tray.md](../../editors/window/tray.md#the-notifications)): *Signed in from a new browser*, then which, from where, and that if it wasn't you, to sign it out in Preferences › Account and change the password.

Setup's browser is known from setup on, so the first sign-in isn't told of. A browser that clears its cookies is new again, which errs the safe way.

## HTTPS

**Over plain HTTP from another machine,** the password, the codes, the session's cookie and everything JIG shows cross the network readable. JIG says so in four places:

- **At start, in the console** and `jig.log`: listening on an address other than this machine's (`--host 0.0.0.0`, `JIG_HOST`), the warning JIG gives about who can reach it adds that a browser elsewhere reaching it over plain HTTP sends everything unencrypted, and to put a reverse proxy with HTTPS in front and keep JIG on `127.0.0.1` (in a container, to publish the port on `127.0.0.1` only). It's one warning, so a container's start isn't told twice ([deployment/access.md](../deployment/access.md#from-a-phone)).
- **On the sign-in page and on setup's**, before anything's typed: *This connection isn't encrypted: the password and code you type cross the network readable. Reach JIG over HTTPS instead.*
- **In the window**, a bar over it while signed in, as the locked bar is: *This connection isn't encrypted…*, with **Later**, which hides it until the page loads again. It isn't shown on a wall display. And in the security log, once a start (`plain_http`).

**What counts** (`access.unencrypted`): a request whose scheme is `http` or `ws`, from a client at another machine's address, to a host name that isn't this machine's.

- **Behind a reverse proxy that ends TLS**, its `X-Forwarded-Proto: https` makes the scheme `https`, when it's a proxy JIG believes (on this machine, or in `JIG_TRUSTED_PROXIES`). So nothing is warned of.
- **A browser on `localhost`** isn't warned of, whatever the client's address: in Docker, the published port on `127.0.0.1` reaches JIG from the network's gateway, and an SSH tunnel is encrypted already.
- **A proxy JIG doesn't believe** looks like plain HTTP from the proxy's address, which is warned of: name it in `JIG_TRUSTED_PROXIES`.

## Departures

| Common practice | JIG | Why |
|---|---|---|
| Accounts locked after a few wrong tries | Addresses slowed, then blocked; addresses not seen before take turns | Locking the one account would let anyone lock the owner out |
| A new device emailed about | A notification in the tray and the security log | JIG has no mail of its own to send, and reports nothing to anyone |
| Rate limits configurable | Fixed in the code | A workflow or an agent mustn't be able to raise them |
