# Sessions and API tokens

> Status: Implemented (`engine/jig/account/`, `src/lib/app/account/`).

Signing in ([signing-in.md](signing-in.md)) makes a session, which lets a browser in until it's signed out. Scripts use an API token instead. This page covers both: what a session is and how it's checked, signing out, what's open without one, and the tokens.

## Sessions

Signing in makes a session: two secrets of 32 random bytes each, a cookie and the page's key. Each is kept as a SHA-256 hash in `sessions.json` beside `account.json`, with when the session was made and last used, and the browser and address it was made from.

- **The cookie** is `jig_session_<port>`. Cookies don't tell ports apart, so naming it by port keeps two engines on one machine from signing each other out. It's `HttpOnly`, `SameSite=Strict`, `Path=/`, and `Secure` when the request came over HTTPS, a trusted proxy's `X-Forwarded-Proto` included.
- **The page's key** is given in sign-in's and setup's answer (`session_key`), never in a cookie. The editor keeps it in the page's `localStorage` (`jig.session`), which is kept for its origin, its port included, and sends it with every request it makes, as the `X-JIG-Session` header, and on a WebSocket as a second subprotocol, `jig-session.<key>`, beside `jig` (`session-key.ts`). The engine answers the WebSocket with `jig` (`page_key.py`).
- **Why two.** A browser sends a cookie to every port of a name alike, so any other program serving pages on this machine, or on the same address, gets JIG's cookie from the browser and could use it. It never gets the key, which only JIG's own page holds. Sessions made before the key was added have none, so their browsers sign in once more.
- **The cookie alone reads only pictures.** A picture shown by its address (`<img>`, `<video>`, a CSS background) is fetched by the browser with the cookie and no header, so the cookie alone is let in for `GET` of the pictures' paths and nothing else: images and thumbnails, a video's frames and proxies, fonts' files, the pictures of agents, dashboards and chats, backgrounds, previews, contact photos, sites' published pictures, PDF pages as pictures, and from `/api/files/raw` only an image, video or sound, by its extension. Such a read is kept out of JIG's own files, as the print page's is. A message's or an event's page, which a frame would load by its address, is fetched by the editor instead and shown in a sandboxed frame from its text (`srcdoc`), with the same policy as a `<meta>`.
- **A key in the address, for those paths alone.** An `<img>`, a `<video>`, an `<audio>` or a CSS background can't send a header, and a file outside the files folder (the File Browser's Places and their thumbnails, a layout's video, a Sequencer strip's frames, a task's notes) isn't one the cookie alone may read. So the editor puts the key in its address, as `key=` (`shown`, `app/picture-urls.ts`), only for such a path, and the engine takes it for a `GET` or `HEAD` of the paths in the list above and nothing else: never a write, a WebSocket, another endpoint or a token, a `key` named twice or a wrong one is no key, and it's checked as the header is, paired with the cookie's session. The key is a secret of the page's own, so it's kept out of the activity log and the access log, which names each address, and every response says `Referrer-Policy: no-referrer`. A `fetch` sends the header instead.
- **A file's picture is one path, in the files folder.** Such a file picture (a file's own bytes, a PDF's page, a video's thumbnail or frame, a 3D file's thumbnail: each read by a `path`) is read only when its path is named once (a repeated `path` is refused, as the check and the route could read different ones) and is inside the files folder, links followed.
- **Kept across restarts.** Restarting the engine, or `--reload` restarting it on every change while developing, doesn't sign anyone out.
  - A session ends after 30 days unused, or when it's signed out. When it was last used is saved at most every ten minutes.
  - The cookie itself is kept as long as browsers allow (400 days), so the engine decides when the session ends.
  - Any request is a use; an event socket's counts only as it connects. So a [wall display](../../editors/dashboard/wall-display.md) asks the engine once an hour to stay signed in while it's open.
