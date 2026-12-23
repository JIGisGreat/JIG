# Save & Load

> Status: Implemented.

Save & Load is Blender's Save & Load, with its Auto Save. This page covers its two tabs: Saving, with Auto Save, and Assets, with the defaults new assets get and the asset libraries.

## Saving

- **Auto Save** and **Timer (minutes)**, 1 to 60, 2 by default as in Blender. While it's on, every document with unsaved changes (workflows, texts with a file, prompts, skills, widgets) is saved on the timer, and the log notes it.
- **Unlike Blender's,** it saves the documents themselves rather than a recovery file ([window/saving-and-undo.md](../window/saving-and-undo.md#saving), and its departures).
- **Off by default,** so saving stays by hand unless the user chooses otherwise.

It's saved with the window's layout, under `interface` (`autosave`, `autosave_minutes`).

## Assets

- **Assets:** an **Author**, **Licence** and **Copyright** that something gets when it's marked as an asset, or made as one, if nothing gives it its own ([library/assets.md](../../library/assets.md#defaults)). Blender has none; they're here as the defaults for what's saved.
  - They're the engine's settings, so a node marking an asset uses them too. They're the environment variables `JIG_ASSET_AUTHOR`, `JIG_ASSET_LICENCE` and `JIG_ASSET_COPYRIGHT`, which Environment lists once set, or with Show All.
  - Empty goes back to the system's value, or none.
- **Asset Libraries**, Blender's File Paths › Asset Libraries: Essentials, then each folder or package added (**Add Library…**, through the file dialog). Each row has its name, changed in place, its path, changed with the folder button, its count of assets, and Remove, which leaves the folder as it is. A path that isn't there is shown in red.
  - **Signed packages.** A package, or a folder of them, that a trusted signer didn't sign is asked about first, with each package's signer shown with Trust Signer…. It's added only on Add Anyway.
  - **Checked again.** A library holding a package not read later, one added or replaced since, or one whose signer is no longer trusted, shows a shield on its row that asks again ([library/assets.md](../../library/assets.md#asset-libraries)).
  - Saved in `settings.json` under `libraries` ([library/assets.md](../../library/assets.md#asset-libraries)).
