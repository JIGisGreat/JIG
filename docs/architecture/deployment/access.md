# Access

> Status: Implemented (`access.py`, `bodies.py`).

JIG answers only to the names it knows, takes changes only from its own pages, and asks everyone to sign in. This page covers those checks, how big a request may be, how what it serves is kept from running as its pages or in other sites' frames, reaching JIG at a domain name or behind a proxy, and reaching it from a phone.

## Access

A browser on this machine reaches JIG. The risk is other websites using it, signed in or not, since sign-in can be off. The engine (`access.py`, middleware on every request and WebSocket) closes the two ways they can:

- **It answers only to names it knows.** A website can make its own name resolve to `127.0.0.1` (DNS rebinding), and the browser then treats JIG as part of that site. But the browser still sends the site's name as `Host`. So the engine answers only:
  - loopback names (`localhost`, `127.0.0.1`, `[::1]`);
  - the address it listens on, when that's a specific one;
  - the names in `JIG_ALLOWED_HOSTS`.

  Anything else gets a 403 saying which name was used and how to allow it. So does a `Host` with a user's name in it (`evil.com@localhost`), which neither a browser nor a proxy sends.
- **It takes changes only from its own pages.** Any page can send a form or open a WebSocket to `127.0.0.1`, and the browser names the page in `Origin`. Requests that change something (anything but `GET`, `HEAD` and `OPTIONS`) and WebSockets (the run streams, events and the Terminal) are taken only from JIG's own pages. That means an `Origin` that is one of:
  - the scheme, name and port the request was sent to (as `Host` and the proxy's `X-Forwarded-Proto` give them);
  - the dev server's (`JIG_DEV_EDITOR`, while developing);
  - a name in `JIG_ALLOWED_HOSTS`, on JIG's own port: the one the request was sent to, the one JIG listens on, or over HTTPS 443, the proxy's.

  A name alone isn't enough, as every other program serving pages on this machine is on `localhost` too, on another port. Requests with no `Origin` don't come from a web page (scripts, `curl`), so they're answered.

**It refuses its own web nodes.** This closes a way in from inside. The Web nodes mark every request they send (`JIG-Node-Request`, which no header they're given can drop), as do MCP's requests to a server at an address ([ai/mcp/servers.md](../../ai/mcp/servers.md#servers)). The engine refuses any request so marked, whatever name it uses ([nodes/web.md](../../nodes/web.md)). Without that, a workflow or an agent could use JIG's API to do what its nodes don't let it, such as answer its own approvals.

**Behind a domain name.** To reach JIG at a name (a real domain through a reverse proxy, or a local one such as `jig.local` in `/etc/hosts`), add it to `JIG_ALLOWED_HOSTS`, with names separated by commas or spaces.

- Everything works there, the Terminal included. A proxy can pass the name on as `Host` or not, since `Origin` carries it either way.
- Given without a port (`jig.local`), a name's pages count only on JIG's own port, as [above](#access) says: another program serving pages on the same name, a router's or a container's on another port, isn't JIG's page. Given with a port (`jig.local:8443`), they count only on that port; list a name more than once for more ports.
- `*` turns the checks off, for a proxy that does its own.
- Over plain HTTP at a name other than `localhost`, browsers hold back a few features from any site. JIG works, but a page can't read the clipboard (the Terminal's Paste menu item; Ctrl+Shift+V still pastes). So prefer HTTPS for a name you use often.
- A name only makes JIG answer to it. Sign-in is what keeps others out.

**Behind a proxy**, every request comes from the proxy's address. A proxy on this machine is believed about the client's address (`X-Forwarded-For`). One on another machine or in another container goes in `JIG_TRUSTED_PROXIES`, which is read from the system's environment only, never Preferences. In Docker, a proxy on the host comes from the Docker network's gateway, so name it or Docker's networks (`172.16.0.0/12`). That way sign-in's waits and blocks fall on each client rather than on everyone ([sign-in/signing-in.md](../sign-in/signing-in.md#signing-in)). The first time a peer that isn't believed sends a proxy's headers, the log warns once, naming its address to add, and Preferences › Account shows the same warning until the engine restarts.

**Sign-in** ([sign-in/sessions.md](../sign-in/sessions.md#sessions)) is checked after these, by a session (its cookie and its page's key together) or an API token on every request and WebSocket. The editor's pages, setup, sign-in and health are the exceptions. With `*`, sign-in alone keeps others out. `JIG_AUTHENTICATION=0` turns sign-in off, for a proxy that does its own.

### From a phone

A phone reaches JIG over the network, and JIG draws itself for one ([editors/window/phone.md](../../editors/window/phone.md)). Nothing about it is on by default: the engine listens on `127.0.0.1`, which a phone can't reach.

- **An address on the network.** Start the engine on one of two kinds of address. Otherwise the phone gets the 403 [above](#access).
  - The machine's address on the network (`jig --host 192.168.1.20`, or `JIG_HOST` in the system's environment), which then counts as one of its names.
  - Every address (`--host 0.0.0.0`), with the address or name the phone uses in `JIG_ALLOWED_HOSTS` (`192.168.1.20`, `jig.lan`). Without a port, that name's pages count only on JIG's own port, so other programs serving pages on the same address can't use JIG through the phone's browser.

  In Docker, publish the port on that address rather than on `127.0.0.1` (`"192.168.1.20:8730:8730"` under `ports` in `compose.yaml`) and set `JIG_ALLOWED_HOSTS` under `environment`. Off this machine, the Terminal and containers are off unless `JIG_TERMINAL` and `JIG_CONTAINERS` turn them on, and the log says who can reach it.
- **Signing in** is the same on a phone: the password and the authenticator's code ([sign-in/signing-in.md](../sign-in/signing-in.md#signing-in)). Its session is listed with the others in Preferences › Account.
- **HTTPS for the microphone and the wake lock.** Browsers give some features only to a secure page, `localhost` or HTTPS. Over plain HTTP at an address:
  - a phone can't dictate or record a voice note (the composer says why);
  - a wall display (`/full/<dashboard>`, [editors/dashboard/README.md](../../editors/dashboard/README.md)) can't keep the screen awake;
  - Android installs JIG from its manifest only as a shortcut to the browser.

  Everything else works.
- **Not encrypted.** Over plain HTTP, the password, the codes and everything JIG shows cross the network readable. So JIG warns at start when it listens beyond this machine, and the sign-in page and the window say so when they're reached that way, unless a proxy JIG believes says it's HTTPS ([safeguards/automated-attacks.md](../safeguards/automated-attacks.md#https)).

**For HTTPS**, keep JIG on `127.0.0.1` and put a reverse proxy in front of it, as [Access](#access) says for a domain name and a proxy. Its certificate must be one the phone trusts:

- a real domain's (a DNS challenge gets one for a name only the network uses);
- one from a certificate authority of your own, installed on the phone;
- or a VPN's that names each machine.

Add the name to `JIG_ALLOWED_HOSTS`. A proxy on this machine is believed about the scheme already; one elsewhere goes in `JIG_TRUSTED_PROXIES`. Over HTTPS the session's cookie is marked secure.

## Request sizes

A request's body is counted as it comes (`bodies.py`, between the checks above and sign-in's), so a body that says it's too big is refused before any of it is read, and one sent in chunks without end is cut off at the limit. Either is answered `413`, saying the most it may be. This is how the public server's forms are held to theirs ([library/sites/forms.md](../../library/sites/forms.md#forms)).

| Requests | At most |
|---|---|
| Setup's, sign-in's and the first-start notice's, the ones that take a body before signing in | 16 KB: a name, a password and a code, or nothing |
| Every other request | 256 MB: a workflow, a document or a layout saved, a text file written |
| A file's bytes, read whole: `PUT /api/files/raw`, a picture (`/api/images`, `/api/resources/images/upload`, `/api/previews/upload`, `/api/geometry/thumbnail`), a font (`/api/fonts/upload`), a recording (`/api/speech/dictate`, `/api/speech/note`) | 4 GB |
| A file written to disk as it comes: an import's (`/api/import/upload`) and a model's (`/api/store/upload`) | Not limited here: never held in memory, and an import has its own limit ([library/sharing/importing.md](../../library/sharing/importing.md)) |

So no one who reaches the engine can fill its memory before signing in, and signed in, nothing is read whole past these. A file bigger than 4 GB goes into the files folder on the machine, or a model through the store's upload.

## What it sends

**Nothing JIG sends is framed by another site.** Every answer, the editor's pages and the API alike, comes with `Content-Security-Policy: frame-ancestors 'self'` and `X-Content-Type-Options: nosniff` (`access.framed`), as the public server's pages do. Only JIG's own pages can show it in a frame, so another site can't lay JIG under its own page and trick a click on Allow in an approval, which matters most with sign-in off behind a proxy. A browser takes what's sent as the type JIG names, never as a script or style it guessed. An answer with its own policy, a file's or a message's below, keeps it beside this one, and a browser holds to both.

**A file is never a page of JIG's.** An HTML or SVG file opened at its address (`GET /api/files/raw`) would be a page on JIG's own name, its script running with the session. So every file is sent:

- with `X-Content-Type-Options: nosniff`, so the browser takes it as the type JIG names;
- with `Content-Security-Policy: sandbox`, so nothing in it runs;
- as a download, unless it's a picture that can't hold a script (PNG, JPEG, GIF, WebP, AVIF, BMP).

The File Browser's previews are pictures, shown in an `<img>`, which a download doesn't stop. A PDF is read by pdf.js as bytes and drawn on a canvas, where nothing in it runs ([editors/document-viewer.md](../../editors/document-viewer.md#pdfs)).

**A message's HTML is the one page of someone else's that JIG shows** (`GET /api/mail/{id}/page`, [editors/mail.md](../../editors/mail.md#layout)). It comes with a policy that sandboxes it: nothing in it runs, no form is sent, and only its links open (in a new tab, without a referrer). Nothing loads but its own pictures and styles, and pictures from the web only once Show Pictures asks. The Mail editor's frame is sandboxed the same way.
