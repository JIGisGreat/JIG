# The editor (SvelteKit)

Everything under `src/`. The window is in [`lib/app/`](lib/app/CLAUDE.md), the node editor in [`lib/graph/`](lib/graph/CLAUDE.md), the other editors in [`lib/editors/`](lib/editors/CLAUDE.md), and the design system in [`lib/components/`](lib/components/CLAUDE.md), each with its own guide. This one holds what applies to all of them.

| Path | Contents |
|---|---|
| `src/routes/` | App pages |
| `src/lib/state/` | Shared state for the design system (overlay, toasts, whether the window is a phone's: `narrow.svelte.ts`, and the master volume every `<audio>` and `<video>` plays under: `master-volume.ts`, `heardAt`) |
| `src/lib/colour/` | Pictures drawn on WebGL2 through Blender's view transform (docs/editors/image-viewer.md#colour-management): `view-transform.ts` the maths, in GLSL and JavaScript kept the same by hand (tested beside it), `gl-picture.ts` a picture's tiles and draw, Display Channels and reading a pixel back, `ViewTransformPanel.svelte` the header's Colour Management, `SampleLine.svelte` Sample's line, `scopes.ts` the Histogram, Waveform and Vectorscope (tested beside it); the Image Viewer's, the Media Player's and the 3D Viewer's (whose scene is drawn on WebGPURenderer through the same maths in TSL, from `AGX`, by `editors/view3d/view-pass.ts`) |
| `src/lib/utils/` | Shared utilities ([below](#shared-utilities)) |
| `src/lib/i18n/` | Translation ([below](#translation)): the four calls, the language, `locale()`, and the catalogues in `catalogues/` |
| `src/lib/styles/tokens/`, `src/lib/styles/utilities/` | Design tokens and utility classes |
| `src/lib/styles/components/node-editor.css` | Node editor tokens (`--ne-*`), Svelte Flow theming |
| `src/lib/styles/components/view-chrome.css` | A view's zoom buttons and minimap (`--view-button-*`, `--minimap-*`, `.view-panel`, `.view-button`), the Node Editor's through Svelte Flow's `--xy-*` variables and a canvas's through the classes |
| `src/lib/styles/components/window.css` | Window chrome tokens (`--window-*`, compact control sizes) and the span/label/kbd resets for `.win` / `.win-chrome` |

## SvelteKit 3 and Svelte 5

- The `$lib` alias no longer exists. Use the `#lib` subpath import, and write `.ts` extensions explicitly: `import { portal } from '#lib/utils/portal.ts'`.
- The app is a client-only SPA (`ssr = false` in `src/routes/+layout.ts`, `adapter-static` with an `index.html` fallback).
- **An error while drawing can show as "500 Internal Error".** SvelteKit replaces the page with its error page, which reads like the engine failing: look in the browser console first. A keyed `{#each}` given the same key twice did. An `$effect` that sets state it also reads runs until Svelte stops it (`effect_update_depth_exceeded`) and what it drew stops responding: read that state in `untrack`.
- Runes (`$state`, `$state.snapshot`, …) only work in `.svelte` and `.svelte.ts` files. A plain `.ts` module that uses one fails at runtime with `rune_outside_svelte`, and svelte-check doesn't catch it.
- Shared reactive state is a plain `$state` object exported as a named const from a `.svelte.ts` module, which makes it a singleton shared by every importer: `export const overlay = $state({ visible: false });`. Classes are for state with methods or `$state.raw` arrays (the node editor's).
- **`$state.snapshot` is slow for many numbers:** it copies each value through `structuredClone`, so a canvas's 500 strokes took about 80 ms. Copy JSON-shaped state through JSON instead (`JSON.parse(JSON.stringify(x))`), and stringify state as it is rather than its snapshot: JSON reads through the proxies, following each field as a snapshot does (the layout's save, a canvas's undo steps).
- **A store keeps its objects with `unowned(() => new X())`** (`utils/unowned.svelte.ts`) when their class has a `$derived`. A `$derived` belongs to the effect it's made in, so one made while a component sets up or renders, or in its `$effect` (`untrack` doesn't change that), keeps its last value for good once the component goes, and Svelte warns `derived_inert`. A chat's questions and a widget's unsaved changes did after a workspace switch (B18).

## Svelte components

Always use `interface Props` with a separate destructure. Never use the inline `}: { prop?: Type }` form. Every `<script>` tag has `lang="ts"`.

```svelte
<script lang="ts">
    interface Props {
        size?:   string;
        colour?: string;
    }

    let {
        size   = 'var(--space-md)',
        colour = 'var(--colour-accent)',
    }: Props = $props();
</script>
```

## Editor conventions

These hold for every editor type, the node editor included. The window's modules are described in [`lib/app/CLAUDE.md`](lib/app/CLAUDE.md).

- **Shortcuts go to the area under the pointer** (`layout.hovered`), as in Blender. A `svelte:window` key handler in an editor must check that first, and Svelte Flow props that bind keys (`deleteKey`) are switched off in other areas, or one key acts in every area.
- **Keys while typing.** Area shortcuts skip events from text fields and contenteditable (CodeMirror), and Blender-style hover doesn't move focus, so a key pressed over a File Browser while a Text Editor has focus goes to the text. Every editor asks the one `typing(e)` (`app/typing.ts`, re-exported by `undo.svelte.ts`), never a copy of its own: a focused check box or radio keeps Space and Enter (a radio its arrows too), and any other key goes to the area. The `CodeEditor` handles its own keys and marks them handled; window handlers that also bind them check `e.defaultPrevented`.
- **Saving** (docs/editors/window/saving-and-undo.md#saving). Ctrl+S is the window's alone, caught before anything else sees it: an editor that saves gives `onSave(area.id, save)` in an `$effect` (`app/saving.svelte.ts`) and never binds the key itself. A document saved by hand that isn't a workflow or a text is a `Draft` (`app/drafts.svelte.ts`): the editor changes `draft.doc` through `change()` (an undo step) or `type()` (one step once typing settles), and `save()` writes it. A record editor sets `autosaved` and `records` in `editors.ts`, and its store's requests go through `engineCall` with that `record` kind, so the header shows Saving… and Saved.
- **Showing something in another editor** goes through `editorArea` / `editorAreas` (`open-editor.svelte.ts`), never "Add a … editor to this workspace": they use the workspace's editor, else swap an area (with Back), pop one up or ask. An editor that follows a link inside its own area calls `pushBack(area, label)` first.
- **Sidebars and toolbars** are `EditorSidebar` / `EditorToolbar`, never a hand-made frame; an area's per-editor settings are `area.settings[type]` (read it directly while rendering, change it through `editorSettings(area)`).
- **Area state** (Blender's space data) lives in the layout: `space(area, type, init)` returns the area's object for an editor type, and editors change it directly; it's saved with the layout. Components that change it get it from the area (`nodeSpace(area)`), not as a prop. A key that's where the editor is in its content (a selection, a zoom, a search typed, a file or chat shown) is named in the engine's `sharing/views.py`, which an exported workspace leaves out (docs/library/sharing/exporting.md#what-exports-leave-out); a new editor type is added there too.
- **Right-click.** Give an editor's header menus to `AreaHeader` as `menus` (not MenuButtons in `left`), so right-clicking the area offers them too. Something under the pointer with its own menu calls `preventDefault()` and `openContextMenu(x, y, items)`; the window's fallback skips prevented events and text fields.
- **Mark as Asset and Clear Asset** are offered in the same places for every kind that can be an asset: its editor's header menu, its sidebar, right-clicking it in its editor's list, and the Resource Manager's menu, right-click and sidebar (docs/library/assets.md#assets). They come from `assetItems()` and `AssetSection.svelte` over an `AssetTarget` (`editors/assets/asset-target.ts`), never items of an editor's own, so a new kind gets every place by building its target.
- **Undo** (docs/editors/window/saving-and-undo.md#undo): anything that changes data from the UI through an engine operation pushes its own step to `history` with a reverse; its undo and redo must not push steps themselves. View state, runs, saving and locking are never steps. Ctrl+Z is handled once, by the window. (The node editor's edits are undone differently: [`lib/graph/CLAUDE.md`](lib/graph/CLAUDE.md).)
- **Data changes** come from the engine's `changed` announcements: modules follow them with `onDataChange` (`engine.svelte.ts`), and requests that change data send `clientHeaders`.
- **Files the engine reads or writes** are picked with `chooseFile()` (Blender's file dialog, `editors/files/file-dialog.svelte.ts`), never the browser's file picker or downloads.

## Using the design system

**Use the design-system components everywhere, including inside nodes and panels.** Don't hand-roll inputs, selects or buttons in feature code. If a component doesn't fit, extend it (or add a new one to `src/lib/components/`, following [its guide](lib/components/CLAUDE.md)) so the next user gets it too.

Form components take `compact` for dense UIs such as the node editor and side panels: one row, the label inside the field on the left (Blender-style), no helper/error text underneath (it becomes a tooltip), and `aria_label` when there's no visible label. These support it:

- **Text:** `TextField`, `TextArea`, `Autocomplete`, `TagInput`, and `Select` (a search field over a list of eight or more, or as `search` says).
- **Dates and times:** `DatePicker`, and `TimePicker` for every time of day the user sets: typed as people write times or picked from a list of hours and one of minutes every `step`; `icon_only` for a clock button beside a field that holds the text, as `DatePicker`'s.
- **Numbers, switches and colours:** `NumberField` (`slider` for a factor), `Switch`, `Checkbox` (one box; `round` for to-do items), `ColourPicker` (a swatch and its hex field, or the owner's `trigger`), `ColourChoice` (a list's colours or Custom, with a swatch beside it that picks one's own: the owner's options and what the swatch shows; `app/ThemeColourField.svelte` the theme's, `editors/layout/ColourField.svelte` a widget's), and `SegmentedControl` (options can carry a `count` badge; `icon_only` for a header's display modes, as Blender's).
- **`Table`:** sortable headings with `onsort`, `sticky` headings, headings as written rather than in capitals, columns resized at their headings' edges with `onresize`, and `onhead_contextmenu`.
- **`ListView` with `ListRow` and `ListCell`:** an editor's list with columns, as the File Browser's and the Resource Manager's: sorting headings that stay put, which columns show from a heading's right-click, columns resized at their left edges with `onresize` and fitted with `fitWidths()`, the row's handlers passed straight on. Its rows are subgrids of it, so they must be its children.
- **Other list parts:** `ColumnEdge` (`Table`'s and `ListView`'s draggable heading edge), `SortHeading` (a sortable heading for lists drawn without `Table` or `ListView`), `Pagination`, `KanbanColumn` and `KanbanCard` (a `drag_type`, selection, and snippets for a check box and actions; a column given `items` draws only those in view), and `RowToggle`, a tree row's eye, dragged across others to set them alike as one step; `ListInput`, a list set by hand, as Blender's UI lists.
- **Structure:** `Card` and `StatCard` (dense, for widgets), `TabBar` (a phone's places along the bottom, `app/phone/`), `StatusLine` (a thing with a state in one bordered line: a status icon, its name, details and actions, with more under it; `compact` in a sidebar), `Button`, `CollapsibleSection`, `Breadcrumb`, and `TreeArrow`, the arrow that opens a tree row or a list's section, turning down while open: a button of its own with `ontoggle`, otherwise drawn in a row that opens it, and a row with nothing to open keeps its space with `leaf`; every tree's, never a chevron `Icon` of an editor's own; and `Outline`, a document's headings or scenes as a tree that folds, the one being read marked and kept in sight, drawn a page at a time when long (the Text Editor's, the Document Viewer's and the Docs editor's; `outline.ts` its tree, worked out with a stack, tested).
- **Pickers and menus:** `IconPicker`, `SwatchPicker`, `PopupMenu`, `MegaMenu`, `PieMenu` and `SuggestionList`. `PopupMenu` is the Blender-style pop-up menu used for every header menu, right-click and the browsers: search, which finds an item by its `keywords` too, flyout submenus nested to any depth, separators, `section` labels, check marks and an item's own right-click menu (`context`). `MegaMenu` lays a menu too big to cascade out whole (the node editor's Shift+A): its top-level submenus as tabs, the one chosen in columns of titled groups, a search over everything, and a `details` panel for the item pointed at; a top-level item without children is a tab that acts (Add Workspace's Canvas). `PieMenu` is Blender's pie of up to eight round the pointer (the Quick Menu, Alt+Q). `SuggestionList` shows suggestions for what's being typed, such as `/` in the chat composer: the field keeps focus and passes its keys to the list's `keydown()`.
- **The other entry controls are compact too:** `PinInput` (small cells), `PhoneInput`, `CounterInput` (−, the number, +), `Slider` (with a label, the track between it and the value; without one, a short track for a header), `ScrubBar` (a playhead dragged along media's length, what's loaded shaded, a `range` bracketed), `RangeSlider`, `MultiSelect`, `StarRating`, and `CheckboxGroup` and `RadioGroup`, whose `label` sits beside a horizontal group and above a vertical one.
- **An editor's page-wide form** (the Agents, Skills and Prompts bodies, and Preferences' pages) uses the regular form instead: no `compact`, so the label is above and the field has its own surface (docs/editors/window/forms.md#forms). `SocketWidget` and `VariableValue` take `compact={false}` for it, and `CollapsibleSection` a `description` shown under its header.

## Headers, tooltips and lists

Which design-system components an editor's header and lists use, and what some components need of the code around them.

- **Tooltips are the theme's** (docs/editors/window/forms.md#tooltips): `tooltip` on `Button`, `MenuButton`, `Checkbox` and `DataBlockSelector`, and `data-tooltip` on any other element, never a browser `title` (`npm run check` fails on one). An icon-only `Button` takes its name from `tooltip` when it has no `aria_label`; another icon-only element (a status icon in a row) needs `role="img"` and an `aria-label` as well.
- `MenuButton` is a header button that opens a `PopupMenu` under it; its items run their own `onclick`. Items given as a function are built in a `$derived` while it's open, so the menu follows what they're built from (H81): the function only reads state, never writes it (Svelte refuses a write there). Header buttons use `Button compact` (and `MenuButton compact`), sized by the `--control-compact-*` tokens.
- **An editor that shows one thing at a time** puts a `DataBlockSelector` in its header's `centre` (docs/editors/window/area-header.md#the-data-block-selector): the browser, the name with the unsaved dot, Save, New, Open and Close come from its props, never buttons of the editor's own beside it. Leave `onrename` out for a read-only name, give anything else that acts on what's shown in its `extra`, and a Keep This … Here as `pin`. Each browser item that can be shown gives `context`, what right-clicking it in the editor's list offers (the same function, not a copy); the selector adds Rename. The browser is `browser`, a `BrowserMenu` (what can be made, Recent, All, the editor's own lists, the kinds and assets, each with its catalogue or heading and last saved), drawn as a mega menu; `app/browser-entries.ts` has what they share (Recent's length, last saved, files opened this session, a catalogued kind's).
- **A list is searched and filtered one way** (docs/editors/window/area-header.md#search-and-filter): `SearchInput compact` (`fill` at the top of a list, `settle` when the engine searches), matched with `matches(query, …fields)` from `utils/search.ts` (`ranked` in a menu or picker), never a `toLowerCase().includes` of the editor's own; and the editor's filters as compact controls inside one `FilterButton`, given `active` and a `label` saying how the list is narrowed. An editor that shows many things puts both in its header's `centre`. A dropdown inside a `FilterButton` keeps it open.
- `VirtualList` draws a long list (150 items or more) only where it's in view, scrolled by its nearest scrolling container, measuring items as they're drawn; `all_below={0}` for many short lists in one scroll, which add up (a toolbar's Add list's sections: 725 node types drawn whole were most of opening it); `reveal(index)` scrolls one into view (the Tasks list), and `onview` says which are in view (the Containers' stats). `ListView` does the same for rows of one height given `items`, `key` and a `row` snippet in place of its children (60 or more, `windowing.ts`), with `reveal(index)` below its headings, each row giving `aria-setsize` and `aria-posinset` (the Sites editor's lists). `Paging` (`paging.svelte.ts`) draws a list a page at a time as it's scrolled instead, what's drawn staying drawn: for items that can't each be wrapped and measured, a table's rows or a grid's cards (`IconGrid`, Preferences' `PrefTable` and model cards).
- `Markdown` renders text from models and files safely (raw HTML shown as text, only http(s) and mailto links, a picture loaded only when clicked), `compact` for chat, `resolve` for a picture shown at once (a task's notes give `enginePicture`, `app/picture-urls.ts`), and `anchors`, `breaks={false}` and `follows` with `onfollow` for a page of documents (the Docs editor's); `Timeline` takes a `detail` snippet for what's under each item.
- A picker that opens its own `PopupMenu` goes in a `Modal`, or a `Popover` given `nested`: a Popover otherwise closes on a press outside its panel, which includes the portaled menu (the folded project selector's browser).
- Icon buttons use `Button` with `variant="ghost"` and `size="sm"`, or `size="xs"` in node headers.
- Compact styling comes from the `--control-compact-*` tokens in `tokens/controls.css`; override them on a container to restyle every compact control inside it (the node editor sets the row height and font size this way).

## Design tokens

Always reference tokens rather than hard-coding values. Size in rem (the tokens are), never px, except hairlines, focus rings and the like: Preferences' Resolution Scale is the root font size, so only rem grows with it (docs/editors/preferences/interface.md). Key token files, in `src/lib/styles/`:

| Token file | Examples |
|---|---|
| `tokens/spacing.css` | `--space-xs` → `--space-4xl` |
| `tokens/sizing.css` | `--size-xs` → `--size-4xl` |
| `tokens/z-index.css` | `--z-background: -10`, `--z-below: -1`, `--z-base: 0`, `--z-raised: 10`, `--z-dropdown: 100`, `--z-sticky: 200`, `--z-overlay: 300`, `--z-modal: 400`, `--z-popup: 450` (portaled menus, lists and pickers, above a modal that opened them), `--z-toast: 500`, `--z-tooltip: 600` |
| `tokens/border.css` | `--border-width-sm/md/lg`, `--radius-*` |
| `tokens/blur.css` | `--blur-light`, `--blur-normal`, `--blur-heavy` |
| `tokens/shadow.css` | `--shadow-md`, `--shadow-focus-ring` |
| `tokens/typography.css` | `--font-size-*`, `--font-weight-*`, `--font-family-*` |
| `tokens/controls.css` | `--control-compact-*` |

All interactive elements expose `:focus-visible` with the standard ring, `box-shadow: var(--shadow-focus-ring)`: a solid 2px ring in `--colour-border-focus` with a glow of `--colour-state-focus-ring` round it, so it shows on any ground.

## Shared utilities

Reusable logic lives in `src/lib/utils/`. Always import from here rather than duplicating.

| File | Exports | Use |
|---|---|---|
| `utils/portal.ts` | `portal` | Svelte action — appends a node to `document.body`. Required for any panel that must escape a stacking context (dropdowns, popovers, modals, pickers). |
| `utils/one_tab_stop.ts` | `oneTabStop` | A list or grid as one Tab stop, an attachment: Tab comes to its selected item (or the first) and leaves past it, the arrows, Home and End move between its items (docs/editors/window/forms.md#keyboard). `ListView`'s and the Resource Manager's grid. |
| `utils/clicked_in.ts` | `clickedIn` | Whether a click landed in a panel or its trigger, by the path it was sent along: every click outside that closes one asks it, never `contains(e.target)`, since a control the click takes off the page (Clear All) is no longer inside by then. |
| `utils/overlay_open.ts` | `overlayOpen` | Whether a menu, pop-over, picker, dialog or drawer is open: an editor's own Esc (selecting nothing, leaving Edit mode, stopping a run) asks it first, as Esc closes only the pop-up. A new kind of pop-up adds its panel's class there, a class nothing else on the page has. |
| `utils/popup_style.ts` | `popup_anchored`, `popup_below` | Compute `position: fixed` style strings from a trigger's `getBoundingClientRect()`. `popup_anchored` supports `side`/`align`/`offset`; `popup_below` is a simpler below-only variant with a min-width clamp. |
| `utils/fmt_time.ts` | `fmt_time` | Format seconds as `m:ss` or `h:mm:ss`. Used by AudioPlayer and VideoPlayer. |
| `utils/side_scroll.ts` | `sideScroll` | A strip that scrolls sideways without a scrollbar when it doesn't fit, by the wheel or dragged (the middle button, or the left on its empty space), as an attachment: every area's header and the top bar's tabs. |
| `utils/drag_image.ts` | `dragLabel`, `dragLabelOf` | A drag's image as a small label, from `dragstart`; the browser's own snapshot of the dragged element showed what was behind it in Firefox. `dragLabelOf` gives a drag that set none a label from its element (a canvas's, whose plane is moved and scaled). |
| `utils/drop_zone.ts` | `dropZone`, `DropZone` | Where a drag over a tree's row drops: before, after, or inside one that can hold others. Used by the Tasks list and the Layout Editor's component tree. |
| `utils/css_colour.ts` | `cssHex`, `isHex` | Any CSS colour, a token included, as `#rrggbbaa`, for a control that edits hex but starts from a token (the sidebar's colour swatch); `isHex`, whether a value is a colour of one's own rather than one a list names (`ColourChoice`). |
| `utils/contrast.ts` | `luminance`, `contrast` | WCAG's relative luminance and contrast ratio of hex colours: whether a group's icon colour reads on its header, and a widget's button text. |
| `utils/curve_map.ts`, `utils/curve_edit.ts` | `normalize`, `makeTable`, `evaluate`; `sorted`, `insert`, `remove`, `zoomed`, `drawn`… | The Curve socket's value and Blender's curve maths, the engine's `curves.py`'s twin held to `curve_map_cases.json`, and editing it as Blender's widget does: `CurveMapping.svelte` and `CurveGraph.svelte` (docs/graph/nodes/input-widgets.md#curves). |
| `utils/hsv.ts` | `hsv_to_hex`, `hex_to_hsv` | Hue, saturation and value to and from hex, as `ColourPanel` edits a colour. |
| `utils/format_string.ts` | `placeholders`, `usedNames`, `renamePlaceholder`, `escapeBraces` | Format String's template syntax, which prompts share: the placeholders Python reads (the engine's `prompts.placeholders` is its twin, tested against it), and editing them. Used by Format String's inputs and the Prompts editor. |
| `utils/arithmetic.ts` | `evaluate` | Arithmetic typed into a `NumberField` (`5 * (2+3)`), worked out by a parser of its own, never `eval` (docs/editors/window/forms.md#number-fields). |
| `utils/rem.ts` | `remPx` | A rem in pixels, read once per Resolution Scale: `getComputedStyle` of the root works out the page's style first, which done by every toolbar and sidebar drawn was the page's style again each time (E116). |
| `utils/drawn_scale.ts` | `drawnScale` | How much larger an element is drawn than laid out (a canvas window's zoom): divide a drag's `clientX` by it before it becomes a size (the sidebar's and toolbar's edges, `ColumnEdge`). |
| `utils/reconcile.ts` | `reconcile` | State made what a new value is by setting only what differs, a list's objects matched by `id`, so only what reads the change is worked out again: a draft's changes, undo and redo (`app/drafts.svelte.ts`). |
| `utils/objects.ts` | `Obj`, `isObj`, `list` | JSON-shaped values: an object, not a list or null, and one-or-a-list as a list (the charts' modules). |
| `utils/escape_html.ts` | `escapeHtml` | Text put into HTML as text, quotes too: Markdown's renderer and a chart's tooltip templates. |
| `utils/root_changes.svelte.ts` | `rootChanged` | One observer of the look put on `<html>` (`data-theme`, the theme's `data-look`, its style: Resolution Scale), read in an effect to follow it: charts' colours (`lookKey`), a group's icon on its header, the Terminal's colours and a canvas's scale. |
| `utils/coalesced.ts` | `coalesced` | A read made at most once at a time, and once more after if asked meanwhile: what a burst of announcements asks for many times (the saved workflows, the library, the agents) is read twice (H133). |
| `utils/unowned.svelte.ts` | `unowned` | Make an object a store keeps past the component that asked for it, so its `$derived` fields keep following ([above](#sveltekit-3-and-svelte-5)). |
| `utils/ansi.ts` | `readAnsi`, `ANSI_COLOURS` | A line with ANSI escapes read once for showing outside a terminal: its plain text and its SGR-coloured runs, every other escape dropped; the sixteen colours as the theme's tokens, the Terminal's too. Info's container output. |
| `utils/fold_repeats.ts` | `foldRepeats`, `Folded` | Items one after another that say the same folded into one row (the latest, each time, the first's key), given what counts as the same: Info's log and Notifications' Recent. |
| `utils/calendar.ts` | `CalDay`, `day_ts`, `get_calendar_days`, `first_weekday`, `weekday_names`, `iso_day`, `parse_day`, `parse_time`, `time_of`, `with_time`, `period_cells`, `period_off`, `decade_of`, `arrow_step` | Calendar grid helpers, the grids of months and years zoomed out to and the arrow keys' steps, the week starting on the locale's first day with its weekdays' names, days as `YYYY-MM-DD` text, times as `HH:MM` (`parse_time` reads `9`, `930`, `5:30 pm`), and a day and a time joined as `YYYY-MM-DDTHH:MM`. Used by CalendarMonth, DatePicker, RangePicker and TimePicker, and wherever a DatePicker edits a date kept as text. |

## Translation

The editor speaks Canadian English and translates as it draws (docs/architecture/i18n/README.md), from `#lib/i18n/i18n.svelte.ts`:

- **Text the user reads is wrapped** where it's written, in the call for what it is: `t()` for the interface, `tip()` for tooltips and descriptions, `rpt()` for messages (a toast, `report()`'s text), `newName()` for the name of something made. The key is the English itself, a literal: values are named (`t('Deleted {name}', { name })`), plurals the English pair (`t(['{n} tool', '{n} tools'], { n })`), a context the third argument where one word means two things, and a sentence is one key, never joined from pieces (`t.parts()` puts an element inside one; `listOf()`, `#lib/utils/list.ts`, joins a list as the language does). Text the engine sent (a node's name, a socket's, an option's, the Add menu's) is drawn through `t.node()` and `tip.node()`, never stored translated; a refusal through `rpt.engine()` (`app/errors.ts`). `npm run check` finds markup that isn't wrapped.
- **A table of text kept in a module** (editor types, menus' choices, a `Record` of labels) is read each time it's shown, so its words are getters (`get label() { return t('Grid'); }`) or functions (`hints: () => [...]`), never strings worked out once as the module loads.
- **Text that isn't translated** shown among the editor's own (the engine's messages, a task's history, the user's text in a widget) is in an element marked `translate="no"`, as HTML has it, so the browser's translation leaves it and the sweep passes over it (docs/architecture/i18n/language.md#the-sweep).
- **Dates, times and numbers** are formatted in `locale()`, never `[]`, `undefined` or a fixed tag such as `'en-US'`; sizes with `bytes()` (`#lib/utils/bytes.ts`), times in words and durations with `app/when.ts` (`when`, `relative`, `duration`, `seconds`).

- **The template** (`src/lib/i18n/template.json`) is remade with `npm run i18n:template` whenever wrapped text or a node's text changes, and committed with it; `npm run check` says when it's out of date. To see what's wrapped, choose Pseudo-language in Preferences › Interface › Translation while developing: wrapped text shows accented in brackets, and what isn't stays plain. The browser suite's sweep (`e2e/pseudo-sweep.spec.ts`) does so in every editor and fails on what's plain; a new editor type joins its list.
- **Right to left:** a side is the line's start or end, so the layout mirrors (docs/architecture/i18n/language.md#right-to-left): `margin-inline-start`, `inset-inline-end`, `text-align: start`, `padding-inline: 0 1rem`, never `left` or `margin-right` unless it means the screen's side, marked `/* physical: why */` (`npm run check` finds the rest). A drag measured in `clientX`, or what lines up with a canvas, stays left to right (`dir="ltr"`, as the node canvas has); a popup placed by hand asks `page_rtl()` which way to open. Check a layout with Pseudo-language (right to left).
- `translate.ts` is the lookups and `pseudo()` without state, and `language.ts` Automatic's match, the saved settings taken and the catalogues' loading, each with its tests beside it (`npm run test:editor`). `machine-translated.ts` lists the catalogues made by machine translation, which Preferences marks so; a catalogue's glossary is beside it in `catalogues/` (`fr-CA.glossary.md`).

## Overlays

The global overlay is mounted once in `src/routes/+layout.svelte` and controlled via `src/lib/state/overlay.svelte.ts`. Toggle it by importing the state and setting `overlay.visible`. Use `{#if}` (not `display: none`) to allow `transition:fade` to fire.

Full-screen overlays must use `position: fixed` — `position: absolute` can be painted over by flex children with `flex: 1`.

## CSS gotchas

- The design system's base layer styles **bare elements**: `header`, `main`, `nav`, `span`, `label`, `select`, `pre`, `dl`/`dt`/`dd`, `section`, `aside`, `p`, `ol`/`ul`/`li`, `details`/`summary` (border, padding and a `>` marker) and others. A component that uses one of these must override what the base sets. Inside custom components, use `div`s with classes instead of those elements. `node-editor.css` resets `span`/`label`/`select` font sizes inside the editor.
- Percentage heights don't resolve inside the base layout's nested flex columns. For full-size canvases, pin the child with `position: absolute; inset: 0` (see `EditorCanvas.svelte`).
- Portaled UI (menus, pickers) is outside the editor's DOM, so set `font-family` explicitly, and remember the editor's `span`/`label` resets don't reach it: a bare `span` in a portaled menu gets the base layer's large font. Give portaled content the `win-chrome` class to get the window's resets and compact sizes (`QueuePopover.svelte` does).
- Third-party widgets that draw with bare `span`s get the base layer's body font and size on every one, so reset `font-family`, `font-size` and `line-height` inside them (`TerminalView.svelte` does for xterm.js, whose characters are spans).
- The window's chrome (`.win`) resets bare `span`/`label`/`kbd` sizes like the editor does (`window.css`).
