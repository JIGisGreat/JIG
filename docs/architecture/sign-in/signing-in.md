# Signing in

> Status: Implemented (`engine/jig/account/`, `src/lib/app/account/`).

Everyone who reaches JIG signs in with the password and the authenticator's code. This page covers the sign-in page, how wrong tries are slowed and blocked, finding a client's address behind a proxy, and what the page shows before signing in. The sessions signing in makes, and the API tokens scripts use instead, are [Sessions and API tokens](sessions.md).

## Signing in

**The sign-in page** is under JIG's word mark, big and centred, as setup's pages are (`AccountCard`).

- **It asks for the username and password, then the code** (in `PinInput`, sent as its sixth digit is typed), and sends all three together. There's no round trip between steps, so it can't tell anyone which was wrong.
- Nor does the time it takes: the code is checked whether the password was right or not, so a recovery code's slow hash runs either way.
- A wrong one of any gets the same answer: *The username, password or code is wrong.* The page asks for the password and code again, and keeps the username.
- A recovery code works in place of the code, offered by a button under it (*Use a recovery code*). Signed in with one, a toast says how many are left, and suggests making new ones when fewer than three are.

### Wrong tries

**Strict about wrong tries** (`throttle.py`), since the one user has no reason to get it wrong more than a time or two. These all share the count of wrong tries: sign-in, unlocking, setup's code, the password and authenticator's code, every code the account's changes ask for, a new authenticator's confirming code, and the code that confirms [Delete Everything](../../library/sharing/defaults.md#delete-everything). Setup's code is checked with each step as one try, so a right one doesn't clear the wrong tries before it.

- **Slowed, by address.** After three wrong tries in an hour, each next one must wait after the last: 5 seconds, tripling up to 5 minutes. A try sooner, right or not, is refused unchecked: `429` with `Retry-After` and the code `too_many_tries`. A right one clears the address's tries. The sign-in page keeps what was typed after a `429`, since none of it was checked, and its Next or Sign In counts down the wait, disabled until it's over.
- **An IPv6 address counts by its /56**, as the public server's forms count a site's visitors. A home or a server is given a /64 or more, any address of which its owner can send from, and many hosts give a /56 or a /48, so a narrower count would give one attacker thousands of visitors. An IPv4 address counts alone.
- **Blocked.** After ten wrong tries from an address in a day, it's refused for six hours (`blocked`), logged as `event: account.blocked`. Blocks are kept in memory, so restarting the engine lifts them: that's the way back for someone at the machine.
- **From everywhere,** against guessing from many addresses: after twenty wrong tries in an hour from all of them together, or sixty in a day, the waits tighten rather than shut everyone out.
  - An address with one or two wrong tries waits from its first, not its fourth: 5 seconds, then 15.
  - An address with three or more also waits as everyone's tries do: the same waits, counted from the last wrong try anywhere.
  - **Addresses take turns.** Past their own waits, the addresses that haven't signed in before share one checked try every 30 seconds (`TURN`), however many they are. Each is given its turn in the order it first asked, and told when it is with `Retry-After`, never held waiting. It comes back for it within a minute of it or loses it, and a try before it is refused unchecked. So a flood gets at most 120 guesses an hour, from however many addresses, and those guesses still count toward each address's waits and block.
  - **The owner still gets in.** From a new address, they're checked on their turn, which comes after only the addresses that asked before them, however many ask after: slower the bigger the flood, but never shut out. From an address they've signed in from before (a session's, or one let in by a right try since the engine started), they don't take turns at all, and only their own wrong tries count.

  So a flood from elsewhere can't keep the owner out, and guessing needs a fresh address, or IPv6 network, every few tries, at no more than one guess a turn among them all.
- **Bursts** go in the [security log](../safeguards/automated-attacks.md#the-security-log).

**Checking tries.** Tries are checked one at a time, so many sent at once don't get round the waits. A refused one is answered at once rather than held, so a flood doesn't queue in front of the user. Each failure is logged as a warning with the client's address (`event: account.failed`, `address`), never what was typed. A wrong sign-in is `403` with the code `wrong_sign_in`. A code from the authenticator is refused once used. The check allows a step either side, for a clock that's a little off.

### The address behind a proxy

A reverse proxy connects with its own address. Without help, every client would share it, and an address blocked would block the user too until a restart.

- The proxies named in `JIG_TRUSTED_PROXIES` (addresses or networks such as `172.18.0.1`, separated by commas or spaces) are believed. The client's address is the rightmost in their `X-Forwarded-For` that isn't one of them, and the scheme is their `X-Forwarded-Proto`.
- `*` isn't taken, nor a network so wide it would believe most of the internet: one shorter than /8 (IPv6 /32), or one that isn't private and is shorter than /24 (IPv6 /48), such as `0.0.0.0/0`. The log says so at start. uvicorn's "any" takes the leftmost address, the one the browser sent, so anyone could name any address.
- It's read from the system's environment only (as `JIG_ALLOWED_HOSTS` is), never Preferences, so a session can't name itself a proxy ([deployment/settings.md](../deployment/settings.md#settings)).
- Unset, a proxy on this machine (`127.0.0.1`, `::1`) is believed, as uvicorn has it.
- Anyone else's headers are ignored, since a client can send them made up (`access.proxied`). The first time a peer that isn't believed sends them, the log warns once, naming its address, and Preferences › Account shows the same warning until the engine restarts: from a proxy left out, every visitor is that one address, and one visitor's wrong tries can block them all. In Docker, a proxy on the host comes from the network's gateway, so `compose.yaml` and the setup guide name it (`172.16.0.0/12`, Docker's own networks).
- The log's *Signed in, from …* names the address JIG sees. That's the one to name for a proxy it doesn't believe yet.

### Without a session

**A request without a session** gets `401` with `{"detail", "signed_in": false, "setup"}`, and the editor shows the sign-in page (or setup, when `setup` says so). The event socket closing with code `4401` does the same, and stops it reconnecting until someone signs in.

- The page opens on sign-in alone. The window isn't loaded until then, since all it asks for would be refused.
- A session that ends while the window is open takes the window off the page for the sign-in page. So nothing it showed can be found there, nor any message still showing.
- Its open documents are kept, so nothing unsaved is lost. Leaving the page with unsaved changes asks first, as the window does.
- Signing in draws the window again as the workspaces had it. It follows the engine again, reading what changed meanwhile (`src/lib/app/account/`).

### What shows before signing in

**The sign-in screen can have a background**, set in Preferences › Themes › Background › Sign-in Screen ([editors/preferences/themes.md](../../editors/preferences/themes.md)). It's a picture with its Dim and Blur, and a stack of effects, as an editor's is ([editors/window/backgrounds.md](../../editors/window/backgrounds.md)), or **Same as All Editors**.

- It's empty by default, so the page is plain until something is picked.
- It's drawn behind the sign-in page and its recovery code's step, and behind setup when a reset has removed the authenticator ([Recovery](account.md#recovery)). It isn't drawn on a first start, which has nothing set.
- Preferences says it's seen by anyone who reaches the page.

It's kept with the rest of the window's look in the layout (`appearance.sign_in`, `appearance.sign_in_same`), so the engine can read it without a session. The engine **serves only it**, read-only (`sign_in_screen.py`):

- `GET /api/sign-in/background` gives `{picture, dim, blur, layers}`, each setting kept only when it's one a background has.
- `GET /api/sign-in/background/picture` gives that one picture from the window's backgrounds, streamed from its file with an `ETag`, so a browser that has it gets `304` and nothing more. The page asks for it with `?v=` and its name, so a new one is fetched.
- Nothing else of the layout is served, nor any other picture: `/api/backgrounds/{name}` still needs a session. A picture that's gone counts as none.

The first-start notice is read and answered without a session too (`GET` and `POST /api/notice`, the answer only with the editor's client header), as it shows before setup and signing in ([safeguards/image-safety-check.md](../safeguards/image-safety-check.md#the-notice)).

It's changed only by saving the layout, signed in. As view state, it has no nodes. Before signing in the window's stores aren't loaded, so Reduce Motion is the browser's (`prefers-reduced-motion`), and the effects' theme colours are the design system's own.
