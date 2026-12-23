# Backgrounds

> Status: Implemented.

Any editor can have a picture behind it, with effects such as rain, snow or a grid drawn over it. This page covers the settings, the levels they're set at, each effect's settings, and how the effects are drawn.

## A background's settings

A background is four settings:

- **Picture:** picked in the file dialog, from the files or the images kept as resources. It's copied into JIG's `config/backgrounds/`, named by its content, so it keeps showing when the original moves, and an earlier one can come back. Pictures that neither the layout (the sign-in screen's among them) nor a dashboard's [area widget](../dashboard/placements.md#area-widgets) names any more are cleared when the engine starts.
- **Dim** (0–100 %, **50 %** unless set): how far the picture fades into the editor's own colour, darker in the dark theme and lighter in the light one, so what's over it reads in both.
- **Blur** (0–40 px).
- **Effects:** a stack of background effects (Grid, Dots, Gradient, Rain, Particles, Falling Code, Snow, Grain, Scanlines) drawn **over** the picture, bottom to top, each with [its settings](#effect-settings).

**Three levels.** Each level sets what it sets and leaves the rest to the one under it:

1. Preferences › Themes, for **all editors**;
2. then for **each kind** of editor ([preferences/themes.md](../preferences/themes.md));
3. then the area's **Editor Settings** › View › Background.

A level can say *no picture*, to hide one set under it, and **Same as …** clears what it set.

**Where it shows.** The background fills the area and shows wherever the editor has no background of its own: the node editor's canvas, the lists, the text, the terminal. Panels, fields and cards keep their own. The window draws it the same way for every editor (`Backdrop.svelte`), so a new editor gets it for nothing.

**Pictures of the editor's own.** What an editor shows can bring its own picture, which goes over the area's:

- a **chat's** own picture, else its **agent's** chat background ([chat/chat-editor.md](../chat/chat-editor.md));
- in the Agents editor, the selected agent's ([agents.md](../agents.md#body)).

Each is drawn with its own dim and blur, and the area's effect. Dim and Blur belong to their picture, so each level's pair applies to its own picture, and the order of pictures needs no second rule for them. The controls are one component for every picture that has them (`PictureFields.svelte`). For an agent's and a chat's picture, a drag is saved once it settles, as one request and one undo step.

**Elsewhere:**

- A **dashboard's** background is part of the dashboard instead ([dashboard/dashboards.md](../dashboard/dashboards.md#background)).
- The **sign-in screen** has one of its own, set in Preferences › Themes, drawn by the same `Backdrop` before the window is loaded ([sign-in/signing-in.md](../../architecture/sign-in/signing-in.md#what-shows-before-signing-in)).

**Saved** with the layout, as view state: backgrounds aren't undo steps, and aren't in the log. A backup carries the pictures its layout shows ([library/sharing/exporting.md](../../library/sharing/exporting.md#backups-and-shared-packages)).

## Effect settings

A background's effects are a **stack**, so more than one runs at once: grain over particles, say. It's a list with the top layer first, as a picture editor lists its layers (`EffectStack.svelte`).

- **Add Effect** puts one on top. It can be any effect, the same one more than once if wanted, up to eight.
- Each row folds open to its settings, its ✕ removes it, and its grip drags it into order.
- Up and Down on the grip move it a place, as do **Move Up** and **Move Down** in its menu. A click on the grip or a right-click on the row opens that menu, which also has Remove.
- An empty stack draws no effect.

Each layer's settings are every option the design system's background component has (`EffectFields.svelte`):

| Effect | Settings |
|---|---|
| Grid | Colour, Opacity, Size (Small, Medium, Large), Pulses (Off, Few, Many): light travelling along its lines |
| Dots | Colour, Opacity, Size, Twinkle (Off, Some, Lots): dots growing and fading at random |
| Gradient | Colour, Opacity, Direction (eight, by where it fades toward) |
| Rain | Colour, Opacity, Size, Speed (Slow, Normal, Fast), Amount (Sparse, Normal, Dense), Splatter |
| Particles | Colour, Opacity, Size, Random Sizes, Speed, Amount, Pointer (None, Attract, Repel): what they do while the pointer is over the area, Strength (%) while it does something, Lines: near points joined |
| Falling Code | Colour, Opacity, Size, Speed, Amount, Characters (Digits, Letters, Symbols, Icons, Custom Text: any of them, at least one), Text while Custom Text is checked |
| Snow | Colour, Opacity, Size, Speed, Amount, Wind (None, Left, Right) |
| Grain | Colour, Opacity, Size, Moving: a new grain many times a second |
| Scanlines | Colour, Opacity, Size: how far apart the lines are, Rolling: a band rolling down through them |

**Colour** is the theme's Primary or Accent, which follow the palettes, or **Custom**, a colour of the user's own from the colour picker beside it. Its opacity is the Opacity setting, so the picker's own alpha is left out.

**Unless set,** each effect looks as it always has:

| Effect | Default |
|---|---|
| Grid | Primary at 5 %, no pulses |
| Dots | Primary at 30 %, still |
| Gradient | Primary at 10 %, toward the bottom right |
| Rain | Accent at 20 %, sparse |
| Particles | Primary at 30 %, one size, joined by lines, leaving the pointer alone |
| Falling Code | Accent at 30 %, digits and letters |
| Snow | Primary at 40 %, without wind |
| Grain | Primary at 10 %, moving |
| Scanlines | Primary at 10 %, still |

Pulses and twinkles are the layer's colour, six times as strong, and are hidden under Reduce Motion.

### Levels and stacks

- **A level sets the whole stack, or none.** A level that sets none shows the stack under it, named beside the level ("All Editors (Rain, Grid)"). Changing anything there makes it the level's own, starting with the same layers.
- **A layer's settings are layered one at a time,** as the rest of a background's are. What a layer leaves unset comes from the layer under it that it came from, else from the first layer of its effect there. So a Rain speed set in Preferences for all editors holds in an area that only makes the rain dense.
- **Going back.** The ↺ beside Add Effect, or **Same as …**, goes back to the stack under it.
- **A dashboard** keeps its own stack the same way, over Preferences' for dashboards ([dashboard/dashboards.md](../dashboard/dashboards.md#background)).
- **Older backgrounds.** A background saved before stacks, with one effect, reads as a stack of that one, its settings kept. One that chose no effect but changed an effect's settings (Rain made dense) gives them to the layers of that effect under it, and keeps them until its stack is changed.

### How they're drawn

- **Particles** drift on a canvas (`BGParticles.svelte`), as many as fit the area's size, at most 160, as their lines cost the square of how many there are. Attract draws them into a ring round the pointer and Repel pushes them away, and both let go as the pointer leaves. Strength, 50 % unless set, is how far the pointer reaches (60 px at none, 360 at full) and how hard it pulls. Random Sizes gives each point a size of its own, from under half the Size set to nearly twice it, small ones more often.
- **Falling Code** is columns of characters falling on a canvas (`BGCode.svelte`), the leading one brightest and the rest fading behind it, now and then changing as they fall. Amount is how many columns have a drop at once. The characters are any of the sets checked, mixed: digits, Latin letters, symbols, a few dozen of Lucide's icons, and Custom Text. Custom Text is up to 200 characters of the user's own (JIG unless set), which reads down each column in order and never changes as it falls, so its words stay whole.
- **Snow** drifts down on a canvas (`BGSnow.svelte`), each flake swaying as it falls, the larger ones nearer, stronger and faster, as many as fit the area, at most 400. Wind blows it to the screen's left or right, rising and falling slowly.
- **Grain** is a film's specks over everything (`BGGrain.svelte`), drawn from a few tiles of noise made once, each speck the Size set (1, 2 or 3 px). Moving, it's new some 24 times a second, as film's is.
- **Scanlines** are a screen's thin lines (`BGScanlines.svelte`), in CSS, with a brighter band rolling down through them when Rolling is on.
- **Reduce Motion** is the system's, or Preferences › Interface's own, either one ([preferences/interface.md](../preferences/interface.md)). Under it, every effect is drawn once and stays still, Rain's drops hanging part of the way down without splashing.
- **Out of sight.** Effects also stop while they can't be seen: the window hidden, or their area off screen, as a canvas's window panned away or a dashboard scrolled (`Backdrop.svelte`).
- **Cheap in many areas.** Rain is drawn on a canvas, and Falling Code draws again only the columns where something moved, so many areas of them stay cheap (`npm run perf -- effects`).
- **Sharp at any scale.** The canvas effects (Rain, Particles, Falling Code, Snow and Grain) are drawn at the screen's density, followed as the window moves to a screen of another density. Their sizes, speeds and spacing are in rem, as the rest of the window's are, so they grow with the [Resolution Scale](../preferences/interface.md) (`canvas-scale.svelte.ts`).
- **Shared code.** The canvas effects are drawn by modules of their own (`components/effects/`), which the design system's components and a published page's script both run. A layout's pages and containers take the same stack ([layout-editor/layout.md](../layout-editor/layout.md#background-effects)).

Blender has no background effects. A stack follows how picture editors layer, top first.
