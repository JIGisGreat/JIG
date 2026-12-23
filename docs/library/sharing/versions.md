# Authors' versions

> Status: Implemented (`sharing/versions.py`, `operations/updates.py`, `operations/update_clashes.py`).

An author who shares a package more than once gives it a **version**. Then a newer one imported [updates](#updating) what the earlier one brought, rather than clashing with each thing. This page covers how a package is versioned, and what an update does.

Export Workflow and Share Assets take **Version** and **Package Id** (`version` and `package_id` on `POST /api/export`). They're kept in the manifest as `package`, which `SHA256SUMS` covers, so a signed package's version is signed too (`sharing/versions.py`).

- **Without a version** there's no `package`, and the file is the same bytes as before versions existed.
- **Backups take neither.** A backup isn't a release, and isn't in the Imports list an update would find.
- **A version** is numbers and dots, `1.2.0`, as semantic versioning writes them. A pre-release goes after a hyphen (`1.2.0-beta.1`) and build details after a plus, which don't count. A leading `v` is dropped.
- **Versions compare** as semantic versioning compares them: part by part as numbers (`1.10` after `1.9`), missing parts zero (`1.2` is `1.2.0`), and a pre-release before its release. Anything else is refused on export, the engine's message said in the export's toast.
- **In the editor:** Export Workflow…'s sidebar and Share Assets have **Version**, and once there's one, **Package Id** (`ReleaseFields.svelte`). Both are empty each time; the id's placeholder says it's made from the name.
- **The id** says a later version is the same package. It's the author's (`ada.tools`), or else the package's name made plain, lower case with hyphens (*Starter Kit* is `starter-kit`). It doesn't need a signature, but two authors can pick the same name. An author who signs picks an id of their own, and the [signer check](#updating) keeps a stranger's package of the same id from updating theirs.

## Updating

**Inspect says when a package is a version of one imported before.** It finds it by the id in the Imports list's records, and gives `update`: the import, the version there and this one, `compared` as `newer`, `same` or `older`, and its `signer`.

For a newer one, it says what Update would meet (`operations/update_clashes.py`):

- `replaces`: the earlier import's things it replaces unasked;
- `conflicts`: the clashes the rule settles, each `earlier` (that import's, changed since) or the user's own.

**The Import dialog** shows it as a line (`ImportUpdate.svelte`) with both versions and *Newer*, *Same version* or *Older*.

- **A newer one** chooses **Update** (and its Already Here lists only the update's clashes, *changed since it arrived* or *yours*) or **Import Separately**.
- **The same or an older one** says why it can't update, and Import imports it as any file.

Update is `update` on `POST /api/import`, and Import File's **Update** input (`update_package`, `operations/updates.py`). It does this:

- **What the earlier import brought and nobody changed since** is replaced at the id that import gave it (Keep Both's copies too), without asking, and keeps the name it has: a copy Keep Both called “Greeter.001” stays so.
- **What was changed since** is a clash, marked `changed`, settled by the rule as any other. Replace overwrites it, as Reset does once asked. Skip keeps the user's. Keep Both keeps theirs and adds the new version as a copy. The user's other things the package carries are clashes as always.
- **What the new version no longer carries** is left as it is, still the import's, so Remove takes it.
- **The record:** the earlier import becomes the update's, one entry in the list. It has the new file, its version and signer, `updated_from` the version before, and its things. What was replaced before the first version is kept, so Remove still puts that back.
- **Which earlier import.** Several records can share a package id. One imported with **Import Separately**, beside an earlier import of that id, is marked `separate`. An update is held to:
  1. the newest import its own signer signed (unsigned, when it is), passing over an unsigned one imported separately beside a signed one, which proves nothing;
  2. failing that, the newest signed import not made separately;
  3. else the newest (`_earlier_import`).

  So Ada's 2.0 updates her 1.0 even after an unsigned 9.0 was imported separately. An unsigned package of that id is refused against her line rather than updating the copy. Two signed lines by different keys each update their own. Inspect and Update find it the same way.

**Signed by the same key.** The import's record keeps who signed it, and an update must be signed by that key, as [known hosts](../../architecture/ssh-keys/hosts.md#known-hosts) refuse a host's changed key.

- **Another key, or none** where the version imported was signed, is refused (`SignerChanged`, HTTP 409 `signer_changed`). It says its author may have changed keys, or someone may be passing off a package of their own. The Import dialog warns as Known Hosts does, offering only Import.
- **There's no override.** The user checks with the author, then **Forgets** the earlier import (its things stay) and imports the new one with Replace.
- **An unsigned install takes a signed update**, saying so, and is held to that key afterwards.
- **The trust check at import applies as well:** Import File updates only from a trusted signer.

Updating 400 workflows, 40 changed, took 0.4 s; inspecting the next, 0.3 s.
