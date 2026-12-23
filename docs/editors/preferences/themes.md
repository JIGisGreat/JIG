# Themes

> Status: Implemented.

Themes is Blender's Themes, cut down to what the design system offers. This page covers the theme and its light or dark side, the background behind every editor, the Node Editor's colours, and the maximized area's outline.

## The settings

- **Theme:** the window's [theme](../../library/themes.md). The built-in ones come first; JIG Default, the design system as it is, is used unless one's picked. Its description is under it, and **Edit in Theme Editor** under them, which shows it in the [Theme Editor](../theme-editor.md).
  - It's put over the design system's own variables as a style sheet of its own, both sides at once (`themeCss`, [themes.md](../../library/themes.md#saved-as)). Changes to it show as they're made, by anyone.
  - One deleted shows JIG Default until the delete is undone.
  - A primary and accent palette picked before themes existed became a theme of their own, *My Colours*, picked in their place.
- **Light or Dark:** the side of the theme shown: System (follows the operating system), Light or Dark. It sets `data-theme` on the page, which the design system's colours follow, and the node editor's canvas follows it too.
- **Background:** what's behind the editors ([window/backgrounds.md](../window/backgrounds.md)): a **picture** (dimmed 50 % unless set, and blurred) and **effects** drawn over it. The effects are a stack of the design system's background components (Grid, Dots, Gradient, Rain, Particles, Falling Code, Snow, Grain, Scanlines). Each has its [settings](../window/backgrounds.md#effect-settings): colour, opacity, size, direction, the grid's pulses, the dots' twinkle, speed and amount, rain's splatter, the particles' random sizes, pointer, its strength and lines, the falling code's characters and text, the snow's wind, and whether grain moves and scanlines roll.

  It's laid out as Interface's Editors are, a card each on the Background tab:
  - **All Editors** sets it for every editor.
  - Under **Per Editor**, a list of the editor types picks one to set its own, whatever it leaves unset following All Editors. The list says which have their own, and **Same as All Editors** beside it clears it.
  - Each level has a **Picture** heading over the picture with its Dim and Blur, and an **Effects** heading over the stack, with a rule between them. An area's Editor Settings has the same headings.
  - A third card, **Sign-in Screen**, sets what's behind the sign-in page, with the same headings. With nothing under it, the page is plain. **Same as All Editors**, off by default, shows All Editors' instead. A line says it's seen by anyone who reaches the page, as it shows before signing in: the engine serves it, and only it, without a session ([sign-in/signing-in.md](../../architecture/sign-in/signing-in.md#what-shows-before-signing-in)).

  An area can set its own over both in its sidebar's Editor Settings, except a Dashboard area. There the dashboard's background is used, and what the dashboard leaves unset is Preferences' for dashboards ([Background](../dashboard/dashboards.md#background)).
- **Node Editor:**
  - **Noodle Curving**, how much the node editor's links curve, 0 for straight to 10, 4 by default, as Blender's ([Links](../node-editor/nodes-and-links.md#links));
  - a colour for each kind of zone's region (Repeat Zone, For Each Zone), as Blender's theme has, listed from the engine's zone nodes ([zones/inspecting-and-editing.md](../../graph/zones/inspecting-and-editing.md#in-the-node-editor)).
- **Maximized Area:** an **Outline** round an area while it's maximized, on by default, so it isn't taken for a workspace of one area ([window/workspaces.md](../window/workspaces.md#areas)). It has its **Colour** (Primary, Accent or a custom one, as an effect's) and **Opacity**, 60 % by default.
- **Reset All…**, in Theme's header, asks, then puts everything back.

## Where they're kept

They're saved with the window's layout (`config/layout.json`, under `appearance`), as Blender keeps its theme in the user's preferences rather than in a file. They're kept in the browser's storage too, the theme's CSS with them, so the window is drawn in its theme before the layout and the themes load. They're view state, so they have no nodes ([architecture/operations/how-it-works.md](../../architecture/operations/how-it-works.md#not-operations)).
