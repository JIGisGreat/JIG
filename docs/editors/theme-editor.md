# Theme Editor

> Status: **Implemented**, with every kind of control: buttons and fields; choices, sliders, progress and boxes; and menus, lists, tabs, tags and compact controls. [Font files](../library/fonts.md) are offered in its font families' fields.

The Theme Editor, editor type `theme`, shows one [theme](../library/themes.md) whole and changes it, as Blender's Preferences › Themes does. The sidebar holds what the theme sets, and the body draws the design system's components in it. It follows Blender's Themes where this document is silent.

## The header

- **The theme shown**, a browser of every theme ([window/area-header.md](window/area-header.md#browsers)): **New Theme**, Recent the last changed, All by catalogue, the built-in ones marked. An area that hasn't picked one shows the window's theme. A theme of the user's is renamed in its name field, as a workflow is; a built-in one's name is read only.
- **Duplicate**, on a built-in theme. JIG's own themes are read only, as Blender's presets are, so Duplicate makes a copy, named after it, and shows it here to change.
- **Light and Dark** (the sun and moon): which side of the theme is shown and changed, whatever the window's is. An area that hasn't picked one shows the window's side.
- **Theme** menu: New Theme, Duplicate Theme, **Use for the Window** (the window's theme, as [Preferences › Themes](preferences/themes.md) picks it; ticked when it is), and Delete Theme, for the user's own.
- **View** menu: the side (the window's, Light or Dark), Sidebar (N), and Area.

A theme is opened here from the Resource Manager (double-click, [resource-manager.md](resource-manager.md)), from Preferences › Themes (**Edit in Theme Editor**), and from a layout's Theme in the Layout Editor (**Open**, [layout-editor/pages.md](layout-editor/pages.md#its-theme)). It opens in this workspace's Theme Editor, or one opened as [Preferences › Interface](preferences/README.md) says.

## The gallery

The body draws the design system's components in the theme shown and on the side picked, whatever the window's are:

- text in each of its colours, and a link, code and a quotation in their fonts;
- buttons and fields, an invalid one too;
- checkboxes, switches, radio buttons, segmented controls and sliders, each full size and compact;
- a progress bar, ring and meter, an accordion and a card;
- a menu with an item pointed at and one checked, a list's rows with one selected, a tooltip, a scroll bar, a pie menu with a slice pointed at, tabs, and tags;
- the four kinds of message, and badges;
- State's colours on items, a focused control, and a dialog over its overlay;
- and a chart's eight colours, its scale and a rating.

It's for looking at: nothing in it does anything. But clicking anything in it **picks the sidebar's section that sets it**:

- a control picks its kind's section ([themes.md](../library/themes.md#controls));
- the rest pick the colours or tokens drawn: text opens Text; a heading, code or a quotation Fonts; a message, the Danger button or the Undetermined badge Feedback; the Primary and Accent badges Primary and Accent; State's samples State; the dialog Background; and the chart and rating Ratings and Charts.

What's picked is outlined, and its section is opened and scrolled to, the others closed. While a section is pointed at, what it sets is outlined, dashed. Compact Controls (which every compact control draws on), Palettes, Sizes and Shadows are opened from the sidebar.

The gallery is drawn in the theme by declaring the design system's own variables again on it, then the theme's over them (`themeStyle`, `src/lib/editors/theme/theme-css.ts`). So a scale's steps, and a colour made of a role's shade, are worked out from the theme shown rather than the window's. A change shows in the gallery as it's made, and only there, unless the window is drawn in the same theme.

## The sidebar

The sidebar holds what the theme sets, in sections that close, as [themes.md](../library/themes.md#what-a-theme-sets) tables it:

1. **Palettes**.
2. The colours, on the side shown: Primary and Accent, Text, Background, Border, State, Feedback, Ratings and Charts.
3. Each [kind of control](../library/themes.md#controls), its colours on the side shown and its roundness (a scroll bar has none: the browser draws its shape): Buttons, Primary Buttons, Tool Buttons, Text Fields, Number Fields, Pulldowns, Checkboxes, Radio Buttons, Segmented Controls, Switches, Sliders, Progress Bars, Boxes, Menus, Menu Items, Pie Menus, Tooltips, Scroll Bars, List Items, Tabs, Badges and Tags, Compact Controls.
4. The tokens, the same on both sides: Sizes, Fonts, Shadows.

A section's title counts what the theme sets in it. A key it sets has its name in bold, and a reset beside it, back to JIG Default's. A built-in theme's fields are read only, with Duplicate above them.

- **A palette:** each role's, from the design system's palettes.
- **A colour:** a swatch of it as the gallery draws it, then a palette, its shade, and its opacity in %. The palettes are the theme's roles first (so the colour follows the palette picked for one), then every palette, then **Custom**, which gives any colour, picked from the swatch.
  - A kind of control's colour may be a **Theme Colour** too: one of the colours above, picked by name, at an opacity. It follows that colour as it changes, as its JIG Default does.
  - A **text colour** that lacks contrast with the background it's on is warned about, with its ratio: 4.5:1 for text, as WCAG's AA asks, and 3:1 for faint text (hints and placeholders). A kind's Text is checked against its Inner, unless it's drawn beside the control, as a checkbox's label is. The built-in themes' text passes on both sides.
- **A token:**
  - a size in rem or pixels, a ratio, and a kind's roundness (times its radius, 0 to 4), as numbers, within the bounds the engine takes;
  - a font family as names separated by commas, tried in order, with a menu of the [fonts added to JIG](../library/fonts.md) beside it, one picked put first;
  - a shadow as its offset, blur and spread in pixels.

**Each change is an undo step** (*Set Link*, *Reset Base*), made through Update Theme, so a node does the same ([themes.md](../library/themes.md#nodes)). A drag or a run of typing shows in the gallery as it goes, and is one step once it pauses, in the theme it was made in, even if another is opened first. A theme's changes are saved as they're made: there's nothing to save, and Ctrl+S says so.

## Departures from Blender

| Blender | JIG | Why |
|---|---|---|
| Themes are edited in Preferences, every colour of every editor listed | A Theme Editor of its own, the design system's colours and tokens, with a gallery drawn in the theme | The design system's variables are what every editor draws with, and a gallery shows what each one changes |
| A theme is saved as a file of every value | A theme sets only what differs from JIG Default | So a theme follows JIG Default as it changes ([themes.md](../library/themes.md#saved-as)) |
| Widget colours: Regular, Tool, Radio, Text, Option, Toggle, Number, Slider, Box, Menu and the rest, each with all six parts | Kinds named for the design system's components, a Primary Button, a Tag and a Compact Controls kind too, each with only the parts it draws | JIG's components, not Blender's widgets; a part nothing draws would do nothing |
| A widget's colour is its own value | A kind's colour follows one of the theme's own colours by default, `@bg-surface` | So a theme that changes its surfaces or its primary colour changes its controls too, unless it sets them apart |
| Roundness is 0 to 1, a fraction of a widget's height | Roundness is 0 to 4, times the radius a kind's components have at JIG Default's; a round part's (a switch's) is half its height at 1, as Blender's | Components are drawn at several sizes, each with its radius from the scale |
| Hover and press are worked out from the inner colour | Pointing at a control draws with State's Pointed At (a primary button's, its Inner mixed a fifth toward Text), and focusing it with Border's Focus and the Focus Ring, whatever its kind | The design system's states, shared by every component |
