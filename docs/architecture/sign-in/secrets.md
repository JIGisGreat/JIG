# Secrets and limits

> Status: Implemented (`keys.py`, `key_file.py`, `sealed.py`).

JIG seals the secrets it saves with a key the password unlocks, so a copy of its config folder gives them to no one. This page covers what's sealed and how, the secrets being locked until the password is given after a start, the key file for unattended restarts, and what sign-in doesn't protect against.

## Secrets

**What's sealed:** each variable Preferences saves that's a secret, either by its name or by a mark.

- **By its name:** a name that looks secret, holding `KEY`, `TOKEN`, `SECRET`, `PASSWORD`, `PASSWD`, `CREDENTIAL` or `AUTH`, but not `AUTHOR`, since an author's name such as `JIG_ASSET_AUTHOR` is published with what they made, nor `AUTHENTICATION`, a switch such as `JIG_AUTHENTICATION`. This is the rule Environment hides values by. It's in the engine as `SECRET_NAME`, given as each variable's `secret`, and sent as `secret_name` for a name not saved yet.
- **By a mark:** `secret` in `PUT /api/environment/{name}`, Set Environment Variable's *Secret*, and the *Secret* box in Preferences › Environment, which can't be changed for a name that says so. A mark lasts until the variable is reset, kept as `secret_variables` in `settings.json`.
- Connections' keys in Preferences › AI are such variables, and a project's are sealed the same way ([library/projects.md](../../library/projects.md#settings)).
- The rest stay plain, since settings such as `OLLAMA_HOST` and `JIG_ALLOWED_HOSTS` are needed before anyone signs in. Start-up variables can't be marked secret.

Accounts' refresh tokens and MCP servers' sign-ins are sealed too, under fields of their own (`sealed.py`, [ai/mcp/signing-in.md](../../ai/mcp/signing-in.md)), and so are SSH keys' private halves in `ssh_keys.json` ([ssh-keys/keys.md](../ssh-keys/keys.md#how-theyre-kept)).

**How:** a random 32-byte data key seals each value with ChaCha20-Poly1305 (`keys.py`, with `cryptography`'s ChaCha20-Poly1305). The value's name is the associated data, so a value can't be moved to another name. It's kept as `{"sealed": "<base64>"}` in `settings.json`. The data key is kept in `account.json`, wrapped twice: by the key derived from the password, and by one derived from the recovery key.

**A new password or recovery key:**

- A new password (`POST /api/account/password`, with the password and a code again, which ends every other session) wraps the data key again. The secrets aren't touched. Asking for the old password unwraps the data key, so a change made while the secrets are locked unlocks them, and the answer says so (`locked`).
- A new recovery key makes a new data key, and seals the secrets again with it before `account.json` keeps it. So the old key opens nothing, whether in a key file or with an old copy of `account.json`.

Secrets saved plain before there was an account (from before JIG had sign-in, or with sign-in off from the first start) are sealed when setup gives the data key, and whenever it's given after that.

### Locked after a start

**Locked until the password is given after a start.** The engine starts with its secrets locked: they aren't in its environment. The first sign-in after a start unlocks them until the engine stops. Signing out doesn't lock them.

A browser still signed in from before a restart is asked for the password alone, in a bar over the window (*Secrets are locked: enter your password to unlock them*), since the session already passed the code. The bar is looked for again whenever the event socket connects, so a restart brings it back. *Later* hides it until the engine starts again, which the editor tells by `GET /api/account`'s `start`, an id each start makes.

While the secrets are locked:

- A run that reads a locked secret (Get Environment Variable, a connection's key, Sudo's password) fails, saying the secrets are locked until someone signs in, and names it. Automations run as usual, and ones that need a secret fail that way.
- Preferences › Environment lists locked secrets by name, with *Locked* for the value (`locked`, in the API and List Environment Variables). A secret can't be saved until they're unlocked, since it couldn't be sealed; removing or resetting one can.
- A sealed value the data key doesn't open (one moved to another name, or left by a reset) is removed when they're unlocked, and the log names it to enter again.

**A key file for unattended restarts.** `JIG_KEY_FILE` names a file holding the recovery key, a Docker secret say. The engine unlocks from it at start, before start-up triggers and schedules run (`key_file.py`).

- The key is read as typing it is: any case, with its dashes, spaces and newline ignored.
- The log says the secrets were unlocked with it, or why they weren't: no account yet, a file that can't be read, or one that doesn't hold the key. JIG starts either way, locked until someone signs in.
- `GET /api/account` says `key_file` to a session, so Preferences › Account can say what it trades. Anyone who can read that file can read the secrets, but it can be kept apart from the config folder and its backups.
- `jig reset-password` without the recovery key makes a new one, and says to put it in the key file too.

**A server database's password** (`JIG_DATABASE_PASSWORD`) is never sealed, because the engine connects to the database before anyone signs in. It stays in the system's environment (compose, the OS). Preferences › Database says so, and refuses to save it.

**What the sealing protects** is the secrets at rest: `settings.json` copied, backed up, or read by another program while JIG isn't running. Once unlocked, they're the engine's environment, as before, and workflows read them as they always could.

## Limits

What sign-in doesn't do, so it isn't trusted for more:

- **A token can wait for the unlock.** It can't unlock the secrets, but it can save an automation or a workflow that reads them. That runs once the user unlocks them, as anything the user made would. A token is the user's hand on everything but the account: give one only to what may run workflows, and revoke one that leaked.
- **Tokens outlast a reset.** `jig reset-password` ends every session but keeps the tokens, for the scripts that use them. After a reset because someone else may have got in, revoke the tokens in Preferences › Account too.
- **Programs running as the engine's user aren't kept out.** Run Command, Python Script, the Terminal, and any other program running as that user can write `account.json`, `sessions.json` and `settings.json`, and so add a token or a session of their own. Sign-in keeps out other machines and other pages, not what runs on this one as JIG's user. The operations that take a path refuse the config folder to runs and agents ([Operations](account.md#operations)), but a program isn't held to that.
- **A signed-out tab still holds what it opened.** The sign-in page shows none of the window. But the tab keeps its open documents for the next sign-in, and its recent messages for Notifications, until it's closed or reloaded. Whoever has the browser's developer tools at hand can read them there. On a computer others use, close the tab, not only sign out.
- **Wrong tries from everywhere slow the user too.** Twenty in an hour, from any addresses, start the waits for everyone, the user included. So whoever reaches the sign-in page can keep the user waiting up to five minutes between tries. Restarting the engine clears them. Keeping JIG off the open internet, behind a VPN or a proxy's own sign-in ([deployment/access.md](../deployment/access.md#access)), is what stops that.