- **Checked on every request and WebSocket**, in the same middleware chain as `access.py`'s checks, after them (`gate.py`): the cookie and the key must be the same session's. A WebSocket without a session is closed with `4401`. The name and origin checks stay. A session cookie is `SameSite=Strict`, but a browser sends it to pages on every port of `localhost` alike, as one site, and the checks keep other sites from a JIG with sign-in turned off. The origin check, by port too, and the page's key are what keep another program's page on this machine out ([deployment/access.md](../deployment/access.md#access)).

### Signing out

**Signing out**, from the JIG menu or Preferences › Account, ends this session.

- **Sign Out Everywhere** ends them all. Its dialog offers to revoke the API tokens too (*Revoke the API tokens too*, `revoke_tokens`), the way back after a session was taken and a token made with it. Revoking them asks for the password and a code again, as Sign Out Other Browsers does; signing out everywhere alone doesn't, since it signs out whoever took a session too.
- **Sign Out Other Browsers** ends every one but this browser's (`keep_this`), with the same offer to revoke the API tokens. It asks for the password and a code again (`password`, `code`; a wrong one is `403` `wrong_password`), as the account's other changes do, so a browser left signed in, or a session taken, can't shut the user's own browsers out. A request without a session to keep (sign-in turned off) ends every session. An API token can't reach it, as it can't reach any of `/api/account/…`.
- Preferences › Account lists the browsers signed in (named from their user agent by the engine, with the address, and when each signed in and was last used), and signs any one out. Signing out another browser asks for the password and a code again (`DELETE /api/account/sessions/{id}` with `password` and `code`), as Sign Out Other Browsers does; signing out this one doesn't.
- Each session ended by another, or by Sign Out Everywhere or Sign Out Other Browsers, is a `session_ended` entry in the [security log](../safeguards/automated-attacks.md#the-security-log), naming the browser that did it.
- Ending a session closes its WebSockets with `4401`, a Terminal's included.
- Signing in again from a browser with a session ends its old one.
- A sign-in from a browser not seen before is told of in the tray and the security log ([New browsers](../safeguards/automated-attacks.md#new-browsers)).
- Changing the password ends every session but the one that changed it, and offers to revoke the API tokens as Sign Out Everywhere does. `jig reset-password` ends them all ([Recovery](account.md#recovery)).

### Open without a session


- the editor's static files (the pages hold no data; everything comes from `/api`);
- `GET /api/account` (whether setup is needed and whether signed in; whether the secrets are locked only signed in);
- the setup and sign-in endpoints;
- OAuth's callback for an account on another service, let in by the one-time `state` it carries ([communication/accounts.md](../../communication/accounts.md#oauth));
- `GET /api/health`, which, signed out, gives only `{"ok": true}`: which build it is would tell anyone which fixes it lacks;
- the sign-in screen's background ([What shows before signing in](signing-in.md#what-shows-before-signing-in)).

Signed out, an address may ask these `GET`s 120 times a minute, then is refused with `429` and `Retry-After` until the minute is over (`throttle.OpenAsks`), counted as sign-in's tries are, an IPv6 address by its /56. This machine's own requests aren't counted.

The print page that Render Layout's own browser opens is let in by a one-time pass in place of a session cookie. It reads only what a page draws, while its render lasts: its job, the layouts, themes and fonts, and its pictures, never the account, the variables, approvals or terminals, nor JIG's own files ([editors/layout-editor/running-and-rendering.md](../../editors/layout-editor/running-and-rendering.md#rendering)).

## API tokens

Scripts and tests reach JIG with a **token** sent as `Authorization: Bearer jig_…`, on requests and WebSocket upgrades alike (`tokens.py`). Preferences › Account makes one with a name, shows it once, and keeps its SHA-256 hash in `account.json`.

Making one asks for the password and a code again, as every change to the account does, and the [security log](../safeguards/automated-attacks.md#the-security-log) records it: a token lasts until it's revoked, so a browser left signed in, or a session taken, mustn't make lasting access with no more than the session. A wrong one counts as a wrong try, and a name that's taken is said before the code is used up. It lists each token's name and when it was made and last used, and revokes one, which asks for the password and a code again too (`DELETE /api/account/tokens/{id}` with `password` and `code`). Names are unique, in any case. When a token was last used is saved at most every ten minutes, as a session's is.

- **Not the account.** A token reaches everything a session does except the account. Every `/api/account/…` path except setup's and sign-in's answers it `403`. So it can't change the password, the authenticator, recovery or tokens, or sign anyone out. A leaked token can be revoked by the user, and can't revoke the user.
- **Not what's the user's alone** ([operations/how-it-works.md](../operations/how-it-works.md#the-exceptions)). These are refused to a token with `403` and the code `session_only`: trusting a signer, signing a package, unlocking a workflow, importing or allowing an asset library that no trusted signer signed (`allow_untrusted`), answering an agent's approval ([ai/tools/approving.md](../../ai/tools/approving.md)), and [Delete Everything](../../library/sharing/defaults.md#delete-everything). A token still imports what a trusted signer signed.
- **Not JIG's own files.** A token is kept out of the config folder, the logs, the key file and the data and cache folders as a run is, on the files API and every other endpoint that takes a path ([account.md](account.md#operations)). So it can't read `account.json`, or write a trusted signer, a token of its own, a workflow's lock or an import's record. A session still reaches them, from the File Browser.
- **Not the secrets.** A token doesn't unlock them; only the password does. Nor is it told their values: `GET /api/environment`, and what a change to a variable answers, give a secret's `value` and `system` as `null` with `hidden: true`. So a token kept in a script doesn't carry them. A workflow it runs can still read one once they're unlocked ([Limits](secrets.md#limits)).
- **Made only with sign-in on.** With it off, anyone who reaches JIG could make one to keep for after it's turned on. So making one answers `409`, and Preferences › Account says why. Those made before are still listed and revoked.
- **Wrong or revoked.** A token that isn't JIG's, or was revoked, is `401`, as no session is. Revoking one closes its WebSockets with `4401`. Tokens last across restarts and `jig reset-password`, and across Sign Out Everywhere and a new password unless those are asked to revoke them. They're 32 random bytes, so wrong ones aren't counted as wrong tries are. But an address that sends 30 wrong ones in ten minutes has its wrong tokens refused for ten minutes, with `429` and `Retry-After` (a WebSocket closes with `1013`, try again later, not `4401`), as a scan ([safeguards/automated-attacks.md](../safeguards/automated-attacks.md#sign-in)). A right token from that address is let in all the same, and so is a browser's session, so a scan from the owner's own address doesn't lock their scripts out.
- **JIG's MCP server takes only a token.** `/mcp` answers a session without one `401`, and the token's name is who's calling ([ai/mcp/jig-as-a-server.md](../../ai/mcp/jig-as-a-server.md)). What it offers is under `/api/account/`, so a token can't change it.
- **JIG's own web nodes are refused with or without one**, as before ([deployment/access.md](../deployment/access.md#access)). And since sessions and tokens are kept hashed, nothing a Python Script or Run Command reads on this machine lets it into JIG's API. It would need a token it was given, or to write one of its own into `account.json` ([Limits](secrets.md#limits)).

### Scratch engines

**Scratch engines set up an account of their own**, as the editor's setup does. `signUp` in `scripts/scratch-env.mjs` reads the setup code from the scratch home's log, works out the authenticator's code, and makes a token with the password and the next step's code.

- The browser suite and `npm run perf` sign their browser in with setup's session, its key put in the page's `localStorage`, and send the token, or the key with the cookie, from their own requests. `npm run model-tools` sends the token.
- `npm run scratch-engine` prints the username, password, authenticator key and token, or with `--setup` leaves setup to do by hand.
- The engine's own tests turn sign-in off (`tests/conftest.py`), except for the account's tests (`test_sessions.py`, `test_tokens.py`). Setting up an account for each of a thousand tests would cost more than it checks.
