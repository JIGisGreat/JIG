# Design system (LIEBARRY)

Components live here, design tokens in `src/lib/styles/tokens/`, and utility classes in `src/lib/styles/utilities/`. How feature code uses them (`compact`, which component for what, tokens, utilities) is in [`src/CLAUDE.md`](../../CLAUDE.md#using-the-design-system); this guide is for writing and changing components.

## A new component

Start from `_TEMPLATE.svelte`:

```svelte
<script lang="ts">

    /* SCRIPTS */

</script>

/* Content */

<style>

    /* STYLES */

</style>
```

Props follow the standard in [`src/CLAUDE.md`](../../CLAUDE.md#svelte-components) (`interface Props`, a separate destructure, `lang="ts"`). Form components take `compact` (one row, the label inside the field on the left, helper and error text as a tooltip, `aria_label` when there's no visible label), styled from the `--control-compact-*` tokens in `tokens/controls.css` (their ground, fill, label and corners the Compact Controls kind's) so a container can restyle every compact control inside it.

## Text

A component's own text is wrapped in it (`t()`, `tip()`, [`src/CLAUDE.md`](../../CLAUDE.md#translation)); text a caller passes is the caller's to wrap. A prop that shows text and has a default (`placeholder`, `aria_label`, `*_label`) leaves the default out and shows `placeholder ?? t('Search…')`, or renames it (`heading: given_heading`) and derives it, since a default is worked out once and wouldn't follow the language; `npm run check` finds one written as a default. A value filled into a component's sentence (`noun` in "Close {noun}") comes from the caller already in the language shown.

## Two prop-to-CSS patterns

### Pattern A — Design-token enum → utility class

Use when the prop must be constrained to design system values. Props take union types from `src/lib/config/properties.ts`. The value becomes part of a utility class name that sets a shared CSS custom property.

```svelte
<!-- Component -->
<div class="card active-size-{size} active-opacity-{opacity}"></div>
```

```css
/* utilities/sizing.css sets --active-size from .active-size-* */
/* utilities/opacity.css sets --active-opacity from .active-opacity-* */
.card { width: var(--active-size); opacity: var(--active-opacity); }
```

**Available union types** (`src/lib/config/properties.ts`):

| Type | Values |
|---|---|
| `ColourList` | `'normal' \| 'dark' \| 'light' \| 'primary' \| 'accent' \| 'success' \| 'info' \| 'warning' \| 'error'` (no utility family: a component maps it to its own classes, as Divider's `divider-{colour}`) |
| `OpacityList` | `'0'` – `'100'` in steps of 5 |
| `SizeList` | `'4xs'` – `'4xl'` |
| `DirectionList` | `'0' \| '45' \| '90' \| '135' \| '180' \| '225' \| '270' \| '315'` |
| `TextAlignList` | `'left' \| 'right' \| 'center' \| 'justify'` |

**Available utility class families:**

| Class pattern | CSS property set | Source file |
|---|---|---|
| `active-opacity-{OpacityList}` | `--active-opacity` | `utilities/opacity.css` |
| `active-size-{SizeList}` | `--active-size` | `utilities/sizing.css` |
| `text-{TextAlignList}` | `text-align` | `utilities/text.css` |
| `background-blur` | `backdrop-filter` | `utilities/background.css` |
| `background-gradient` | hover gradient | `utilities/background.css` |
| `active-outline` | outline on hover | `utilities/active.css` |
| `active-glow` | box-shadow on hover | `utilities/active.css` |

### Pattern B — Freeform CSS value → inline custom property

Use when the prop accepts arbitrary CSS values (e.g. a component someone might want to colour with any CSS colour, not just a design system token). The prop is passed as an inline style that sets a component-scoped custom property.

```svelte
<!-- Component -->
<div
    class="spinner"
    style="--spinner-colour: {colour};"
></div>
```

```css
.spinner { border-top-color: var(--spinner-colour); }
```

**Rule of thumb:** if the prop maps to a named step in the design system, use Pattern A. If someone might legitimately pass `currentColor`, a hex value, or an arbitrary token, use Pattern B.

## Conventions

- **Focus ring.** Every interactive element exposes `:focus-visible` with `box-shadow: var(--shadow-focus-ring)`.
- **Labels above fields** (not compact) look the same in every form component: `--font-size-xs`, semibold, `--colour-text-secondary` (TextField's `.field-label`).
- **A kind of control's colours and roundness.** A component that's one of a theme's kinds of control (docs/library/themes.md#controls: a button, a text or number field, a pulldown…) draws with its kind's variables, `--colour-<kind>-<part>` for its outline, inner, text and the rest, never the semantic colours they follow, and its radius times `--<kind>-roundness` at every size, compact too: `calc(var(--radius-lg) * var(--field-roundness))`. A round part (a switch, a slider's track) is round at 1 and square at 0: its radius half its height times the roundness (`calc(var(--switch-size) / 2 * var(--switch-roundness))`), or `50%` times it for a square one (a slider's thumb), never `--radius-pill`, which no roundness changes.
- **One look per kind.** Every component of a kind looks the same; one that should look apart is another kind, added to `keys.json`, `colours/controls.css` and the doc's table (`npm run check` holds them together). Pointing at it and focusing it use State's and Border's colours, but for a menu's item, whose Inner Selected is the one pointed at. A list's rows, an editor's own too, draw with List Items' (`--colour-list-item-*`), never a colour of their own.
- **Border radius on triggers.** Picker-style triggers (Select, DatePicker, RangePicker, MultiSelect, ColourPicker) use `--radius-xl`. Text-input-style fields (TextField, PhoneInput) use `--radius-lg`, buttons `--radius-md`, each times its kind's roundness.
- **Panels that escape their container** (dropdowns, popovers, modals, pickers) use the `portal` action and a `position: fixed` style from `utils/popup_style.ts`, at `--z-popup` when a modal may have opened them.
- **Pickers are built from shared parts**, not each its own copy: `FormField` (the label above, the error or helper text under, a tooltip when compact), `PickerTrigger` (the button with the value, its icon and chevron, the label inside when compact; a combobox, as a `<select>` is, named by its label), `PickerPanel` (the portaled panel, closed by a click outside or Escape, one open at a time), `PickerList` with `PickerSearch` (searched, grouped options with check marks) and `CalendarMonth` (a month of days, one or a range marked; `CalendarPeriods` zoomed out). `CompactLabel` is the label in a compact control's row, `PickerTrigger`'s too, in every control but TextArea, whose compact label sits above it: filling the row, or at most 40% or 50% of it. A new picker uses them, and what they lack is added to them.
- **A component's logic can be a class** beside it when the script outgrows the markup: `Autocomplete`'s suggesting is an `AutocompleteState` (`autocomplete.svelte.ts`), given its props through getters. `ColourPanel` draws its square and hue bar with `ColourSquare`. Stateless logic can be functions: `PopupMenu`'s items, search and submenu placing are `popup-menu.ts`, moving through it by key `menu-keys.ts` (tested; `PickerList`'s too), each list of its items drawn by one `PopupMenuList`, and `MegaMenu`'s tabs, columns and moving by key `mega-menu.ts` (tested), its tabs drawn by `MegaMenuTabs` and its items by `MegaMenuItems` (childless top-level items act; a lone submenu has no tabs), its details `MenuDetails`, and `DataBlockBrowser` a browser in one (`data-block-browser.ts`); `PieMenu`'s slice order, direction and keys are `pie-menu.ts` (tested), its ring drawn by `PieRing`, drawn still by the Theme Editor's gallery and `pickable` by Preferences' Quick Menu.
- **`surface`.** A component that draws a surface (a field, a trigger, a button, a card, a badge) takes `surface`, an inline style put on that surface in each of its forms, so a widget's Layout sets its padding, background, corners, border and shadow over the theme's (docs/editors/layout-editor/layout.md). One drawn by another passes it on (`Select` to `PickerTrigger`).
- **Tooltips.** `TooltipLayer` (in the root layout) shows the bubble for any `data-tooltip` under the pointer. A component that shows a tooltip puts its text in `data-tooltip`, takes it as a `tooltip` prop, and never sets `title`. `Tooltip` wraps something, or draws an info icon, with the same attribute.
- **`Icon`** draws Lucide and Stash from SVG built once per icon and kept (`iconNames` lists either set); other sets go through Iconify's component, which fetches them. Work done in a component's instance `<script>` runs for every copy: registering the icon sets there made a list of 200 icons take most of a second, so one-time setup goes in `<script module>`. `IconPicker`'s tabs (`icon-tabs.ts`) are Lucide's categories, kept in `icon-categories.json` by `scripts/icon-categories.mjs`, which is run again after updating the set; `IconGrid` draws them a page at a time; `onopen` makes its button open a dialog of the caller's instead (`app/IconField.svelte`).
- Components that use bare elements the base layer styles (`span`, `label`, `section`, `p`…) override what it sets, or use `div`s with classes ([CSS gotchas](../../CLAUDE.md#css-gotchas)).

## Motion and background effects

- **Reduce Motion** is the system's or Preferences' (`motion.svelte.ts`), put on the page as `data-motion="reduce"`: CSS follows `:global(:root[data-motion='reduce']) …`, and code asks `reduced()`, never `prefers-reduced-motion` itself, or Preferences' setting misses it. A background effect also takes `paused`, stopping where it is while out of sight (`app/Backdrop.svelte`). A published page has no `data-motion`, so a CSS effect also stops under `@media (prefers-reduced-motion: reduce)`, beside the rule above.
- **A canvas background effect** (`BGRain`, `BGParticles`, `BGCode`, `BGSnow`, `BGGrain`) is drawn by a module of its own in `effects/`, with no runes or Svelte (`host.ts`: what it's given, `Running` what it gives back), which the component wraps and a published page's script runs too (`effects/site.ts`, built by `npm run site-effects`). Change the drawing there, never in the component.

## Modals

`Modal`, `ConfirmDialog` and `AlertDialog` are portaled panels over an overlay. A modal drawn in the top layer, over every other (the command palette, which a modal can open), is a manual popover with `trapModal` (`modal-trap.ts`): focus kept in it and given back as it closes, the rest of the page hidden from assistive technology. `Modal`, `ConfirmDialog` and `AlertDialog` hold focus with `holdFocus` (the same file): Tab kept inside, the field given `caret` (a name's) the caret with its text selected, else the panel, and focus given back as they close. `Popover` focuses its first control as it opens when opened by keyboard (a press leaves focus where it is) and gives focus back to its trigger as Tab or Esc leaves it. Never `showModal()`: it makes the rest of the page inert, which works out every element's style again, a third of opening the palette in a large window (E118).

Esc closes a modal only when nothing else used it: its handler is on the window, after the field's, so a field that handles Esc itself stops or prevents it (an empty `SearchInput` in a dialog, and a name's field that keeps its keys, let it through).

## Status colours

The feedback colours mean only how near something is to its limit. `Meter` is the native `<meter>` drawn in the feedback colours: with `optimum` below `low`, success up to `low`, warning up to `high` and error past it; with `optimum` alone, success throughout (a busy GPU isn't a problem). Its header is `label` with the value, or `value_text`, at its end, so a meter never tells itself apart by colour (Preferences' Machine panel). Never give a bar a colour of its own per item.
