# The agent

> Status: Implemented (`ssh/agent.py`, `operations/ssh_agent.py`). Native Windows lends no keys yet.

JIG lends its SSH keys through an `ssh-agent` of its own, so a program signs with a key without ever reading it. This page covers how the agent is started and kept in step with the keys, and how Git, Run Command, Python Script, the Terminal and package signing use the keys.

## The agent

JIG lends its keys through an `ssh-agent` of its own (`ssh/agent.py`, `operations/ssh_agent.py`). So a program signs with a key without ever reading it, and a Git remote over SSH works in Docker with no keys mounted.

- **Started once there are keys to lend:** at start-up (with no account, or when the key file unlocks the secrets), at sign-in when the password unlocks them, and when a key is made or imported.
  - `ssh-agent -D -a <socket>` runs as a [helper](../deployment/running.md#helpers), stopped with the engine even when it's killed.
  - Its socket is in a folder of its own, made 0700, in the user's runtime folder (`XDG_RUNTIME_DIR`), or else the system's temporary folder, whose path stays short enough for a socket.
- **Kept in step:**
  - Each key's private half is added with `ssh-add -` on standard input (a [replaced](keys.md#rotate) one's too, until it's deleted), and never written to a file.
  - Active keys go first, since the agent offers them in the order they were added. All are added again when that order changes, `ssh-add -D` first.
  - A deleted key is taken out by its public half on standard input (`ssh-add -d -`).
  - The agent stops, and its folder is removed, when no key is left, or with the engine.
  - The public halves are written beside the socket, for Git's `-i` ([below](#what-uses-them)).
- **Locked keys aren't lent.** While the secrets are locked, nothing is started. When they're locked again (`jig reset-password`), the agent stops. When it can't be kept in step (ssh-add failing or timing out), it's stopped, with the reason given as `why` and in the log. It's tried again before the next program that needs it.
- **Left behind.** An engine stopped outright leaves its folder behind (its agent dies with it). So each start removes this user's `jig-ssh-*` folders over a minute old whose socket refuses a connection or is gone. Another engine's live agent answers. A socket that fails in any other way may be one, so its folder stays.
- **Not lent** when `ssh-agent` or `ssh-add` isn't on the engine's `PATH` (`openssh-client`, in the Docker image); the log says so once. Nor on **native Windows**, where OpenSSH's `ssh-agent` is a system service on one named pipe (`\\.\pipe\openssh-ssh-agent`), and can't be started for one process on a socket of its own.

`GET /api/ssh/keys` gives `agent`: `running`, the ids `lent`, and `why` keys can't be lent, for Preferences.

## What uses them

- **Run Command, Python Script and the Terminal** get `SSH_AUTH_SOCK`, JIG's socket, in place of the engine's own while the agent lends keys (`_program_env`, which every program a node starts is given; a Terminal session gets it when it opens). With no keys to lend, the engine's own is kept. They use the user's own `ssh` settings, with JIG's [host nicknames](hosts.md#host-nicknames) before them while there are any. JIG passes them no other options.
- **Git** (every `git_*` operation and Git node) gets the agent too, and `GIT_SSH_COMMAND`: `ssh -o UserKnownHostsFile="<JIG's known_hosts> <home>/.ssh/known_hosts" -o StrictHostKeyChecking=yes -o BatchMode=yes`.
  - So a host is checked against [JIG's known hosts](hosts.md#known-hosts) and the user's own, never trusted on first use, and nothing is ever asked.
  - ssh still reads the system's global known hosts too (`/etc/ssh/ssh_known_hosts`), so a host trusted there is trusted.
  - A path with a space is quoted for ssh, and the whole command for Git's shell.
- **A key's own hosts.** For a remote over SSH (`ssh://`, `git@host:path`, `[host:port]:path`), the keys whose hosts match its host (SSH's `Host` patterns, with `!` leaving one out) are the only ones Git uses there. With none, it uses the keys that name no host. Active keys come first, then replaced ones.
  - When those aren't every key lent, or a replaced one is among them, ssh gets `-o IdentitiesOnly=yes` and `-i` with each one's public half, and signs with the agent's private one.
  - Otherwise ssh also tries the engine user's own identities (`~/.ssh/id_*`, and the `IdentityFile`s of their ssh config) after the agent's.
- **Signing packages.** An export's Sign With in the editor signs a package with one of these keys, Ed25519 or RSA. Its private half is opened in memory only to sign, and it's refused while the secrets are locked. Signing is the user's alone, with no node ([operations/how-it-works.md](../operations/how-it-works.md#the-exceptions)). The keys trusted to sign what others share are the [Trusted Signers](../../library/sharing/signing.md#trusted-signers), kept beside the known hosts ([library/sharing/signing.md](../../library/sharing/signing.md#signing)).
- **A user's own `GIT_SSH_COMMAND` or `GIT_SSH`**, set in Preferences or the project, is left as it is. Git gets the agent, but none of JIG's options.
- **Failing plainly**, on the node:
  - A host JIG doesn't know: the error names the host and the fingerprints it offers (scanned for five seconds, as Scan SSH Host would), to check and add in the known hosts.
  - A changed host key: the error says the host may have been set up again, or someone may be in the way.
  - A host that takes none of the keys: the error says so.
  - A key Git would need that's still locked fails as reading a locked secret does: *The secrets are locked until someone signs in, so the SSH key “Work” can't be used yet*.
  - A key needed when keys can't be lent (no OpenSSH, Windows): the error says why.
