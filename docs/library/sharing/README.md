# Sharing and default content

> Status: Implemented: exporting and importing packages, backups and shared packages, fingerprints, trust at import, the Imports list, signing, authors' versions and updates, and the default content JIG ships (`engine/jig/sharing/`, the File menu, the Resource Manager, Preferences › Defaults and › Imports). [Node packs](../../nodes/packs.md#packs-made-in-jig) are signed packages of groups.

JIG keeps what you make as documents: workflows, prompts, skills, agents, dashboards, themes and the rest. Sharing is how those documents leave one install and arrive on another.

- **Export** what you made to a file: a workflow and what it uses, a workspace, assets for someone else, or everything as a backup. **Import** it on another install.
- **Default content** is what JIG ships, so a new install has something that works: default workflows, workspaces and more. They're made in JIG and kept in the repository as files. Nothing about them is special-cased in code.
- **Everything here is an operation with nodes**, so a workflow can export or import too ([architecture/operations/README.md](../../architecture/operations/README.md)).

Every export is a **package**, a `.jig` file: a zip of the documents as they're saved, with a manifest. Importing one shows what it holds before anything is added, says what in it can act on your computer, and can check who signed it.

## Its pages

- [Exporting](exporting.md): what can be exported, following what a thing uses, what an export leaves out (secrets among it), a single prompt, and backups and shared packages.
- [Packages](packages.md): the `.jig` file and its manifest, the limits it's held to, and what goes in it besides documents: image resources, Python Scripts' files and background pictures.
- [Importing](importing.md): the Import dialog, clashes with what's here, what only a backup carries, trust at import, and the Imports list that undoes an import.
- [Fingerprints and signing](signing.md): a file's fingerprint, signing packages with an SSH key, how a signature is checked and acted on at import and in asset libraries, and the Trusted Signers.
- [Authors' versions](versions.md): a package given a version, and a newer one updating what the earlier one brought.
- [Default content](defaults.md): the workflows, prompts, agents and workspaces JIG ships, how they're seeded, how a changed one is told apart, reverted and updated, the Essentials library, and Delete Everything.
- [Nodes and API](nodes-and-api.md): the Sharing nodes and the endpoints.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Reverting one default | Only Load Factory Settings, all at once | Revert to Default on any one default, and Restore Defaults to pick | Defaults are many separate documents the user edits, not one startup file |
| Bringing them all back | Load Factory Settings, which resets Preferences too | Restore Shipped Assets, which restores the defaults only | Preferences aren't defaults here; Blender's name would be read as resetting them |
| Updating defaults | A new version's startup file applies only to new installs | Unchanged defaults update; changed ones are offered | The user didn't make an unchanged default, so updating it loses nothing |
| Import and export | Append, Link, and exporters per format | One package format for everything JIG makes, a zip of its documents as saved, `.jig` | Workflows are already JSON; one format keeps sharing simple, and a zip carries pictures and large backups as they are |
| What a file holds | Append and Link browse inside a .blend file | The Import dialog shows a file's details, fingerprint and clashes before anything is added | A shared package is someone else's work; its details and fingerprint matter before it's in the library |
