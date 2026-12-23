# Interface

> Status: Implemented.

Interface is the first category of Preferences, the one it opens on: Blender's Interface, with what JIG's window needs. This page covers its settings: the display, translation, how editors open, Home, the status bar, the tray, notifications and pictures from the web. Then it covers its Sounds, Editors and Pies tabs.

## The settings

- **Display:**
  - **Resolution Scale**, Blender's, 0.25 to 4 and 1 by default: every size in the window is multiplied by it. The design system sizes everything from the root font size (rem), so the root size is multiplied by the scale. The Node Editor is drawn at it too, as Blender's is: on the canvas, nodes' places, and the widths and heights they keep, are the document's times the scale. So nodes keep the space between them, and the grid with them, and the workflow saved doesn't change. A width dragged to (a toolbar, a sidebar, a Database column) is kept at scale 1 in the same way, as Blender keeps its regions'. The scale is kept in the browser too, so the window isn't drawn at the wrong size before the layout loads.
    - **Its range:** its hint says it, a value typed past it is kept to it and the field says so, and Backspace over it puts back 1 ([window/forms.md](../window/forms.md#number-fields)).
  - **Reduce Motion**, off by default: background effects stay still, and pulses, blinks and smooth scrolling stop, as under the system's Reduce Motion. The system's is followed whatever this says ([window/backgrounds.md](../window/backgrounds.md#effect-settings)). Kept as `reduce_motion`, and in the browser too.
- **Translation**, Blender's ([i18n/language.md](../../architecture/i18n/language.md#the-language)):
  - **Language:** Automatic (the browser's language where there's a translation for it, else English (Canada), saying under it which), English (Canada), and each translation by its own name, Français (Canada) the first. Dates, times and numbers follow it too. A translation made by machine says so under it.
  - **Affect:** four switches, all on, for what's translated: **Tooltips**, **Interface**, **Messages** and **New Data**. They're greyed while the text is English (Canada).

  Kept as `language` and `translate`, and in the browser too, so setup and sign-in are in the language.
- **Open Editors:** what happens when something is shown in an editor the workspace doesn't have ([window/editor-types.md](../window/editor-types.md#opening-editors)):
  - **Swap Area** turns the area in use into that editor, with Back to return;
  - **Pop-up Window** opens it over the window;
  - **Ask** offers both each time.

  On a canvas it's always a new window. Blender's *Temporary Editors* is the same setting, for its render and file windows.
- **Home:** the dashboard the Home tab shows, or None ([Home](../dashboard/home.md)). It's the same choice as Set as Home and Home's own sidebar, kept as Home's area state.
- **Status Bar:** what the status bar shows besides the run: Project, Shortcut Hints, JIG Version and the Voice Notes button. They're also in its right-click menu ([window/status-bar.md](../window/status-bar.md)). Blender's Status Bar settings are the same.
- **Tray** ([window/tray.md](../window/tray.md)): **Show Tray** (the speaker, the bell and the clock); the clock's **Date** (Off, Numbers or Month Name), **Weekday**, **Hours** (as the language has it, 12-hour or 24-hour) and **Seconds**; and **Do Not Disturb**, also in the tray's pop-up. Kept as `tray`, `clock` and `do_not_disturb`.
- **Notifications:** **Desktop Notifications**, off until turned on, which asks the browser's permission. They're the system's own notifications, for a question, a reply, a run's outcome or one of the tray's, while JIG isn't the window in front ([window/status-bar.md](../window/status-bar.md#system-notifications)). Kept as `system_notifications`.
- **Pictures from the Web:** whether a picture from the web shows at once, or waits for a click on its *Show picture from …*. This covers pictures in Markdown (a chat's reply, a task's notes, a text's preview), a widget's picture, recording or map, and a chart's ([graph/charts.md](../../graph/charts.md#safe)).
  - **Why it asks.** Text a model wrote could put what it read in a picture's address, which fetching the picture sends to that site. So each picture asks by default.
  - **The choices** are named as the agents' approvals are ([ai/tools/approving.md](../../ai/tools/approving.md)): **Always Ask**, a click for each picture; **Ask Once per Site**, where showing one picture allows its site (its host, with any port), listed under the setting, each with **Remove**; and **Never Ask**, every picture at once.
  - A picture in the files folder, or an image resource, never asks.
- **Pies:** the [Quick Menu](#pies), on Interface's Pies tab, kept as `quick_menu`. The Node Editor's Quick Add of before, kept as `pies`, was folded into it. Its picks moved into the Node Editor's wedges once, as the layout was read, and `pies` is no longer written.

**Reset All…**, in Display's header, asks, then puts every Interface setting back as JIG ships them (`resetInterface`), the Pies tab's and Pictures from the Web's included, but Translation's language and what it affects, which would leave the window in another language. Home is the Home area's own, and stays.

Interface is saved with the window's layout (`config/layout.json`, under `interface`), as the themes are. The Resolution Scale is `ui_scale`, Pictures from the Web is `web_pictures` and `picture_sites`, the sounds are `sounds`, the toolbar and sidebar's are `regions` and `editor_regions`, and the view options are `editor_view`.

## Sounds

Interface › Sounds sets the window's [sounds](../window/tray.md#sounds):

- **Pack**, Mechanical by default: any of uisfx.com's twelve, each described as it's pointed at, with **Play** beside it to hear its *notification*.
- **Master Volume (%)**, 70 by default, and **Mute**, both in the tray's pop-up too ([window/tray.md](../window/tray.md)). They're every sound's, media players' too ([window/tray.md](../window/tray.md#volumes)). Play and each event's button are greyed while muted.
- **Events:** **Sounds for Events**, on by default, and **Event Volume (%)** while it's on, 100 by default, under the master's. Then a switch for each event, all on, with a button beside it to hear its sound: Notifications and reminders, A run finished, A run or automation failed, An agent replied, New mail, An agent asks to use a tool, A download or conversion finished, and A workflow plays a sound (with no button, as the workflow names its sound).
- **Interactions:** **Sounds for Interactions**, off by default, and **Interaction Volume (%)** while it's on, 50 by default. Then a switch for each, all on, greyed until it's on, with a button to hear its sound: Pressing buttons, tabs and menu items; Turning switches and check boxes; Opening and closing menus and dialogs; Undo and redo; Deleting; Dragging and dropping nodes; Linking a socket, or a node into a link; and Pointing at a control. Do Not Disturb leaves them be.

They're kept as `sounds` with the interface's settings: `pack`, `volume` (the master's), `event_volume`, `interaction_volume`, `mute`, `events`, `off` (the events switched off), `interactions`, and `interactions_off` (the interactions switched off). Settings saved before the interactions existed read them as off, and settings saved before the two volumes read them as their defaults.

## Editors

Interface › Editors is in two parts:

- **All Editors' Toolbar & Sidebar:**
  - **Overlap**: they're see-through, blurring what's behind them, and float over the Node Editor's canvas and a canvas's plane. Blender's Region Overlap is this, for every editor only.
  - **Swap Sides**: the toolbar on the right.
  - While Overlap is on, how opaque (**Opacity**, %) and how blurred (**Blur**, px) they are.
- **Per Editor:** a list of the editor types picks one. It says of a kind that sets anything that it has settings of its own, and **Reset to Default** clears what it sets. Under it are:
  - that kind's **Toolbar & Sidebar**: Overlap, Sides, Opacity and Blur, whatever it leaves unset following All Editors ([window/toolbar-and-sidebar.md](../window/toolbar-and-sidebar.md#overlap-and-sides));
  - for a kind that has any, its **View**: its [view options](../window/toolbar-and-sidebar.md#view-options). They're the Node Editor's Grid and Snap to Grid, the Text Editor's Line Numbers and Word Wrap, the File Browser's Display, Sort By, Reverse and Hidden Files, the Resource Manager's Display, Sort By and Reverse, the Chat editor's Message Boxes, Opacity, Blur and Outlines, whether Tasks are a List or a Board, and a canvas's Grid and Minimap ([window/canvases.md](../window/canvases.md#the-canvass-header)). Blender keeps these in its startup file ([a departure](../window/departures.md#departures-from-blender)).

An area sets its own of either in its sidebar's Editor Settings, and its view options in its header menus too.

## Pies

Interface › Pies holds the **Quick Menu**, Blender's Quick Favourites: a pie of eight commands, opened on **Alt+Q** in every editor.

**Choosing which pie.** A dropdown picks **Global**, what every editor shows unless it has its own, or an editor type. An editor type with none of its own shows Global's, and changing one of its wedges starts it from Global's. **Same as Global** clears it again, and the scope list says which types have their own.

**The wedges are the controls.** Beside the dropdown the pie is drawn as they make it, empty wedges as ghosts, with a name on two lines where one won't fit its wedge. Click a wedge, filled or empty, to choose what it does. Tab goes round them clockwise, top first, and Enter or Space picks. Each is named by its place, number pad key and what it holds: Top (8): Maximize Area, or Top (8): Empty.

- **Picking a wedge:** clicking its wedge opens a search, the [command palette](../window/commands.md#command-palette)'s own: a field over a list.
  - The list has **Empty** first, which clears the wedge, then the commands under the menus they're in (Top Bar › Edit, Node Editor › View, Area). For the Node Editor it has the node types under the Add menu's menus (Nodes › Text › Operations), found by the words Shift+A finds them by.
  - Typing narrows the list at once, closest first. The arrow keys and Enter pick, as does a click, and Esc closes it unchanged.
  - A command already in another wedge of the scope moves to this one, rather than being in two.
  - A command greyed in its menu now (Undo with nothing to undo) can still be picked.
  - While the field is empty it lists the commands and only the first thirty node types, with a line saying to type to search them. Typing lists every match, so the hundreds of node types stay quick to open.
- **What a wedge offers** is the command palette's ([window/commands.md](../window/commands.md#command-palette)).
  - For Global: what every editor shares, the top bar's menus and an area's options (Maximize Area, Split, Show Header…).
  - For an editor type: its header menus too, read from an area of that type in the workspace. With no area of the type open, a line says to open one for its menus.
  - Area's split, maximize, full screen and close are always offered, by their idle names, whichever areas are drawn (Preferences has no header menus of its own).
  - A wedge keeps its name, icon, shortcut and menus as when picked.
  - Buttons in a header outside its menus, and footers, have no list of their own yet, so they aren't offered.

### Opening the Quick Menu

- **Opened on Alt+Q** round the pointer, in every editor and on a canvas's plane. It shows the wedges of the editor type under the pointer, or Global's over the top bar or the plane.
  - It doesn't open while a text field has the caret, or a menu or dialog is open. The editor pop-up's window allows it, over it, with that editor's pie.
  - Before the pointer has moved, it opens at the centre of what has focus, else of the area used last.
  - Picking a wedge runs its command as the command palette does, on the area under the pie. A wedge whose command isn't offered there (another editor's, or none open) is greyed, as is one its menu greys.
  - The Node Editor's wedges can be node types too ([Quick Menu](../node-editor/editing.md#quick-menu)).
- **A name cut short** in its wedge, past the two lines here or the one line of the pie opened on Alt+Q, is shown whole in the pie's centre while its wedge is pointed at, or here while it's focused from the keys, without a trailing "…". The pie names the wedge it points to there anyway, and Preferences' ring shows it there in place of the scope's name.

### Defaults, adding and saving

- **Global's defaults,** for a layout without a Global of its own: Undo (left), Redo (right), Command Palette… (bottom), Maximize Area (top), Toggle Full Screen Area (top left), Preferences… (top right), Dictate (bottom left) and Record Voice Note (bottom right). A Global emptied by hand stays empty.
- **Add to Quick Menu** and **Remove from Quick Menu** are on the right-click of every command in an area's header menus and its right-click menu, into its editor type's own pie, started from Global's. They're on the top bar's commands too, into Global's. Each adds the command to the first empty wedge. With eight already, Add is greyed, and its tooltip says to remove one first.
- **Saved** with the layout under `interface.quick_menu`, by scope (`global` or the editor type), eight wedges each ([app/pies.ts](../../../src/lib/app/pies.ts)). A wedge is the palette's id for the command (`top:file/backup`, `node:node/dissolve`, `area:max`), or `add:` and a node type's id, with what it showed when picked; null is an empty one. One saved for File's old New Workflow or New Behaviour runs File › Add's.
