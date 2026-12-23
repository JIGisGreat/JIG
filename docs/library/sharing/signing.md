# Fingerprints and signing

> Status: Implemented (`sharing/fingerprints.py`, `sharing/signing.py`, `sharing/signers.py`, `operations/signing.py`).

A **fingerprint** says a file is the one its sender fingerprinted; a **signature** says who made it, and that nothing in it changed since. This page covers both: how a signature is checked and what an import does with it, signing your own exports, and the keys JIG trusts.

## Fingerprints

A file's **fingerprint** is the SHA-256 hash of its bytes, as `sha256sum` and Hash File give it.

- **On export:** exporting a backup or a shared package shows it with a Copy button, so an author can publish it beside the file. The nodes output it too.
- **On import:** the Import dialog shows it again, so the user can compare it with the published one and know they have the same file.
- **Never claimed as checked.** Anything the file says about itself could have been changed with it, and there's no repository to ask.

**Comparing it.** Checking 64 characters by eye is error prone. So under the fingerprint, the Import dialog has a field to paste the one the sender gave. It takes it as people paste it (any case, spaces, a `sha256:` prefix, or the line `sha256sum` prints), and answers under it as it's pasted:

- **A match:** it's the same file the sender fingerprinted. That doesn't make it safe. Import only from people you trust. A fingerprint from the same place as the file proves nothing, since whoever changed one could change the other.
- **No match:** it isn't the file that fingerprint was made from, said plainly.
- **Not a fingerprint:** what was pasted isn't a SHA-256 hash.

The comparing is the engine's (`sharing/fingerprints.py`). The dialog asks `/api/import/compare` rather than reading the file again. So the Inspect Package node takes an **Expected Fingerprint** and outputs whether it **Matches**. Signed packages are the real protection ([below](#signing)).

**The bytes imported are the bytes checked.** The Import dialog sends Inspect's fingerprint with the import, and the engine refuses a file that isn't that one any more. So a file swapped or changed on disk between Inspect and Import is never imported unseen. The Import File node takes a **Fingerprint** to the same end, Inspect Package's or the sender's, as pasted.

Hash Text and Hash File do the same for anything else: SHA-256, SHA-512, SHA-1, MD5 or BLAKE2b, in hex. `files.hash_file` reads a file a piece at a time.

## Signing

