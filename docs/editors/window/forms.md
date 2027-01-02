# Forms and tooltips

> Status: Implemented.

This page covers the controls every editor is built from: how a form is laid out, the number fields, the time and date pickers, choosing an icon and its colour, using them by keyboard, and tooltips.

## Forms

A form has one of two layouts, by where it is:

- **In a panel** (a sidebar or toolbar, a node, a pop-up): Blender's compact controls, one row each, with the label inside the field on the left. They're dense, and a panel is narrow enough that the label stays beside its value.
- **As an editor's page** (the body of the Agents, Skills and Prompts editors): regular fields. Each label is above its field and left-aligned, and the field sits on its own surface with a border, so it stands out from the page. A section's description is under its header, before what it describes.
  - A socket's widget there (an agent's model and Other Settings) is drawn the same way. Colour and tools widgets stay compact rows.
  - **Preferences** is laid out this way too. Its sections are panels that close, as the Agents editor's do, with a section's subheadings over the fields they group, and its lists in tables ([preferences/layout.md](../preferences/layout.md#layout)).

**A thing with a state** (a runtime, the database server, an agent's model) is shown as one bordered line, `StatusLine`: a status icon, its name, its details and its actions, with anything that says more under it inside the border. This takes the place of a coloured message with buttons apart from it. In a sidebar it's compact, with the details under the name.

### Number fields

Every number the user sets is Blender's number field:

- **Drag** along it to scrub: Shift for fine steps, Ctrl to snap.
- **Click** it to type.
- **The arrows** at either end, shown while the pointer is over it, step it by its step. The arrow keys do the same from the keyboard.

**Arithmetic.** What's typed can be arithmetic, as Blender works out an expression typed into one: `5 * (2+3)`, `2^8`, `-pi/4`, `sqrt(2)`. It takes + − × ÷ (`*`, `/`), `%`, `^` or `**`, parentheses, `pi`, `e` and `tau`, and functions such as `sqrt`, `round`, `min`, `max`, `sin` and `log`. It's worked out by a small parser of its own (`utils/arithmetic.ts`), never run as code. Anything it can't read, or that isn't a finite number (`1/0`, `1e400`), leaves the value as it was, outlines the field in red and says so in its tooltip for a few seconds. An integer field keeps to ±9,007,199,254,740,991 (2⁵³−1), which JSON and the engine's integers both hold exactly.

**Tab** from a field being typed in moves to the next field, already typing, so what you type replaces its value; Shift+Tab goes back, as Blender's does. Tab from a text field into a compact number field (a node's, a panel's) lands already typing in it too.

**A factor** is a slider instead, as Blender draws one: a bar filled from its lower bound to its upper, with no arrows, dragged across its range. Node inputs say they're factors with a subtype ([graph/nodes/input-widgets.md](../../graph/nodes/input-widgets.md#factors)). The window's factors are a background's Dim and Blur, an effect's Opacity, and the regions' Opacity and Blur. Any other field with bounds is a plain field kept within them. A value typed past them is kept to the nearest, and the field says so in its tooltip for a few seconds, outlined as for one it can't read, with its range.

**Backspace** over a field that has a default, or while it has focus, puts the default back, as Blender's Reset to Default Value. It's offered where the window knows the default: Preferences' Resolution Scale.

### Times

Every time of day the user sets (a task's due time, a trigger's At and From, a node's date input) is set in one **time picker**.

- **The field** takes a time as people write it: `9`, `930`, `17:30`, `5:30 pm`.
- **Two lists** under it, the hours and the minutes every 5, open with the time in their middle. Picking an hour leaves the lists open for the minute, and picking a minute keeps the time. A time between the listed minutes (`17:32`) can still be typed.
- **Keys.** Up and Down move it by 5 minutes. Enter keeps what's typed or chosen, and Escape puts back what was there. Something that isn't a time is put back.
- **Its day** is in a calendar beside it.

Blender has no time property. The two lists are the ones most apps use, rather than the browser's own field, which looks different in every browser and can't take the theme.

### Dates

Every day the user sets (a task's due date, an event's, a node's date input, the Calendar's **Go to a day**) is picked in one **date picker**, the design system's (`DatePicker`, its month `CalendarMonth`). The Calendar's small month and the tray's are the same.

- **Zooming out.** Its title, the month and year, is a button. Clicked, the month gives way to a grid of the year's twelve months, and the year's title then to a grid of the decade's years, with the years either side muted. Picking a year shows its months, and picking a month its days. The arrows beside the title step a month, a year or a decade.
- **Keys.** It opens with the day picked, or today, focused. The arrow keys move a day or a week (zoomed out, a month or a year, four to a row), on into the next page. Enter picks, and Escape zooms back in before it closes.
- **Its size.** Under a lone calendar button, away from a field's row, it's the larger, regular month rather than a compact one.

### Icons

Every icon the user chooses (a workspace's, a group's, an agent's, a task list's, a task's, a [status's](../tasks.md#statuses)) is chosen in the **Icon dialog**, with its **colour**.

- **The dialog** has the icon picker on its left. On its right is the chosen icon, drawn large in its colour, over the colour field:
  - **Default**, the text's colour;
  - the theme's **Primary** or **Accent**;
  - or **Custom**, the user's own, picked from the swatch beside it.
- **Only Done keeps them.**
- **Its foot** takes the icon away: **No Icon**, or **Default Icon** for a group or a task list, which then shows its default icon, in the colour chosen.
- **Where it opens from.** A workspace's, a task list's and a task's open from **Icon…** in their menus. A group's, an agent's and a task's open from the icon's button in the sidebar and on the agent's page.
- **The colour is saved** with each, and an export carries it.

**The icon picker** is a search field over tabs down its left side, then a grid.

- The first tab is what fits there (a workspace's or an agent's suggestions). After it come the whole of Lucide, then the icons the window itself uses, in the categories Lucide gives them, Other for those it gives none, and Stash in one tab, since Stash has no categories.
- It opens on the tab holding the icon chosen.
- The search looks in every tab, and a full Iconify name typed in (`lucide:rocket`) is offered even when no tab has it.
- The grid draws its icons a page at a time as it scrolls, so a tab of a thousand opens at once.
- Blender picks icons from a short fixed list, which is what the picker used to be.

**Where a coloured icon shows** in its colour: on the workspace's tab, a group instance's header, the agent's avatar, a task list's rows and choices, and a task's rows, cards and heading in the Tasks and Task editors ([tasks.md](../tasks.md#layout)). Menus draw every icon in their text's colour. On a node's header the colour is checked against the header's: an icon that wouldn't stand out (a contrast under 3:1, WCAG's for what isn't text) is drawn in the header's text colour instead.

## Keyboard

Shortcuts go to the area under the pointer, as Blender's do ([commands.md](commands.md#shortcuts)), and hovering never moves focus. Tab, the arrows in lists and Esc in what's open are the browser's way of getting about, and every control can be reached with them:

- **Dialogs keep focus.** A dialog (a `Modal`, `ConfirmDialog` or `AlertDialog`, and the command palette) keeps Tab and Shift+Tab inside it, and gives focus back to what opened it as it closes. A menu's item that opens one (About JIG) gives focus back to the menu's button.
- **A dialog that asks for a name** (Save Workspace…, a name asked as something is made, a file dialog's name as it saves, a new network or volume, a post type, a site's page moved to a new address) gives its field the caret with the name selected, so typing replaces it and Enter answers, and Preferences gives its search the caret; so does a new catalogue's name in the Resource Manager's tree. Other dialogs focus themselves, not a field.
- **Esc in a dialog** closes it from its fields too, but only when nothing else used it: a search with text in it, which Esc clears first, a field whose list is open, which Esc closes, and a field that handles Esc itself (a rename, a message or a cell being edited, a terminal), which Esc leaves the dialog open for, as does an input method's Esc. A pop-up window's editor keeps its own Tab and Shift+Tab, while it has focus or the pointer.
- **Pop-outs** (the tray's bell and speaker, a header's filter) opened by keyboard take focus as they open, on their first control; opened by a press, focus stays where it was, so a Space meant for what's under the pointer doesn't press the pop-out's first switch. Tab past their last control, Shift+Tab before their first, or Esc closes them and focus goes back to the button.
- **A list is one Tab stop.** Tab comes to its selected item, or the first, and leaves to whatever follows the list; the arrows, Home and End move between its items, and in a grid of tiles Left and Right go along a row and Up and Down a row at a time. The design system's `ListView` and the Resource Manager's grid do this, through `oneTabStop` (`utils/one_tab_stop.ts`). With the pointer over the area, the editor's own arrow keys still move the selection, as Blender's do.
- **Tabs** are one Tab stop too: the workspace tabs' is the workspace shown, the arrows going to the one beside it.
- **Area dividers** take Tab, and the arrows move them: 5% a press, 1% with Shift, Home and End as far as they go ([workspaces.md](workspaces.md#areas)).
- **The focus ring** is a solid ring in the theme's Focus border colour with a soft glow round it, so it shows on any ground, a picture's too ([themes.md](../../library/themes.md)).
- **Names.** Every control has an accessible name: its label, its `aria_label` when it has none (a list's switch is named for what it does, "Run “Backup” on its triggers"), or an icon button's tooltip.
- **The status bar** announces only the message said in it, never its hints or what is running, which change as the pointer moves ([status-bar.md](status-bar.md#what-it-shows)).

### Menus and dropdowns

- **Menus** (a header's or the top bar's, a right-click menu) keep focus while they're open. Nothing is pointed at until a key is pressed: Down then comes to the first item and Up to the last, and they go round from the last to the first, as Blender's do, with Home and End to the ends. The arrows stop on a disabled item too, as the WAI-ARIA menu pattern has it, and its reason (its tooltip) is shown under it and read out; Enter, Space and Right do nothing there.
- **In a menu,** Right, Enter or Space opens a submenu onto its first item, and Left closes it, back on the item that opened it (Left and Right swap where the language runs right to left). Enter or Space does an item. In a header's or the top bar's menus, Left and Right go on to the menu beside where they open or close no submenu, as Blender's header menus do. Down on a menu's button reached by Tab opens it, and a menu or submenu opened by key has the first item that can be picked pointed at. Esc closes the menu and gives focus back to what had it. The pointer takes over from where it moves. In a menu with a search, typing searches, and the arrows go through what's found.
- **The context-menu key or Shift+F10** opens the right-click menu of what has focus ([commands.md](commands.md#context-menus)), so a row that has one (a calendar in the Calendar editor's list) is reached by Tab and its menu by that key. When a row with focus leaves its list (deleted or restored from its menu), focus goes to the row now in its place, or the last.
- **Dropdowns** keep focus on themselves, or on their search, naming the option pointed at to assistive technology. Up or Down opens one, as Enter and Space do, on the option chosen; then Up and Down go through the options, going round, Home and End to the ends (outside the search), disabled options passed over, and Enter or Space picks one. While a search filters them, the first match is highlighted, for Enter to pick. Esc closes it without picking.

## Tooltips

Every tooltip is the theme's bubble, never the browser's.

- **When it shows.** Half a second after the pointer comes to rest on something that has one, as Blender's do.
- **Where.** Just below the pointer, or above it when there's no room below, and always kept inside the window.
- **When it goes.** When the pointer leaves the element, and on a press, a key or a scroll. It comes back only once the pointer has left and returned.
- **Disabled buttons** show theirs too, since that's often where they say why they're disabled.

How it's built:

- The window has one listener and one bubble, `TooltipLayer`, in the root layout. Nothing is added to each element, and nothing runs until something is hovered.
- An element offers a tooltip with `data-tooltip`; `Button`, `MenuButton`, `Checkbox` and `DataBlockSelector` with their `tooltip` prop.
- A browser `title` from code that isn't ours (Svelte Flow's zoom buttons) is taken over the first time it's hovered.
- `npm run check` fails on a `title` attribute in our own components (`scripts/checks.mjs`), except on an iframe, where the title is its name.
- Later, the bubble can show an action's shortcut too, as Blender's does.
