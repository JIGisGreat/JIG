# The account

> Status: Implemented (`engine/jig/account/`, `src/lib/editors/preferences/AccountPage.svelte`).

JIG has one account. This page covers what it holds, how it's set up on the first start, how to recover from a lost authenticator or a forgotten password, its page in Preferences, turning sign-in off, the account's operations, which have no nodes, and the files runs and agents are refused.

## The account

There's one account: a username, a password, an authenticator, ten recovery codes and a recovery key. It's kept in `account.json` in the config folder, readable only by the user running JIG (mode `0600`):

| Field | Holds |
|---|---|
| `username` | The name signed in with, trimmed, any case |
| `password` | Its scrypt hash (N = 2¹⁷, r = 8, p = 1) and salt. The same derivation, split by HKDF, gives the key that wraps the data key, so one slow step does both |
| `totp` | The authenticator's seed (20 random bytes) and the last time step used, so a code works once |
| `recovery_codes` | Ten hashes, hashed as the password is with one salt for all ten, so a code typed is hashed once; each removed when used |
| `data_key` | The key the secrets are sealed with, wrapped twice: by the password's key and by the recovery key ([Secrets](secrets.md#secrets)) |
| `tokens` | The API tokens' names, hashes and when each was made and last used ([API tokens](sessions.md#api-tokens)) |

- **A password** is at least 8 characters and at most 256, with no other rules, as NIST's guidance has it. One longer is refused at sign-in before it's hashed.
- **A recovery code** is ten letters and digits, shown as two groups of five. **The recovery key** is 32, in groups of four. Both use Crockford's base32 (no I, L, O or U), and are typed in any case, with or without the dashes.
- **The seed isn't sealed,** since the code is checked before anything is unlocked. So whoever can read `account.json` can make codes, which is why the password is the factor that guards the secrets.

### Setup

**An engine with no account serves only setup.** The editor's pages load. Every API call except setup's, sign-in's, the account's state and health answers `401` with `"setup": true`, so the editor opens on setup. Installs from before JIG had sign-in set up on their next start this way, the developer's and the testers' too.

**Whoever reaches it first can't claim it.** At each start with no account, the engine writes a setup code to its log: ten letters and digits of Crockford's base32 in two groups of five (50 bits, typed as a recovery code is).

- It goes to `jig.log` and the console (and `docker compose logs jig` in Docker), never to Info or the event socket.
- Setup asks for it first, then sends it again with each step. So only someone who can read the machine's log can make the account.
- Wrong codes are slowed and blocked as sign-in's are ([Signing in](signing-in.md#signing-in)). After twenty from one address (an IPv6 address's /56), the code is replaced and the new one logged; wrong codes from many addresses don't replace it, so others can't keep the code in the log out of date. The code before stays right for ten minutes after it's replaced, for someone already typing it.

Setup is open only while there's no account (or no authenticator, [Recovery](#recovery)). Once there is one, its endpoints answer `409`.

Setup is one page in steps. The setup code comes first, in a large `TextField`, where the page says where to look for it. Then:

1. **The username and password**, the password twice.
2. **The authenticator:** a QR code of its `otpauth://` link (issuer `JIG`, the username as the label; drawn in the browser by the design system's `QrCode`, over `uqr`), the key as text for typing in, with Copy, and a code from the app to confirm it was added. The seed lives only in the engine's memory until this step succeeds.
3. **The recovery codes and the recovery key**, shown once, with Copy and Download (a text file, the browser's download, as they're for keeping off this machine) and a box to tick that they're saved. Recovery codes stand in for the authenticator. The recovery key, 32 characters in groups of four, keeps the secrets through a forgotten password ([Recovery](#recovery)).

Finishing writes `account.json`, seals the secrets that were saved in plain text before ([Secrets](secrets.md#secrets)), and signs this browser in.

## Recovery

- **A lost authenticator:** sign in with a recovery code, then set up a new authenticator in Preferences › Account, which makes new recovery codes too. It asks for the password and a code (another recovery code, here), then the new app's code. Until that's given, the old authenticator still works, so a change left halfway locks no one out.
- **A forgotten password:** run `jig reset-password` on the machine (`docker compose exec jig jig reset-password` in Docker). It asks for the recovery key, which may be left empty, and a new password twice.
  - It can run while the engine does. Both write `account.json` holding `account.json.lock`, and a change the engine was making from what it read before is refused rather than undoing the reset.
  - With the key, the data key is wrapped for the new password and the secrets are kept.
  - Without it, they can't be unsealed. They're removed from `settings.json`, and it prints their names to enter again, as Preferences › Environment lists them afterwards. There's a new data key then, and a new recovery key, printed to keep.
- **Both lost:** `jig reset-password --authenticator` also removes the authenticator. The next sign-in, with the new password, sets one up as setup does, the log's code included (the engine writes a new one as it sees the change). Its page is titled *Set up a new authenticator* rather than *Set up JIG*. The username and password must be the account's own. The recovery key is kept, and only new recovery codes are shown.

A reset empties `sessions.json`, so every browser signs in again, even when the engine was stopped. A running engine looks at `account.json` every two seconds (a look is only the file's size and time while it's unchanged), so within moments of a reset it ends its sessions, closing an idle window's event socket for the sign-in page, and locks the secrets again. Reaching the machine is the proof: whoever can run `jig` there can already read JIG's files.

## Preferences › Account

The account's page in Preferences (`src/lib/editors/preferences/AccountPage.svelte`) has five tabs. Each thing on them is a card with its state, what it's for under it, and its buttons under that, at the end ([preferences/layout.md](../../editors/preferences/layout.md#layout)):

- **Signed In:** the account, who's signed in, with Sign Out, Sign Out Other Browsers… (every browser but this one) and Sign Out Everywhere… (each dialog offers *Revoke the API tokens too*, and asks for the password and a code when they're revoked); with sign-in off, a warning that every browser gets in; and while a proxy JIG doesn't believe has sent a visitor's address since the engine started, a warning naming it and `JIG_TRUSTED_PROXIES` ([signing-in.md](signing-in.md#the-address-behind-a-proxy)). Under it, **Browsers**: the sessions, another's Sign Out asking for the password and a code ([Sessions](sessions.md#sessions)).
- **Secrets:** locked or not, with the password to unlock them as the locked bar takes it; whether a key file unlocks them at start, and what that trades; and New Recovery Key.
- **Password & Codes:** Change Password (with *Revoke the API tokens too*), New Authenticator and New Recovery Codes. The authenticator's card says it can't be turned off, by design: a password alone never signs in. Each opens a dialog asking for the password and a code (the authenticator's or a recovery code), then shows what's new once (`RecoverySheet`, as setup's last step does). The dialog can't be closed until *I've saved them* is ticked, nor while its request is under way (Esc, the close button and Cancel wait), so new codes that were made are always shown. A new recovery key, with a key file in use, says the file still holds the old one.
- **API Tokens:** a New Token card, with its name and Make Token, which asks for the password and a code in the same dialog, then the tokens, each revoked after the password and a code ([API tokens](sessions.md#api-tokens)). The MCP Server's Make Token, in Connections › MCP, asks the same.
- **Limits:** the limits on what goes out, with today's use; lowering one saves, and Raise Limits… asks for the password and a code in the same dialog, or with sign-in off for a confirmation ([safeguards/what-goes-out.md](../safeguards/what-goes-out.md#the-limits)).

With no account (sign-in off from the first start), the other tabs but Limits say so.

## Turning it off

`JIG_AUTHENTICATION=0` (or `false`, `no`, `off`), read at start-up, turns sign-in off, for a reverse proxy that does its own, or a lockout.

- Every request is answered as it was before JIG had sign-in. The name and origin checks still apply, and the engine logs a warning at every start that sign-in is off.
- `GET /api/account` says `authentication: false`, and signing in answers `409`. Setup is still offered, its code still logged.
- The Terminal's rule is unchanged ([editors/terminal.md](../../editors/terminal.md#security)).
- **A program a run starts reaches the API as the user**, as every request does: it can answer approvals, raise the limits on what goes out or trust a signer ([safeguards/README.md](../safeguards/README.md#with-sign-in-off)).
- The account is kept, and is used again once sign-in is back on. API tokens aren't made meanwhile ([API tokens](sessions.md#api-tokens)).
- **The secrets stay sealed and locked.** The locked bar unlocks them with the password, as Preferences › Account does, or the key file does at start. With no account (sign-in off from the first start), there's nothing to seal them with, so they stay plain and Preferences › Environment says why.
- `JIG_AUTHENTICATION` and `JIG_KEY_FILE` come only from the system's environment. Preferences refuses to save them, and one found in `settings.json` is ignored and dropped from it. So nothing that writes the file can turn sign-in off or name a key file for the next start.
- **JIG's other variables**, every `JIG_*` name, are the user's alone. Preferences › Environment still edits them, but Set Environment Variable and the other nodes refuse to change them. So a workflow or an agent can't turn the Terminal on, open JIG to the network, have made-up addresses believed, serve another editor, or point JIG at other folders for the next start. Nor do they change what the programs JIG runs load, or where they connect: `PATH`, `LD_PRELOAD`, the proxies and certificates, `OLLAMA_HOST` and the like ([deployment/settings.md](../deployment/settings.md#from-a-workflow)).

## Operations

| Operation | UI | API |
|---|---|---|
| State | Every page | `GET /api/account`: `{setup, authenticator_removed, signed_in, username, locked, authentication, start, key_file, confirm_with_code}` (`authenticator_removed`: setup is only for a new authenticator; `confirm_with_code`: whether Delete Everything asks for the authenticator's code) |
| Set up | Setup | `POST /api/account/setup/code` (`setup_code`, the log's), `/setup/authenticator` (`setup_code`, `username`, `password`: the seed's `link` and `key`), `/setup` (`setup_code`, `code` from the app: `recovery_codes`, `recovery_key` and `session_key`); a wrong setup code is `403` with the code `wrong_setup_code` |
| Sign in, unlock, sign out | Sign-in page, the locked bar, the JIG menu, Preferences › Account | `POST /api/account/sign-in` (`username`, `password`, `code`: `username`, `recovery_codes_left`, `session_key`), `/unlock` (`password`; a wrong one is `403` `wrong_password`), `/sign-out`, `/sign-out-everywhere` (`revoke_tokens`, optional: the tokens revoked too; `keep_this`: every other browser; either with `password` and `code`, confirmed) |
| The password, the authenticator, recovery | Preferences › Account | `POST /api/account/password` (`password`, `code`, `new_password`, and optional `revoke_tokens`; a wrong one is `403` `wrong_password`), `/authenticator` (the new one's `link` and `key`; the old one works until `/authenticator/confirm` with the new app's `code` gives `recovery_codes`), `/recovery-codes` (`recovery_codes`), `/recovery-key` (`recovery_key`), each asking for the password and a code again (`changes.py`) |
| Sessions | Preferences › Account | `GET /api/account/sessions` (`id`, `made`, `used`, `browser`, `address`, `current`), `DELETE /api/account/sessions/{id}` (this browser's signs out here; another's with `password` and `code`, confirmed) |
| Tokens | Preferences › Account | `GET /api/account/tokens` (`id`, `name`, `made`, `used`), `POST /api/account/tokens` (`name`, `password`, `code`: the same and `token`, shown once; a wrong password or code is `403` `wrong_password`), `DELETE /api/account/tokens/{id}` (`password`, `code`, confirmed) |
| Limits on what goes out | Preferences › Account › Limits | `GET /api/account/limits` (`limits`, `defaults`, `floors`, `ceilings`, `today`, `asks_password`), `PUT /api/account/limits` (`limits`, with `password` and `code` when raising any, or `confirm` with sign-in off: `403` `confirm_needed` without it; past a ceiling is `400`), only with the editor's client header ([safeguards/what-goes-out.md](../safeguards/what-goes-out.md#the-limits)) |

None has a node, and none is a method of `Operations`, so nodes can't reach them through `ctx.ops`. `PARITY` lists them with the reason. Workflows do see whether the secrets are locked: Get Environment Variable's failure says so, and List Environment Variables gives `locked` for each.

**Nor can runs reach the files behind them.** JIG's own files are refused to every operation a run or an agent asks for that takes a path (`operations/own_files.py`):

- **The config folder** (`settings.json`, `account.json`, the sessions and tokens), **the logs folder** (the setup code is logged) and **the key file**, read or changed.
- **The data and cache folders, whole.** JIG's documents there hold what only the user may change: an agent's tool approval, a project's variables, a workflow's lock, the signer an import was checked against, a skill's instructions, the database's password. So the whole folder is refused, not a list of its stores, and a store added later is refused too.
- **The files folder is the user's** wherever it's kept, inside the data folder too.
- **What JIG keeps for runs is read, never changed:** the pictures runs made and image resources, the synth's and voices' sounds, Media recipes, geometry, materials and tensors. Images to Video, Save Media and Copy File read them by path; nothing but JIG writes there.
- **The files folder's own trash, `.jig-trash/`, is read, never changed**, by any path operation: only the trash's operations put things in it and take them out ([editors/file-browser/trash.md](../../editors/file-browser/trash.md#where-its-kept)).
- **JIG's own writes** there aren't held to this: they're the engine's, not a run's.

More about it:

- The operations are the file nodes, archives, exports and imports, Save Image and the media saves, Import Model, Download File, the Git nodes, and the files attached to a message (`_keep_out` in `operations/base.py`).
- A path inside them is refused however it's written (relative, or through a link). So is a folder holding them, for an operation that takes a folder whole: copying, moving, deleting, compressing, a recursive listing or a repository.
- **An API token and the print page's pass are held the same way**, on every endpoint that takes a path, the files API's included (`context.HELD`, set by the gate): a script can't read the account or write a trusted signer, a workflow's lock or an import's record, any more than a workflow can.
- The user still reaches them, from the File Browser, signed in.
- Run Command and Python Script run programs as the engine does, and aren't held to this.

**Nor read as pictures.** A picture there decodes as any other. So an image value given as a path is refused there too, for a run or an agent (`image_file` and `image_reference` in `operations/images.py`, given the run's cause, which every operation that reads a picture passes on). That covers:

- Load Image, Image Info and Read Barcode;
- the transform, colour, compositing and annotation nodes;
- the model steps' pictures (VAE Encode, ControlNet, the preprocessors, Upscale and the rest);
- Save Image's picture;
- Import Image, an asset's preview, the pictures of an agent, a chat or a dashboard, and a contact's photo;
- the Images and history of Chat, Agent and Send to Agent, an agent's image arguments, and a chat's pictures sent by a run;
- a field's image, and MaterialX's Image.

A picture an MCP client's call gives back is left out the same way. A reference is the cache's, and is read as ever.

**Nor given to FFmpeg.** Every file a Media recipe reads is refused the same way before FFprobe or FFmpeg sees it (`_probed` in `operations/media.py`, over `media.files_read`). That's a source, each of Images to Video's pictures, a sequence's strips, Reverb's impulse, and the parts of a join, when it's saved, its frames extracted or its sound transcribed. Load Media and Media Info refuse the file at once, Images to Video a folder among them, Add Strip a strip's file, and Load Sequence the list and each file it names. The user's own files, from the Sequencer or the API, play as before.
