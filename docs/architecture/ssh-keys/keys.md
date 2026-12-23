# Keys

> Status: Implemented (`ssh/store.py`, `ssh/keys.py`, `operations/ssh_keys.py`, `operations/ssh_rotation.py`, `ssh/authorized.py`).

JIG keeps SSH keys with their private halves sealed. This page covers how they're kept, making and importing them, their operations and nodes, and rotating them: making a replacement, installing its public half on the hosts that trusted the old one, and being told when a key is due.

## How they're kept

Keys are kept in `ssh_keys.json` in the config folder ([deployment/running.md](../deployment/running.md#files-and-storage)), written with mode 0600 (`ssh/store.py`):

| Field | What |
|---|---|
| `id` | Eight hex digits, made when it's kept, and never changed |
| `name` | What JIG lists it as; an empty one at Create is *Ed25519 key* or *RSA key*, at Import its comment or its file's name |
| `type`, `bits` | `ed25519` (256), `rsa` (4096 when made here, 2048 or more imported) or `ecdsa` (imported only) |
| `fingerprint` | `SHA256:…`, as `ssh-keygen -l` prints it: the public blob hashed, base64 without padding |
| `public` | The public half without its comment (`ssh-ed25519 AAAA…`); the API and nodes give it as `public_key`, an `authorized_keys` line with the comment |
| `comment` | The end of that line, such as `me@laptop`; empty for none |
| `created` | When it was kept, in UTC |
| `hosts` | Host patterns it's for, as SSH's `Host` takes them (`github.com`, `*.example.org`, `!old.example.org`); none is any host. Git to a host uses only the keys for it ([What uses them](agent.md#what-uses-them)) |
| `rotate_after` | Days after `created` it's due to be rotated, or null for never ([Rotate After](#rotate-after)) |
| `state` | `active`, or `replaced`: the old key [Rotate](#rotate) keeps, still lent, until it's deleted |
| `replaced_by` | The key Rotate made in its place, once it's `replaced`; empty before |

The private halves are under `private`, by id, each `{"sealed": "<base64>"}`. Each is OpenSSH's own text, without a passphrase, sealed with ChaCha20-Poly1305 under the data key, with `ssh-key:<id>` as the associated data. So a sealed half moved to another key doesn't open (`sealed.py`, which accounts' refresh tokens and MCP sign-ins use too).

- **Locked:** while the secrets are locked, keys are listed with `locked: true`, and can be edited and deleted. But none is made or imported, since it couldn't be sealed. The refusal says *The secrets are locked until someone signs in to JIG*.
- **With no account** (sign-in off from the first start), private halves are kept plain, as the secrets are. They're sealed when setup gives the data key, or when it's next given. A sealed half the key doesn't open (left by a reset without the recovery key) takes its key with it, and the log names it to make or import again.
- **A new recovery key** makes a new data key, and the private halves are sealed again with it, with the secrets.
- **Runs and agents can't read the file**: the config folder is refused to every operation a run asks for that takes a path ([sign-in/account.md](../sign-in/account.md#operations)). Run Command and Python Script aren't held to that, which is why the private halves are sealed.
- **Backups and packages never carry them.** A JIG backup leaves the config folder out, as it leaves out the variables. A copy of the config folder keeps them sealed. A shared package or an export has no way to name one.
- **Delete Everything** deletes them, with the accounts and MCP servers.

## Making and importing

**Made** with `cryptography`, already a dependency (`ssh/keys.py`): **Ed25519** by default, or **RSA 4096** for servers that don't take Ed25519.

**Imported** from a private key's text or its file (a path as the file nodes take one, relative to the files folder). It can be in OpenSSH's own format, or PEM (PKCS#1, PKCS#8 or SEC 1). Its public half and fingerprint are worked out from it.

- **A passphrase** opens a protected key once, and isn't kept or logged: the key is kept without it, sealed instead. A missing one says the key needs it. A wrong one is refused with the code `wrong_passphrase`. OpenSSH's own passphrase format, what `ssh-keygen` writes by default, is opened through `bcrypt` (Apache-2.0), which `cryptography` uses for it; PEM's is opened through `cryptography` alone.
- **Refused:** a key JIG keeps already (the same fingerprint, named in the refusal), a public key, RSA under 2048 bits, ECDSA on a curve OpenSSH doesn't take (it takes nistp256, 384 and 521), DSA, and anything that isn't a private key.

## Operations and nodes

Every one is an operation (`operations/ssh_keys.py`), and its endpoint and node are thin adapters over it ([operations/README.md](../operations/README.md)). The nodes are in the Add menu's Utilities › System › SSH Keys.

| Operation | API | Node |
|---|---|---|
| List | `GET /api/ssh/keys`: `keys`, each with the fields above, `public_key` and `locked` | List SSH Keys: Keys and IDs |
| The public half | `GET /api/ssh/keys/{id}/public`: `id`, `name`, `public_key`, `fingerprint` | Get Public Key |
| Make | `POST /api/ssh/keys` (`name`, `type`, `comment`, `hosts`, `rotate_after`) | Create SSH Key: Key, Public Key, Fingerprint |
| Import | `POST /api/ssh/keys/import` (`text` or `path`, `passphrase`, and the fields as Make's) | Import SSH Key, its Text and Passphrase secret, so they stay out of the log |
| Edit | `PATCH /api/ssh/keys/{id}` (`name`, `comment`, `hosts`, `rotate_after`) | Edit SSH Key, its fields as sockets beside Changes |
| Delete | `DELETE /api/ssh/keys/{id}` | Delete SSH Key |
| Rotate | `POST /api/ssh/keys/{id}/rotate`: `key`, the new one, and `replaced`, the old ([below](#rotate)) | Rotate SSH Key: Key, Public Key, Fingerprint, Replaced |
| Install | `POST /api/ssh/keys/{id}/install` (`host`, `port`, `user`, `sign_with`, `timeout`): `host` as `user@host` and `added` ([below](#installing-on-a-host)) | Install Public Key: Key, Added |
| Remove from a host | `POST /api/ssh/keys/{id}/uninstall`, as Install: `removed` | Remove Public Key: Key, Removed |

Make, Import, Edit, Delete, Rotate, Install and Remove are side effects, logged with the key's name and fingerprint. On the nodes, a key's Rotate After of 0 means never. The list gives each key's `due_at`, when it's due to be rotated, and `due`, whether that's come.

## Rotation

Rotation replaces a key on a schedule, as GitHub's and 1Password's advice has it. It takes three steps, which a workflow can run too (`operations/ssh_rotation.py`):

1. Rotate.
2. Install Public Key wherever the old key is trusted.
3. Remove Public Key there, and delete the old key.

### Rotate

Rotate makes a new key of the same type, Ed25519 or RSA 4096, with the old one's name, comment, hosts and Rotate After. An imported ECDSA key's replacement is Ed25519, since JIG makes no ECDSA keys, and Preferences says so before it rotates. Rotate is refused while the secrets are locked, as making a key is, and for a key that's replaced already.

- **The old key is kept, `replaced`,** with `replaced_by` naming the new one, and shown as *Replaced*, until it's deleted. It's never rotated again or due.
- **Still lent.** The agent lends a replaced key too, after the active ones, so a server the new key isn't on yet still takes the old one.
  - ssh-agent offers keys in the order they were added. So after a rotate, every key is taken out and added again, with the active ones first.
  - Git to a host offers the keys for it active first, then replaced (`-i` in that order, with `IdentitiesOnly`, whenever a replaced key is among them). So the new key is used wherever it's installed.
  - Deleting the old key stops it being lent.

### Installing on a host

**Install Public Key** adds a key's public half to `~/.ssh/authorized_keys` of a user on a host, as `ssh-copy-id` does. **Remove Public Key** takes it out (`ssh/authorized.py`). Both sign in with **Sign With**: a key the host trusts already (for a rotated key, the one it replaced), through the agent, or any key JIG lends when it's empty.

- **ssh as Git has it:**
  - It uses JIG's known hosts with the user's own (and the system's, `/etc/ssh/ssh_known_hosts`, which ssh reads too), with `StrictHostKeyChecking=yes` and `BatchMode=yes` ([What uses them](agent.md#what-uses-them)).
  - With a signing key named, it adds `-o IdentitiesOnly=yes -i` and the key's public half. It's run through the engine's programs' helper, with Preferences' variables.
  - With Sign With empty, ssh also tries the engine user's own identities (`~/.ssh/id_*`, and the `IdentityFile`s of their ssh config) after the agent's keys.
  - A host JIG doesn't know fails as Git does, naming the host and its fingerprints. A changed host key, or a host that doesn't take the signing key, is reported plainly. A locked signing key fails as a locked secret does.
- **Checked first:** the host, as known hosts' names are ([Known hosts](hosts.md#known-hosts): a name or address, never a pattern or anything starting with `-`); the port; and the user (letters, digits, `.`, `_` and `-`, not starting with `-`). Each is given as ssh's own argument, the host after `--`.
- **A fixed script,** never built from what's given: `sh -c '…'` (POSIX sh, one line, so any login shell passes it on), with the public line on standard input.
  - Install makes `~/.ssh` 0700 and `authorized_keys` 0600 when they're missing, leaving them as they are when they're there. It adds the line unless a line has its key already; `added` is false then.
  - Remove takes out every line with the key. It writes to a copy and then back over the file, so the file's other lines, permissions and owner stay. `removed` is false when the key wasn't there.
  - A line matches by its key's type and data, whatever its comment or options.
- Both are slow nodes with a Timeout (30 seconds to connect, 0 for ssh's own), so a Live run never starts them.

### Rotate After

A key with Rotate After is **due** that many days after it was made; a replacement starts again from its own date. A due key is one of [the tray's notifications](../../editors/window/tray.md), "The SSH key “Deploy” is due to be rotated". Clicking it opens the SSH Keys tab, and Preferences shows *Due* on the key's line.

- **Once per key and due date.** The tray works it out as it's listed. `watch_notifications`' loop looks for keys coming due along with tasks, from start-up, so the notification arrives with a toast and a desktop notification while JIG is open.
- **Dismissed, it stays dismissed** (`notifications.json` keeps the due date dismissed) until the key's Rotate After changes. Rotating the key ends it, since a replaced key is never due.
