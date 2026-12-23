# Themes

> Status: **Implemented**: what a theme sets and its format, [themes as assets](#themes-as-assets), the window's theme picked in Preferences, the [Theme Editor](../editors/theme-editor.md), each [kind of control](#controls)'s own colours and roundness, [font files](fonts.md) for a theme to name, a Layout or a template drawn in [a theme of its own](../editors/layout-editor/pages.md#its-theme), and [the Themes skill](../ai/skills/features.md#the-themes-skill), with which agents make and change themes. `npm run check` keeps the tables below true to the design system's CSS and to the engine's own table (`themes`, `scripts/themes.mjs`). JIG Default's look changed in 0.5; the one before is kept as [JIG Classic](#themes-as-assets).

A theme is a whole look, as Blender's Themes are. It holds the design system's colours on both sides, light and dark, the palettes behind them, its tokens, and each kind of control's own colours.

A theme sets only what differs from **JIG Default**, the design system as it is. So the rest follows JIG Default as it changes from one version to the next.

## What a theme sets

Every variable a theme sets is in the tables below, under the name it's saved by. The design system has more (`src/lib/styles/`); [Not set](#not-set) lists the rest, and why.

### Palettes

Each role (primary, accent and the rest) is drawn from one of the design system's palettes (`colours/primitives/`).

- **A palette** has eleven shades, 50 to 950, mapped to the role's: `--primitive-primary-500` is the palette's 500.
- **A colour given as a role's shade** follows the palette picked for it.
- **The palettes** are the 25 that Preferences offers (amber to zinc), and `neutral`, greys without a tint.
- **The role `neutral`** is drawn from one as the others are, so the Neutral palette's own shades are named apart from it (`--primitive-neutral-palette-*`).

| Role | JIG Default | What it colours |
|---|---|---|
| `primary` | `blue` | Selection, primary buttons, focus and links |
| `accent` | `orange` | Running nodes and highlights |
| `success` | `emerald` | Success: what finished, what's on |
| `info` | `sky` | Information |
| `warning` | `amber` | Warnings |
| `error` | `rose` | Errors and what's invalid |
| `neutral` | `mist` | The greys: text, backgrounds, borders. A cool or warm grey (`slate`, `zinc`, `stone`, `mauve`, `olive`, `mist`, `taupe`) tints the whole window, and `neutral` doesn't. Its white (0) and black (1000) stay |

### Colours

A colour has a value for each side, saved under `light` and `dark`. It's written as one of these:

- **A shade:** a palette's or a role's name and a step, `slate-300` or `primary-600`; a role's follows its palette. Steps are 50, 100 to 900 by hundreds, and 950; `neutral` has 0 and 1000 too.
- **A shade at an opacity**, 0 to 100 %, after a slash: `neutral-900/50`.
- **Any colour**, as hex: `#RRGGBB` or `#RRGGBBAA`.
- **One of the colours here, followed**, for a [kind of control](#controls)'s colours only: `@bg-surface`, or at an opacity, `@primary/45`. It changes as that colour does, on either side.

The [Theme Editor](../editors/theme-editor.md#the-sidebar) warns about a text colour that lacks contrast with the background it's on. The focus ring's JIG Default is the Primary colour itself, so it follows Primary unless a theme sets it.

#### Primary and accent

| Colour | Light | Dark | What it colours |
|---|---|---|---|
| `primary` | `primary-500` | `primary-500` | The primary colour: selection, primary buttons, a maximized area's outline |
| `primary-subtle` | `primary-100` | `primary-900` | A faint primary: a primary chip's ground, an avatar's |
| `accent` | `accent-500` | `accent-500` | The accent: running nodes, highlights |
| `accent-subtle` | `accent-100` | `accent-900` | A faint accent: the spreadsheet's highlighted cells, a Layout's accent surface |

#### Text

| Colour | Light | Dark | What it colours |
|---|---|---|---|
| `text-primary` | `neutral-950` | `neutral-50` | Body text and headings |
| `text-secondary` | `neutral-600` | `neutral-400` | Labels and quieter text |
| `text-tertiary` | `neutral-500` | `neutral-500` | Hints, placeholders, muted icons |
| `text-on-primary` | `neutral-950` | `neutral-1000` | Text on the primary colour, a primary button's |
| `text-input` | `neutral-800` | `neutral-200` | What's typed in a field |
| `text-inverse` | `neutral-50` | `neutral-900` | Text on the inverse background: tooltips |
| `text-link` | `primary-700` | `primary-400` | Links |
| `text-link-hover` | `primary-800` | `primary-300` | A link pointed at |
| `text-link-visited` | `primary-900` | `primary-100` | A link visited |
| `text-disabled` | `primary-400` | `primary-600` | Not used yet: disabled controls' text is `state-disabled-text` |

#### Background

| Colour | Light | Dark | What it colours |
|---|---|---|---|
| `bg-base` | `neutral-50` | `neutral-950` | The window's and the editors' ground |
| `bg-subtle` | `neutral-50` | `neutral-950` | Panels and quiet areas set off from it |
| `bg-inverse` | `neutral-900` | `neutral-100` | Tooltips |
| `bg-surface` | `neutral-100` | `neutral-900` | Headers, sidebars, nodes, cards |
| `bg-surface-raised` | `neutral-0` | `neutral-800` | What lifts off a surface: menus, pop-overs |
| `bg-overlay` | `neutral-900/50` | `neutral-900/70` | Behind a dialog |
| `bg-shadow` | `neutral-900/10` | `neutral-1000/25` | Shadows |

#### Border

| Colour | Light | Dark | What it colours |
|---|---|---|---|
| `border-default` | `neutral-200` | `neutral-800` | Borders and rules |
| `border-hover` | `neutral-300` | `neutral-700` | A border pointed at |
| `border-error` | `error-500` | `error-500` | An invalid field's border |
| `border-focus` | `primary-500` | `primary-500` | A focused field's border, and the focus ring round any control |
| `border-strong` | `neutral-400` | `neutral-600` | Controls' borders: buttons, checkboxes, a field pointed at |

#### State

| Colour | Light | Dark | What it colours |
|---|---|---|---|
| `state-disabled-bg` | `neutral-100` | `neutral-900` | A disabled control's ground |
| `state-disabled-text` | `neutral-400` | `neutral-600` | A disabled control's text |
| `state-focus-ring` | `primary-500/20` | `primary-500/30` | The glow round the focus ring |
| `state-highlight` | `primary-100` | `primary-900` | What's picked in a group: a radio group's option, a table's row |
| `state-hover` | `neutral-900/5` | `neutral-50/10` | What's pointed at |
| `state-pressed` | `neutral-900/10` | `neutral-50/15` | What's pressed |
| `state-selected` | `primary-100` | `primary-900` | A list's selected option: pickers, a range's days |
| `state-skeleton` | `neutral-200` | `neutral-800` | Not used yet: placeholders while loading |

#### Feedback

Each kind has a colour for its icon, badge and border, a subtle one for a message's ground, and one for the message's text on it.

| Colour | Light | Dark | What it colours |
|---|---|---|---|
| `feedback-error` | `error-500` | `error-500` | An error's icon, badge and border |
| `feedback-error-subtle` | `error-100` | `error-900` | An error message's ground |
| `feedback-error-text` | `error-800` | `error-200` | An error message's text |
| `feedback-info` | `info-500` | `info-500` | Information's icon, badge and border |
| `feedback-info-subtle` | `info-100` | `info-900` | Information's ground |
| `feedback-info-text` | `info-800` | `info-200` | Information's text |
| `feedback-success` | `success-500` | `success-500` | Success's icon, badge and border |
| `feedback-success-subtle` | `success-100` | `success-900` | Success's ground |
| `feedback-success-text` | `success-800` | `success-200` | Success's text |
| `feedback-warning` | `warning-500` | `warning-500` | A warning's icon, badge and border |
| `feedback-warning-subtle` | `warning-100` | `warning-900` | A warning's ground |
| `feedback-warning-text` | `warning-800` | `warning-200` | A warning's text |
| `feedback-undetermined` | `neutral-500` | `neutral-500` | A status not known yet: its badge |
| `feedback-undetermined-subtle` | `neutral-100` | `neutral-900` | Its ground |
| `feedback-undetermined-text` | `neutral-800` | `neutral-200` | Its text |

#### Ratings and charts

Charts' eight colours are in a fixed order, stepped for each side so neighbours stay apart for colour-blind readers ([graph/charts.md](../graph/charts.md#colours)). A theme that changes them takes that job on.

| Colour | Light | Dark | What it colours |
|---|---|---|---|
| `star` | `amber-400` | `amber-400` | A rating's stars |
| `chart-1` | `#2A78D6` | `#3987E5` | A chart's first series |
| `chart-2` | `#EB6834` | `#D95926` | Its second |
| `chart-3` | `#1BAF7A` | `#199E70` | Its third |
| `chart-4` | `#EDA100` | `#C98500` | Its fourth |
| `chart-5` | `#E87BA4` | `#D55181` | Its fifth |
| `chart-6` | `#008300` | `#008300` | Its sixth |
| `chart-7` | `#6250D6` | `#9085E9` | Its seventh |
| `chart-8` | `#E34948` | `#E66767` | Its eighth |
| `chart-low` | `#CDE2FB` | `#184F95` | The low end of a scale of magnitude: a heatmap's, a map's |
| `chart-high` | `#104281` | `#CDE2FB` | Its high end |

### Tokens

Tokens are the same on both sides, saved under `tokens`.

- **A scale** is set by its base, and the factor each step is from the one before, so radii, spaces and type stay in proportion. A factor is usually one of the design system's ratios, 1.067 (a minor second) to 1.618 (the golden ratio).
- **A font family** is a list of names, tried in order, with the role's generic family (sans-serif, monospace or serif) after them. A [font added to JIG](fonts.md) is named by its family's name, and a package carries it with the theme.
- **A shadow's** colour is `bg-shadow`. Its offset, blur and spread are pixels; those not given are 0.

| Token | JIG Default | What it sets |
|---|---|---|
| `radius-base` | `0.25` | The small radius, in rem, most controls': how round things are |
| `radius-factor` | `1.333` | Each radius step's ratio to the one before |
| `space-base` | `1` | The medium space, in rem: how dense the window is |
| `space-factor` | `1.25` | Each space step's ratio |
| `font-size-base` | `1` | Body text's size, in rem; the type scale steps from it |
| `font-size-factor` | `1.25` | Each type step's ratio |
| `border-width-sm` | `1` | Most borders, in pixels |
| `border-width-md` | `2` | Heavier borders: what's selected or focused |
| `border-width-lg` | `4` | The heaviest: bars that mark something |
| `font-family-display` | `["Tahoma"]` | Headings |
| `font-family-body` | `["Tahoma"]` | Everything else |
| `font-family-mono` | `["Courier New"]` | Code, and values shown as code |
| `font-family-quote` | `["Garamond"]` | Quotations |
| `shadow-xs` | `{"y": 1, "blur": 1}` | Not used yet: the faintest |
| `shadow-sm` | `{"y": 1, "blur": 2}` | Notes on a canvas, a document's pages |
| `shadow-md` | `{"y": 2, "blur": 4}` | Most raised things: dropdowns, pop-overs, dialogs, the view's buttons |
| `shadow-lg` | `{"y": 4, "blur": 8}` | Menus, suggestions and the notifications panel |
| `shadow-xl` | `{"y": 8, "blur": 16}` | Not used yet |
| `shadow-2xl` | `{"y": 16, "blur": 32}` | Not used yet |
| `shadow-inner` | `{"y": 1, "blur": 2}` | Not used yet: inset, as into a well |

### Controls

Each kind of control has colours of its own, as Blender's Themes give each kind of widget its Outline, Inner, Inner Selected, Item, Text and Text Selected. Its components draw with them rather than the colours above, so a theme can set its buttons or fields apart.

- **Its colours** are saved under `light` and `dark` as `<kind>-<part>` (`button-inner`), each a colour like any other. Each one's JIG Default follows one of the colours above, the same on both sides, so a kind changes with them until a theme sets it.
- **Its roundness**, `<kind>-roundness` under `tokens`, multiplies its components' radius, whatever their size: 0 to 4, and JIG Default's is 1.

A round part (a switch, a slider's track and thumb, a progress bar, a segmented control, tabs, a tag) is round at 1, its radius half its height, and square at 0. A scroll bar has no roundness: the browser draws its shape. A part a kind doesn't draw is shown as `—`.

| Kind | Outline | Inner | Inner selected | Item | Text | Text selected | Its components |
|---|---|---|---|---|---|---|---|
| `button` | `@border-strong` | `#00000000` | `@primary` | — | `@text-primary` | `@text-on-primary` | Button (Outline), SplitButton's, Pagination's pages (the current one selected), CounterInput's − and + |
| `button-primary` | `@primary` | `@primary` | — | — | `@text-on-primary` | — | Button (Solid) and SplitButton's: what a form or dialog does |
| `button-tool` | — | `#00000000` | — | — | `@text-secondary` | — | Button (Ghost): headers' and toolbars' buttons, and a field's own (a picker's icon, NumberField's arrows) |
| `field` | `@border-default` | `@bg-surface` | — | — | `@text-input` | — | TextField, TextArea, PasswordInput, PhoneInput, PinInput, TagInput, SearchInput, and the page's own fields |
| `number` | `@border-default` | `@bg-surface` | — | `@primary/45` | `@text-input` | — | NumberField (the item its fill over a factor's bounds), CounterInput |
| `pulldown` | `@border-default` | `@bg-surface` | — | — | `@text-primary` | — | Select, DatePicker, TimePicker and MultiSelect's buttons |
| `checkbox` | `@border-default` | `#00000000` | `@primary` | `@bg-base` | `@text-primary` | — | Checkbox and CheckboxGroup: the box, checked in Inner Selected, its check mark the Item, its label beside it |
| `radio` | `@border-default` | `#00000000` | `@state-highlight` | `@primary` | `@text-secondary` | `@text-primary` | RadioGroup: each choice's row, the one chosen in Inner Selected, its circle's ring the Item |
| `segmented` | `@border-default` | `@bg-base` | `@bg-surface` | — | `@text-secondary` | `@text-primary` | SegmentedControl: the group, the choice made in Inner Selected |
| `switch` | — | `@text-primary/20` | `@primary` | `@bg-base` | `@text-primary` | — | Switch: its track, on in Inner Selected, its thumb the Item |
| `slider` | — | `@border-default` | — | `@primary` | `@text-primary` | — | Slider and RangeSlider: the track, its fill and the thumb's ring the Item, the value shown; the thumb Surface |
| `progress` | — | `@text-primary/12` | — | `@accent` | `@text-secondary` | — | ProgressBar, ProgressRing and Meter's track; the fill the Item unless the caller gives one (a run's success), Meter's its feedback colour |
| `box` | `@border-default` | `@bg-surface` | — | — | `@text-primary` | — | Card and Accordion |
| `menu` | `@border-default` | `@bg-surface` | — | — | `@text-primary` | — | A menu's or a picker's panel: PopupMenu, MegaMenu, PickerPanel, Dropdown, ContextMenu, SuggestionList, Popover |
| `menu-item` | — | `#00000000` | `@primary/25` | `@primary` | `@text-primary` | `@text-primary` | Their items, and the command palette's: the one pointed at or arrowed to in Inner Selected, a check mark the Item |
| `pie` | `@border-default` | `@bg-surface` | `@primary` | `@text-secondary` | `@text-primary` | `@text-on-primary` | PieMenu's wedges (`PieRing`), as Blender's Pie Menu widget: the one pointed at in Inner Selected, each icon the Item; the name in the centre is in Inner and Text too, as the pie's own rather than a tooltip |
| `tooltip` | — | `@bg-inverse` | — | — | `@text-inverse` | — | Every tooltip (TooltipLayer) |
| `scrollbar` | — | `#00000000` | — | `@border-strong` | — | — | Every scroll bar: its track the Inner, its thumb the Item |
| `list-item` | — | `#00000000` | `@primary/22` | — | `@text-primary` | `@text-primary` | ListRow, Table's and TreeView's rows, and the editors' lists, trees and tiles: the one selected or shown in Inner Selected |
| `tab` | — | `@state-hover` | `@bg-surface` | — | `@text-secondary` | `@text-primary` | Tabs (a sidebar's, a spreadsheet's sheets): the well they sit in, the one shown in Inner Selected |
| `tag` | `@border-default` | `@state-hover` | — | — | `@text-secondary` | — | A neutral Badge (outlined, its Outline), TagInput's tags, a model's abilities; a badge given a colour keeps it |
| `compact` | — | `@bg-base` | — | `@primary/45` | `@text-secondary` | — | Every compact control's ground, its fill (a factor's, the segment chosen) and its label, whatever its kind (`--control-compact-*`) |

Whatever its kind:

- **A compact control** (a sidebar's, a node's) draws on Compact Controls' ground, fill and label. Its radius is Compact Controls' roundness times its own kind's.
- **Pointing at a control or a row** draws with State's Pointed At. A menu's item uses its kind's Inner Selected instead, and a primary button its Inner mixed a fifth toward Text.
- **Focusing a control** draws with Border's Focus and the Focus Ring.

### Not set

| Variables | Why a theme doesn't set them |
|---|---|
| `--radius-*`, `--space-*`, `--font-size-*` | The steps of the scales above, made from their base and factor |
| `--radius-none`, `--radius-circle`, `--radius-pill`, `--border-width-none` | Shapes rather than sizes |
| `--size-*` | Icons' and controls' sizes, kept so a theme can't break a layout; the Resolution Scale sizes them ([editors/preferences/README.md](../editors/preferences/README.md)) |
| `--font-weight-*`, `--font-leading-*`, `--font-tracking-*` | The same for every font |
| `--shadow-focus-ring` | Made from `border-focus` and `state-focus-ring`: a solid 2px ring with the glow round it |
| `--scale-*` | The ratios a factor is picked from |
| `--opacity-*`, `--z-*`, `--breakpoint-*`, `--aspect-ratio--*`, `--duration-*`, `--ease-*`, `--blur-*` | How the window works rather than how it looks |
| `--control-compact-*` | Compact controls' sizes, kept so a theme can't break a layout; their ground, fill, label and corners follow [Compact Controls'](#controls), and a container may set them over it |

The palettes' own shades (`--primitive-*`) aren't set either: a theme picks among them, or gives any colour.

## Saved as

A theme is JSON holding only what differs from JIG Default; a value set back to JIG Default's is dropped. Beside what it sets are its id, name and asset metadata ([below](#themes-as-assets)).

```json
{
  "format": "jig.theme",
  "version": 2,
  "id": "4f0c…",
  "name": "Harbour",
  "description": "Teal and slate, for the harbour office",
  "catalogue": null,
  "tags": [],
  "author": "",
  "licence": "",
  "copyright": "",
  "preview": "",
  "palettes": { "primary": "teal", "neutral": "slate" },
  "light": { "bg-surface-raised": "neutral-50", "text-link": "#0B6E79" },
  "dark": { "bg-base": "slate-950", "bg-overlay": "neutral-1000/60" },
  "tokens": {
    "radius-base": 0.375,
    "font-family-body": ["Inter", "Tahoma"],
    "shadow-md": { "y": 3, "blur": 6 }
  }
}
```

- **Keys are the tables' names:** a colour's is its variable's without `--colour-`, a token's without `--`, and a kind of control's `<kind>-<part>` and `<kind>-roundness`. The engine keeps them, with JIG Default's values, in `engine/jig/themes/keys.json`, which `npm run check` holds to these tables.
- **`version`** is the format's, so a theme is brought up to date when it's read, as a Layout is: for a key the design system renames, or a JIG Default that changes. Version 2 (0.5) changed JIG Default's palettes, and its light side's text on the primary and links. So a version 1 theme is given the old value of each of those it didn't set (JIG Classic's, below), and keeps its look (`themes/store.py`).
- **A value that can't be read**, or a key JIG doesn't know, is refused when a theme is made or changed, by the Theme Editor and the nodes alike, naming it (`themes/values.py`). That's a step a palette hasn't, an opacity past 100, a size outside its bounds, a font's name with a quote or a brace, a followed colour that's a kind of control's own, or a colour that follows another when it isn't a kind's.
  - One already in a file, from a later JIG, is kept and ignored.
  - A package's theme is checked as it's imported, as one made here is. It's refused naming its section and key, or when it's past 256,000 bytes. Only a key JIG doesn't know, a later JIG's, is kept as it came.
- **A font family** may be given as text, names separated by commas, and is kept as a list; a shadow's zeros are dropped, and hex is kept in capitals.
- **Applied**, a theme's values become the design system's variables, over its own on the page's root (`themeCss`, `src/lib/editors/theme/theme-css.ts`): each palette's shades, each colour on its side, and each token, with a scale's steps following its base and factor.
  - Its rules are the design system's own with `:root` doubled, so they win whatever order the page loads them in.
  - A colour set on the light side is put back to the dark one in the dark blocks.
  - A kind of control's colours, declared once (`colours/controls.css`), go in each side's blocks themselves.
  - Only what reads as a value is written, so a theme can't put anything else into the page's CSS.

  The window's theme is picked in [Preferences › Themes](../editors/preferences/themes.md).

## Themes as assets

Themes are assets of their own kind, `theme` ([assets.md](assets.md#kinds)). A theme is a document in `data/themes/<id>.json`, key `theme:<id>`. It's listed in the Resource Manager and with every kind's assets (`GET /api/assets`), filed in catalogues, shared in packages and described by Draft Description, as the other kinds are. Like a skill, a theme is always an asset, since being picked is all it's for. So its metadata is its own fields, and it has no Mark or Clear Asset.

- **Built in:** the themes JIG ships are read from the app itself (`engine/jig/themes/built_in/`), never copied into the data folder. So every install has them, and each version of JIG brings its own.
  - Nobody changes or deletes one, the nodes included (HTTP 423). **Duplicate** makes a copy to change, as Blender's preset themes are saved under a new name.
  - A package never carries one, since every install has it. An import refuses a package whose theme has a built-in one's id.
  - They're listed first, JIG Default and then JIG Classic. Each one's text passes the Theme Editor's contrast check on both sides, as JIG Default's does:

| Theme | What it sets |
|---|---|
| **JIG Default** | Nothing: the design system as it is. Since 0.5 that's Mist greys, a blue primary and an orange accent, and on the light side dark text on the primary and darker links |
| **JIG Classic** | JIG Default's look before 0.5: Neutral greys, an indigo primary and a rose accent, and on the light side white text on the primary and lighter links |
| **High Contrast** | Darker secondary and tertiary text, links and borders on the light side, lighter on the dark, and a stronger focus ring on both: a darker ring on the light side, a lighter one on the dark, each with a brighter glow |
| **Slate** | Slate greys, with sky as the primary colour and a rose accent |
| **Warm** | Stone greys, an amber primary and a teal accent; warnings orange, apart from the primary |

- **Who uses one:** the window, picked in Preferences › Themes; and a Layout, a Page or a template, picked in its Layout tab and drawn in it wherever it's shown and rendered ([editors/layout-editor/pages.md](../editors/layout-editor/pages.md#its-theme)). A layout is listed among its theme's users.
- **In the Resource Manager** ([editors/resource-manager.md](../editors/resource-manager.md)): **New Theme** makes one that sets nothing, and **Duplicate Theme** (right-click, the Resource menu, the sidebar's Duplicate) makes a copy, named after it. Themes are renamed, filed, described and deleted as the other kinds are; a built-in one's sidebar is read only. Opening one shows it in the [Theme Editor](../editors/theme-editor.md).

### Nodes

Everything the Resource Manager and the Theme Editor do to themes, a node does, through the same operations (`operations/themes.py`, [architecture/operations/README.md](../architecture/operations/README.md)), in *Dashboards › Themes*:

| Node | Endpoint | What it does |
|---|---|---|
| List Themes | `GET /api/themes` | Every theme, the built-in ones first, each with what it sets |
| Get Theme | `GET /api/themes/{id}` | One theme |
| Create Theme | `POST /api/themes` | A new theme, a copy of From (a theme's key) or setting nothing |
| Update Theme | `PATCH /api/themes/{id}` | Its name, metadata, and what it sets: each section's keys set over what it has, a key's null putting it back to JIG Default's, a section's null every key |
| Delete Theme | `DELETE /api/themes/{id}` | Deletes one of the user's |

Agents make and change themes with these through [the Themes skill](../ai/skills/features.md#the-themes-skill).
