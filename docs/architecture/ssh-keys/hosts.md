# Known hosts and nicknames

> Status: Implemented (`ssh/known_hosts.py`, `ssh/hosts.py`, `ssh/scan.py`, `ssh/nicknames.py`, `operations/host_nicknames.py`).

JIG keeps the SSH servers it trusts, so a host is checked before a key is lent to it, and short nicknames for them. This page covers the known hosts file, scanning and adding a host by its fingerprint, and host nicknames and the programs given them.

## Known hosts

These are the SSH servers JIG trusts, so a host is checked before a key is lent to it, rather than trusted on first use. They're in `known_hosts` in the config folder ([deployment/running.md](../deployment/running.md#files-and-storage)), mode 0600, in OpenSSH's own format. So Git's ssh is given the file as a `UserKnownHostsFile`, beside the user's own `~/.ssh/known_hosts` (`ssh/known_hosts.py`):

```
github.com ssh-ed25519 AAAAC3Nza… added:2026-11-27T18:04:11+00:00
[git.example.org]:2222 ecdsa-sha2-nistp256 AAAAE2Vj… added:2026-11-27T18:05:40+00:00
```

- **Plain names, one host to a line.** Names aren't hashed (ssh-keyscan's `-H`), so the list can be shown and a host removed. A pasted line naming several hosts is kept as a line each. A port other than 22 is written `[host]:port`, as OpenSSH writes it. When a key was added is the comment after it, which ssh skips, so the file needs no sidecar.
- **Host names checked strictly** (`ssh/hosts.py`): a name (letters, digits, dots, `_` and `-`, never `-` first) or an IPv4 or IPv6 address, lower case. No spaces, commas, patterns (`*`, `?`, `!`), hashed names, users or IPv6 zones. Nothing given to ssh-keyscan can be read as an option, and it's given after `--` too.
- **One key of each type per host,** as ssh compares them. A host offering a different key of a type JIG keeps has **changed its key**. A scan says so, and adding the new one is refused (`host_key_changed`, 409) until the kept key is removed. The refusal says plainly that the host may have been set up again, or that someone may be in the way. A key of a type not kept yet is added beside the others.
- **Kept types:** Ed25519, RSA, ECDSA (nistp256, 384 and 521) and the security-key kinds. DSA, `@cert-authority` and `@revoked` lines are refused.
- **Lines JIG can't read.** A line the file holds that JIG can't read (written by hand) is left out of the list and dropped at the next change. An `added:` comment that isn't a date is dropped from its line. Delete Everything removes the file.

| Operation | API | Node |
|---|---|---|
| List | `GET /api/ssh/hosts`: `hosts`, each `host`, `port`, `name` (as known_hosts writes it), `type`, `fingerprint`, `key` (its public line) and `added` | List Known Hosts: Hosts, and Names, each host once |
| Scan | `POST /api/ssh/hosts/scan` (`host`, `port`, `timeout`): the keys, each with `status` `new`, `kept` or `changed` (and `kept_fingerprint`), `known` and `changed`. Trusts nothing | Scan SSH Host: Keys, Fingerprints, Changed |
| Add | `POST /api/ssh/hosts` (`host`, `port`, `fingerprints`, `timeout`): the host scanned again, and the keys with those fingerprints kept; refused, nothing kept, when it doesn't offer one. `added` and `kept` | Add Known Host, its Fingerprints a list or one |
| Import | `POST /api/ssh/hosts/import` (`text`): known_hosts lines as given, every line checked before any is kept, a wrong one named by its number | Import Known Hosts: the hosts added |
| Remove | `DELETE /api/ssh/hosts/{host}` (`port`, `fingerprint`): all its keys, or one | Remove Known Host |

**Scan** runs `ssh-keyscan -p <port> -T <timeout> -- <host>` (`ssh/scan.py`), on the engine's `PATH` with Preferences' variables (`openssh-client` in the Docker image). Without it, Scan says OpenSSH's client isn't installed. A host that gives no keys is named, with what ssh-keyscan said. Its Timeout is 10 seconds, or 0 for ssh-keyscan's own.

**Nothing is trusted blindly.** A node adds a host only with the fingerprints it expects. The UI shows a scan's fingerprints for the user to confirm. A fingerprint is given as `ssh-keygen -l` prints it, with or without `SHA256:`.

Add, Import and Remove are side effects, logged with each key's host, type and fingerprint. Scan and Add are slow nodes, so a Live run never starts them. The nodes are beside the keys' in Utilities › System › SSH Keys.

## Host nicknames

A nickname is a short name for a known host, so `ssh work` reaches `deploy@build.example.org`, as a `Host` entry in an SSH config does (`ssh/nicknames.py`, `operations/host_nicknames.py`). JIG keeps them in an SSH config of its own, `ssh_config` in the config folder beside `known_hosts`, mode 0600. The user's own `~/.ssh/config` is never written.

```
Host work
	# added:2026-11-29T10:00:00+00:00
	HostName build.example.org
	Port 22
	User deploy
	UserKnownHostsFile <JIG's known_hosts> ~/.ssh/known_hosts

Match all
Include ~/.ssh/config
Include /etc/ssh/ssh_config
```

- **For a known host.** A nickname is added only for a host and port in the [known hosts](#known-hosts), and checked against them and the user's own, as Git's hosts are. A host removed later leaves its nickname, listed with `known: false`.
- **Checked strictly:** the nickname as a host's name is (letters, digits, dots, `_` and `-`, never `-` first, no pattern), lower case, as ssh compares names. The user is checked as Install Public Key's is, or empty for ssh's own. The same nickname again changes nothing. One that's another host's or user's is refused until it's removed.
- **The user's config still applies.** `-F` makes ssh read only the file it names. So the nicknames are followed by `Match all` and the user's own config and the system's, included (a missing one is skipped). A nickname's own settings come first, so they win.
- **Blocks JIG can't read.** A block JIG can't read (written by hand) is left out of the list and dropped at the next change. The file is removed with the last nickname, and by Delete Everything. The scripts below pass `-F` only while it exists.

**Given to the programs JIG starts** while there's a nickname, and to nothing otherwise:

- **The Terminal, Run Command and Python Script** get `ssh`, `scp` and `sftp` of JIG's own first on their `PATH`.
  - These are scripts in the cache's `ssh-bin/`, the same for every program. They find the real program at run time on the `PATH` they're run with (their own folder left out, and a message if there's none), and run it with `-F <ssh_config>` before what they're given, while that file exists. A `-F` given after it wins.
  - A Terminal opened before the first nickname has no scripts on its `PATH`: open a new one.
  - Not on native Windows, whose programs take the nicknames only through Git.
- **Git** and **Install and Remove Public Key** get `-F <ssh_config>` in their ssh options, so `git@work:repo.git` works. The keys Git uses for a nickname are those for its host ([What uses them](agent.md#what-uses-them)).

| Operation | API | Node |
|---|---|---|
| List | `GET /api/ssh/nicknames`: `nicknames`, each `nickname`, `host`, `port`, `name` (as known_hosts writes the host), `user`, `target` (`user@host`), `added` and `known` | List Host Nicknames: Nicknames, and Names |
| Add | `POST /api/ssh/nicknames` (`nickname`, `host`, `port`, `user`): the nickname as listed, and `new`, false when it was there | Add Host Nickname: Nickname |
| Remove | `DELETE /api/ssh/nicknames/{nickname}`: what it stood for | Remove Host Nickname: Target |

Add and Remove are side effects, logged with the nickname and its `user@host`, and announced as `host_nicknames`. The nodes are after the known hosts' in Utilities › System › SSH Keys.