An author signs a package with an SSH key whose public half they publish (`github.com/<user>.keys`). The user decides once which keys they trust ([Trusted Signers](#trusted-signers)). It matters because packages carry what can act: workflows, scripts, and the node packs made of them (v0.6).

### The format

JIG uses OpenSSH's own signature format, **SSHSIG** (its `PROTOCOL.sshsig`, what `ssh-keygen -Y sign` makes), made and checked with `cryptography` (`sharing/signing.py`). A signature holds the `SSHSIG` magic, version 1, the namespace, an empty reserved field, the hash (SHA-512) and the message's hash, signed, and armoured as `-----BEGIN SSH SIGNATURE-----`. The namespace is **`jig-package`**, so a signature made for anything else (a Git commit, a file) never passes for a package's.

- **Ed25519 and RSA sign** (RSA as `rsa-sha2-512`, PKCS#1 v1.5). Both give the same signature for the same message and key, so a package signed twice is the same bytes.
- **ECDSA is refused for signing**, saying so, since its signatures differ each time. One made elsewhere is still checked.
- **ssh-keygen agrees.** A package's signature checks with `ssh-keygen -Y check-novalidate -n jig-package`, and one `ssh-keygen -Y sign -n jig-package` made checks in JIG (`tests/test_signing.py`, where ssh-keygen is installed).

### What's signed

Two entries sit beside the manifest, in a `signature/` folder nothing else in a package uses, written right after `manifest.json`:

| Entry | What |
|---|---|
| `signature/SHA256SUMS` | Every entry's SHA-256 and path, the manifest's too, in path order, as `sha256sum` writes them (the hash, two spaces, the path) |
| `signature/SHA256SUMS.sig` | That list's SSHSIG signature, armoured |

The manifest doesn't list them, since the list covers it. Its own list of entries is the same as an unsigned package's.

**Its version is 4**, and only a signed package's is. An unsigned one stays at 3: the same bytes and the same fingerprint as before signing existed. A JIG that reads up to 3 (v0.5) would otherwise refuse a signed package for entries its manifest doesn't list, which reads like a broken file. With 4, it says the package was made by a newer version of JIG, which is true. This JIG reads both.

- **A version-3 manifest has no signature.** Unlisted `signature/` entries beside one are refused, as any unlisted entry is. Ones it lists are two ordinary files of an unsigned package.
- **A version-4 manifest without its signature is `broken`**: its signature was taken out, since the manifest it covered is unchanged.
- **Ordinary tools check it.** Unzipped, a package checks with `ssh-keygen -Y verify` on the list, then `sha256sum -c` on it.
- **The same bytes each time.** The list follows from the entries, and the signature from the list and the key.

**The fingerprint is the whole file's**, signature entries included, as `sha256sum` gives it. So it stays what anyone can check without JIG; a fingerprint that left entries out would be JIG's alone. The same things signed by the same key keep one fingerprint. Unsigned, or signed by another key, it's another file and another fingerprint.

### Checking it

Inspect checks a signed package entry by entry, each read a piece at a time and hashed. It reports `signature` (`/api/import/inspect`, and the Inspect Package node's Signature and Signer):

| `state` | When |
|---|---|
| `trusted` | The signature holds, every entry matches the list, and the key is a [trusted signer](#trusted-signers), named in `signer`, or one of this install's SSH keys the user has signed with, named so with `own` ([below](#your-own-keys)) |
| `unknown` | It holds and matches, but the key isn't trusted: `signer` has its type, fingerprint and public half, and no name |
| `unsigned` | No signature: an unsigned zip, or a JSON file |
| `broken` | It doesn't hold, with `why` (and `why_said`): an entry changed, added or taken out since it was signed, the list changed, a signature without its list or taken out, one made for another namespace, or one that isn't an SSH signature |

- **The list must cover every entry** and nothing more.
- **Results are remembered** for a while by the package's fingerprint, which is its bytes'. So the Import after an Inspect doesn't hash every entry again. Whether its key is trusted is asked each time (`operations/signing.py`).
- **It's quick.** Hashing is quick beside reading the file: a signed package of 300 MB in 1,000 entries took 0.24 s to check, one of 20,000 small entries 0.35 s.

### Checked at import

Importing acts on the state at every way in, in `import_package` (`_signature_allowed`):

- **Broken** is always refused, with why: what's in it isn't what was signed.
- **Trusted** is imported.
- **Unsigned or unknown** is imported only when the caller allows it: `allow_untrusted` on `POST /api/import`. A signed-in session sends it; a token is refused (`session_only`, [operations/how-it-works.md](../../architecture/operations/how-it-works.md#the-exceptions)). Without it the import is refused, saying why, and that File › Import imports it once it's been looked at. The Import dialog allows it, since the user has seen what's in it and pressed Import ([below](#in-the-import-dialog)). A broken one can't be imported.
- **The Import File node** never allows it. It imports only what a trusted signer signed, so a workflow or an agent can't bring in a package nobody vetted, though the user can. A JSON file or a prompt's `.md` can't be signed, so it's unsigned too, and is imported from the editor.

The import's result has its `signature`, as Inspect gives it, and Import File outputs its **Signer**. Some imports are allowed without asking:

- **Putting back an import's own copies** (the Imports list's Reset and Remove), since that import was let in already.
- **Append Asset**, which copies from an [asset library](../assets.md#asset-libraries) whose workflows are linked as they are.

**Asset libraries too.** A library's workflows are linked and run as they are, without an import ([assets.md](../assets.md#asset-libraries)). So a library that is a package, or a folder holding packages, is held to the same rule:

- **When it's added or pointed elsewhere.** Add and Change Asset Library (the nodes and `POST`/`PATCH` on `/api/asset-libraries`) refuse one whose packages aren't all signed by a trusted signer: a broken signature always, the rest with the code `untrusted` (409) and each package's `signature`. Unsigned or unknown packages are taken only with `allow_untrusted`, which the nodes never send, nor may a token. Change Asset Library refuses a path that isn't there, as Add does.
- **Preferences asks**, as File › Import does, showing each package's signer with Trust Signer…, and sends `allow_untrusted` once the user chooses Add Anyway ([below](#in-the-import-dialog)). What the user allowed is kept with the library, under `allowed`, as each package's fingerprint.
- **Whenever the library is read.** Each package is checked whenever the library is read, as anything in it, its record or the Trusted Signers change. It's read once, into a private copy in the cache's `library-copies/` that its files are then read from. It's read only if a trusted signer signed it or the user allowed its fingerprint. So a package dropped in later, or replaced in place, isn't read until the user allows it; a signer no longer trusted stops their packages being read at once; and a broken signature never is. A signature is checked once per fingerprint, so reading a library again checks only what changed.
- **What isn't read** is named in the listing under `held`, each package with its `signature`, and in `problems`. Preferences shows a shield on the library's row, which points it at its path again, asking as Add does.
- **Loose files aren't checked.** A folder's loose files (`workflows/*.json` and the rest) can't be signed, so they aren't checked, as Save Workflow's aren't.

**Backups too.** A backup is unsigned unless the user signs it in File › Export Backup…. So the user restores their own from File › Import, which asks first, as for anyone's. To restore one from a workflow, they sign their backups with their own key and trust it. An unsigned backup can't be told from anyone else's, and a backup carries the most (the database, chats, automations).

### In the Import dialog

Under the fingerprint, a line says who signed it (`SignatureLine.svelte`):

- a trusted signer by name, with the key's type and fingerprint;
- a key JIG doesn't trust, by its fingerprint, with **Trust Signer…**;
- *Not signed*;
- or a broken signature, with why, and Import off.

**Trust Signer…** opens a card under the line (`SignerTrust.svelte`). It shows the whole fingerprint to check with the author, ticked once checked, as Known Hosts' Add Host ticks a host's key, and a name (empty, the key's comment). Trust sends it to the same endpoint as Preferences' Add Signer… ([below](#trusted-signers)), and the dialog is inspected again, now trusted.

Add Library asks the same way for each of a library's packages (`LibraryTrustDialog.svelte`), with **Add Anyway**.

### Sign With

Every export the editor makes of a package takes **Sign With**, one of JIG's [SSH keys](../../architecture/ssh-keys/README.md): `sign_package_with` on `POST /api/export` and `POST /api/backup`, by id (or a name one key alone has). Empty is unsigned.

**Signing is the user's alone** ([operations/how-it-works.md](../../architecture/operations/how-it-works.md#the-exceptions)). A signature lends the user's trust to everyone who trusts their key, who imports the package through Import File unasked. So:

- the endpoints sign only for a signed-in browser's request with the editor's client header, refusing a token with 403 (`session_only`);
- the Export Workflow, Share Assets and Export Backup *nodes* have no Sign With: they write unsigned packages, versioned with a Version. The editor's dialogs have it, as below.

**The private half** of the key is opened in memory only to sign and never leaves, as the agent lends it ([ssh-keys/agent.md](../../architecture/ssh-keys/agent.md#the-agent)). Signing is refused while the secrets are locked. The log names the key and its fingerprint. A prompt's `.md` isn't a package, so it isn't signed.

**In the editor** it's a dropdown (`SignWith.svelte`) in Export Workflow…'s, Export Workspace…'s and Export Backup…'s sidebars and in Share Assets. It offers *Not signed*, then each of JIG's keys with its type and fingerprint, and keeps the choice for the session. A key that can't sign is offered greyed, saying why: locked until someone signs in, or ECDSA.

### Trusted Signers

The keys whose packages JIG trusts are kept as [known hosts](../../architecture/ssh-keys/hosts.md#known-hosts) are: `trusted_signers` in the config folder, beside `known_hosts`, mode 0600 (`sharing/signers.py`). It's in OpenSSH's own **allowed_signers** format, so `ssh-keygen -Y verify -f trusted_signers -I <name>` reads it too:

```
"Ada Lovelace" namespaces="jig-package" ssh-ed25519 AAAAC3Nza… added:2026-11-28T10:04:11+00:00
```

- **The name** is the principal, quoted so it can have spaces. It can't have quotes, commas, backslashes, `*`, `?` or `!`.
- **The namespace** keeps the key to packages.
- **When it was added** follows the key, which ssh-keygen skips.
- **A key is trusted once**, under one name. Delete Everything removes the file.

| Operation | API | Node |
|---|---|---|
| List | `GET /api/ssh/signers`: `signers`, each `name`, `type`, `key`, `fingerprint`, `public_key` and `added` | List Trusted Signers: Signers, Fingerprints |
| Add | `POST /api/ssh/signers` (`public_key`, `fingerprint`, `name`, `confirm`) | None ([below](#trusting-is-the-users-alone)) |
| Remove | `DELETE /api/ssh/signers?fingerprint=` | Remove Trusted Signer: Name |

#### Your own keys

A package signed with one of this install's SSH keys (Preferences › Connections › SSH Keys) that the user has **signed a package with** here is trusted without being added: the user signed with it, so it's theirs. Inspect names the key and marks `signer` with `own`, and the Import dialog says it's one of their own.

Signing is the user's alone ([Sign With](#sign-with)), so that's when a key becomes their own: Export…'s and Share Assets' Sign With record its id and fingerprint in `own_signers` in the config folder, beside `trusted_signers`, mode 0600 (`sharing/signers.py`'s `OwnSigners`). Nothing else records one: there's no node and no operation for it. A key that's only been made or imported isn't the user's own, since a workflow or an agent can import a key (Import SSH Key) and would otherwise get whatever its owner signed trusted, and imported unasked by the Import File node; its packages are `unknown` like anyone's until the user signs with it.

A key is the user's own only while JIG keeps it and the record names it. Deleting the key forgets its record, so imported again it isn't theirs until they sign with it again; deleting `own_signers` forgets them all. Either way its packages are `unknown` again. An asset library's packages already read stay read until the library is read again.

#### Trusting is the user's alone

A key is added only by giving its public line and **confirming its fingerprint**. The fingerprint given must be the key's, or nothing is trusted. An empty name is the key's comment.

Adding has no node, and no operation a workflow or an agent can call. It's lasting trust in everything that key signs later, which an agent shouldn't grant ([operations/how-it-works.md](../../architecture/operations/how-it-works.md#the-exceptions), [DECISIONS.md](../../DECISIONS.md) 79). It's `trust_signer()` in `operations/signing.py`, not a method of `Operations`. Its endpoint takes only a signed-in browser's request, never a token's, with the editor's client header and `"confirm": true`. Listing and removing have nodes, since they only show or take trust away.

**In Preferences › Connections › SSH Keys**, beside the known hosts and laid out as they are (`TrustedSignersSection.svelte`):

- **A table** of each signer's name, type, fingerprint (shortened, the whole in its tooltip) and when it was added, each removed alone.
- **Add Signer…** opens a card for the key's public line, as its owner publishes it (`github.com/<user>.keys` has one per line, pasted: the engine fetches nothing), the fingerprint they gave, and a name. Nothing is trusted unless the fingerprint is the key's.
- **It's read again** on the engine's `trusted_signers` announcement. 200 signers draw at once.
