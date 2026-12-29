# Nodes and API

> Status: Implemented.

Everything on these pages is an operation, reached from a node and from the API alike. This page lists the nodes in the **Sharing** category, the saved workspaces' nodes, and the endpoints.

## Nodes

In the **Sharing** category:

| Node | Does |
|---|---|
| Export Workflow | Exports a saved workflow to a path (relative to the files folder), with what it uses (and with Include Tools' Catalogues, the workflows in the catalogues its tools name) or with its links made local; outputs the path, the file's fingerprint, the [secrets left out](exporting.md#secrets) and the Python Scripts it couldn't [carry](packages.md#scripts-carried) (Not Carried); unsigned, as only the user [signs](signing.md#sign-with); with a [Version](versions.md) and Package Id, versioned. Side effect: writes a file |
| Export Prompt | Writes a prompt's Markdown file, its id in its front matter, to a path ([A single prompt](exporting.md#a-single-prompt)); outputs the path and the file's fingerprint. Side effect: writes a file |
| Share Assets | Exports assets (keys, one per line or a JSON list) as a shared package with a name and description, with Include Tools' Catalogues ([Links and dependencies](exporting.md#links-and-dependencies)); refused if one isn't documented. Outputs the path, fingerprint, the secrets left out and Not Carried; unsigned; with a [Version](versions.md) and Package Id, versioned. Side effect: writes a file |
| Export Backup | Writes a backup, with chats, the database and the layout unless left out; outputs the path and fingerprint; unsigned. Side effect: writes a file |
| Inspect Package | What a file holds, as the Import dialog shows it, without importing; outputs it, its fingerprint and its kind, and with an Expected Fingerprint, whether it matches (the package's `compared` says `different` from `invalid`); its [Signature](signing.md#checking-it) state and Signer |
| Import File | Imports a package or backup a trusted signer signed, never one unsigned or by a key JIG doesn't trust ([Checked at import](signing.md#checked-at-import)), with a conflict rule (never the layout); automations arrive off and *Never Ask* is reset, always ([Trust at import](importing.md#trust-at-import)); given a Fingerprint, only that file ([Fingerprints](signing.md#fingerprints)); with Update, a newer version [updates](versions.md#updating) what the earlier one brought; outputs the workflows imported, how many, everything imported by kind, its Signer, and Updated (with Update: the import, the package's name, `updated_from` and `version`; empty otherwise). Side effect: adds or replaces what's in the file |
| List Trusted Signers | The [Trusted Signers](signing.md#trusted-signers): each key's name, type, fingerprint, public line and when it was added, and their fingerprints |
| Remove Trusted Signer | Stops trusting a key by its fingerprint; outputs its name. Side effect: changes the Trusted Signers. There's no node to add one ([Trusting is the user's alone](signing.md#trusting-is-the-users-alone)) |
| List Imports | The [Imports](importing.md#the-imports-list) list: each import, its things and their states; given an import, that one, with what uses each thing |
| Reset Import | Brings an import's things, or those named, back as they arrived, under its Keep ticks; outputs what was reset and what was skipped. Side effect: replaces documents |
| Remove Import | Deletes what an import added and puts back what it replaced; outputs what was removed, put back and kept. Side effect: deletes documents |
| Forget Import | Drops an import's record and copies, leaving its things; outputs its id. Side effect: deletes the record |
| List Workflows | The saved workflows: id, name, updated, locked, and whether a default has been changed (Workflows category) |
| List Defaults | The shipped defaults and their states |
| Revert to Default | Restores a default workflow or catalogue (suggests the defaults); outputs its name. Side effect: replaces a workflow |

**Saved workspaces have nodes**, since a saved one is data: List Saved Workspaces, Save Workspace (a copy of one of the window's, by name, from the layout as the window last saved it), Update Saved Workspace, Rename Saved Workspace and Delete Saved Workspace (`nodes/library/workspaces.py`). The asset and catalogue nodes take their keys too.

**Nothing drives the live window.** Workspaces arrange it, which workflows don't ([DECISIONS.md](../../DECISIONS.md#open-questions)), so no node adds, changes or closes one of its workspaces.

## API

| Endpoint | Does |
|---|---|
| `POST /api/export` | `{workflows, items, kind, workspaces, include_links, tool_catalogues, local, name, description, path, sign_package_with, version, package_id}` (`sign_package_with` [the editor's alone](signing.md#sign-with), distinct from the SSH endpoints' `sign_with`, the key that signs in to a host) → a package's `.jig`, sent (`kind: "share"` for a shared package of `items`, asset keys and automations' `automation:<id>`); with `path`, writes it there (relative paths are in the files folder, the name ending in `.jig`) and returns `{path, fingerprint}`, with `left_out` when it left [secrets](exporting.md#secrets) out, and `not_carried` when it couldn't carry a [Python Script's file](packages.md#scripts-carried) |
| `POST /api/backup` | `{chats, database, layout, name, path, sign_package_with}` → a backup's `.jig`, sent, or with `path`, `{path, fingerprint}` |
| `POST /api/import/inspect` | `{upload, path, text or data}` → what the file holds ([Importing](importing.md)), with its fingerprint when it's a file (an upload, a path, or `text`, a JSON file's or with `name`, a prompt's); what can act (`acts`: by thing, its `side_effects` by node and count, `commands`, `python` (each Python Script's `mode`, `code` or `file`), `scripts`, an automation's `trigger`, `runs` and `enabled`, and `never`), what's here already as it is (`unchanged`), the secrets left out (`left_out`), and with `expected`, a sender's fingerprint, whether it's the file's (`compared`: `match`, `different`, `invalid`, or `""` with none); its [`signature`](signing.md#checking-it), `package` and [`update`](versions.md#updating) |
| `POST /api/import` | `{upload, path, text or data, name, conflict, layout, keep_automations, keep_approvals, fingerprint, allow_untrusted, update}` (`ask`, `keep_both`, `replace`, `skip`) → what was imported by kind, what was skipped and why, what was here already (`unchanged`), the automations turned off (`turned_off`) and *Never Ask*s reset (`reset`), or with `ask`, the conflicts and nothing imported. `layout` puts a backup's window layout back; `name` is the file's, for the Imports list; with `fingerprint`, Inspect's, another file is refused; unsigned or by an untrusted key, only with `allow_untrusted` ([checked at import](signing.md#checked-at-import)), its `signature` and `import` returned ([`update`](versions.md#updating)). An upload imported is let go of |
| `POST /api/import/compare` | `{fingerprint, expected}` → `{compared}`, as inspecting answers: the Import dialog's as a fingerprint is pasted |
| `POST /api/import/upload?name=`, `DELETE /api/import/upload/{upload}` | A dropped file's bytes as the body → `{upload}`, its id for inspecting and importing, kept in the cache until then; let go of one (the Import dialog closed). The nodes import files by path, so these have none |
| `GET /api/imports`, `GET /api/imports/{id}`, `POST /api/imports/{id}/reset`, `DELETE /api/imports/{id}`, `POST /api/imports/{id}/forget` | The [Imports](importing.md#the-imports-list) list (`{imports}`, each with `package`, `signer`, `updated_from`, `separate` and `things`: `ref`, `kind`, `id`, `name`, `replaced`, `state`); one import, with `used_by`; reset one (`{things}` by ref, or all) → `{reset, skipped, unchanged}`; remove one → `{removed, put_back, kept, catalogues}`; forget one |
| `GET /api/workspaces`, `GET /api/workspaces/{id}` | The saved workspaces, the ones JIG ships among them, each a workspace document with its `key`, `catalogue`, `description` and `asset` (the metadata, or null); one saved workspace |
| `POST /api/workspaces` | `{workspace, id?}` → Save Workspace: a copy of the window's workspace saved as new, its content view state left out, a name that's taken given `.001`; `id` saves it under that id, to make one again when its delete is undone |
| `PUT /api/workspaces/{id}`, `PATCH /api/workspaces/{id}`, `DELETE /api/workspaces/{id}` | `{workspace}` → Update Saved Workspace: its area tree or canvas and icon written again, its name and metadata kept; `{name, icon, icon_colour, description, catalogue, asset}` → Rename it or change its metadata; delete it → `{key}`. Each change is announced as `workspaces`, with its `key` and `action` (`created`, `updated`, `deleted`) |
| `GET /api/defaults`, `POST /api/defaults/{id}/restore` | The defaults and their states; restore one |
| `POST /api/delete-everything` | `{code, variables, files}` with sign-in on, `{confirm: "delete everything", …}` with it off: [Delete Everything](defaults.md#delete-everything) |
