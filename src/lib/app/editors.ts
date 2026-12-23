/* The editor types an area can show (docs/editors/window/README.md), with the hints the status bar
   shows for the area under the pointer and the keymap listed in Preferences. The components live in
   `Area.svelte`, so this module stays free of component imports. Its words are getters and
   functions, so they're looked up in the language shown each time they're read
   (docs/architecture/i18n/keys.md#keys). */

import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
import type { EditorType } from './layout.svelte.ts';

/** Overlapping regions' Opacity (%) and Blur (px): the defaults, and the ranges they take, which
    the chat's message boxes take too. */
export const REGION_OPACITY = { default: 72, min: 0, max: 100 };
export const REGION_BLUR = { default: 8, min: 0, max: 32 };

export interface Shortcut {
	keys: string;
	action: string;
}

export interface EditorInfo {
	type: EditorType;
	label: string;
	icon: string;
	/** What it shows, in a few words: Add Workspace's details
	 * (docs/editors/window/workspaces.md#workspaces). */
	about: string;
	/** Its document in JIG's docs, with the heading it starts at when it shares the page
	    (docs/editors/docs.md#help): its sidebar's Docs tab, and Help › Docs for This Editor. */
	doc: string;
	/** Short hints for the status bar while the pointer is over this editor. */
	hints: () => Shortcut[];
	keymap: () => Shortcut[];
	/** A record editor (docs/editors/window/saving-and-undo.md#saving): its changes are saved as
	    they're made, so Ctrl+S says so (this message), and its header follows its stores' writes, by
	    the kinds they're `tracked` as. */
	autosaved?: () => string;
	records?: string[];
	/** It edits documents of a kind as drafts (`drafts.svelte.ts`), saved by hand: their keys'
	    prefix. A workspace tab marks the ones with unsaved changes. */
	drafts?: string;
	/** Its body is a canvas that runs under an overlapping toolbar and sidebar, as Blender's 3D
	    Viewport; elsewhere Overlap only makes them see-through
	    (docs/editors/window/toolbar-and-sidebar.md#overlap-and-sides). */
	overlaps?: boolean;
	/** Its view options (docs/editors/window/toolbar-and-sidebar.md#view-options): what it looks like,
	    set for the kind in Preferences › Interface and for an area in its Editor Settings › View, read
	    with `viewFor`. */
	view?: ViewOption[];
	/** The names of what it takes, gives and does as an area widget on a dashboard, by id: its
	    descriptor (`editor-sockets.ts`, docs/editors/dashboard/apps.md). */
	sockets?: () => Record<string, string>;
	/** What it is on a wall display (docs/editors/dashboard/wall-display.md#editors-on-a-wall): `use`,
	    an everyday editor, used as anywhere; `view`, view-only there. Left out, it changes the setup,
	    and a wall shows a notice in its place. */
	wall?: WallUse;
	/** No longer offered among editor types (the Editor Type menu, Add Workspace, the command
	    palette, a canvas's or dashboard's windows), but kept: an area saved with it still shows
	    it (docs/editors/window/editor-types.md). */
	retired?: boolean;
}

/** How an editor is used on a wall display (`EditorInfo.wall`). */
export type WallUse = 'use' | 'view';

/** One view option, or one setting a level of the window's settings gives
    (`ViewFields.svelte`). A boolean `default` is a switch, a string one of `choices`, a number a
    whole number from `min` to `max`. */
export interface ViewOption {
	key: string;
	label: string;
	tooltip?: string;
	default: boolean | string | number;
	choices?: { value: string; label: string }[];
	min?: number;
	max?: number;
	/** A number drawn as a slider over min to max, as the window's Opacity and Blur are. */
	slider?: boolean;
	/** Shown only while this switch is on: a setting that does nothing without it. */
	needs?: string;
	/** A switch's words for on and off where it can follow the level under it. */
	on?: string;
	off?: string;
	/** A switch's label where it can't, when that's different. */
	switch_label?: string;
}

/** Where a list's filters go (docs/editors/window/area-header.md#search-and-filter): in the
    funnel's menu beside the search, or as controls in the header. Read with `filtersInHeader`. */
const filtersView = (by_default: 'menu' | 'bar', levels = false): ViewOption => ({
	key: 'filters', get label() { return t('Filters'); }, default: by_default,
	get tooltip() {
		return levels
			? tip('The levels and their counts in the funnel’s menu beside the search, or in the header')
			: tip('The filters in the funnel’s menu beside the search, or in the header');
	},
	choices: [{ value: 'menu', get label() { return t('In a Menu'); } }, { value: 'bar', get label() { return t('In the Header'); } }]
});

/** The thumbnail sizes, in pixels at Resolution Scale 1, as Blender's File Browser's Thumbnail
    Size, in powers of 2. Read with `thumbnailSize` (list-view.ts). */
export const THUMBNAIL_SIZES = [16, 32, 64, 128, 256] as const;

/** How big a list's thumbnails are while it shows them, set by the header's slider
    (`ThumbnailSize.svelte`). */
const thumbnailView = (by_default: (typeof THUMBNAIL_SIZES)[number]): ViewOption => ({
	key: 'thumbnails', get label() { return t('Thumbnail Size'); }, default: String(by_default),
	get tooltip() { return tip('How big the thumbnails are, set by the slider in the header while they show'); },
	choices: THUMBNAIL_SIZES.map((n) => ({ value: String(n), get label() { return t('{n} px', { n }); } }))
});

/** A level's view options, by key. */
export type ViewValues = Record<string, boolean | string | number>;

export const EDITORS: Record<EditorType, EditorInfo> = {
	node: {
		type: 'node',
		wall: 'view',
		doc: 'docs/editors/node-editor/README.md',
		overlaps: true,
		view: [
			{ key: 'grid', get label() { return t('Grid'); }, get tooltip() { return tip('The grid behind the nodes'); }, default: true },
			{ key: 'snap', get label() { return t('Snap to Grid'); }, get tooltip() { return tip('Nodes snap to the grid as they move (Shift+Tab)'); }, default: false },
			{ key: 'minimap', get label() { return t('Minimap'); }, get tooltip() { return tip('The whole graph in small, in the corner: drag in it to pan, scroll to zoom'); }, default: false }
		],
		get label() { return t('Node Editor'); },
		get about() { return tip('A workflow’s graph, built from nodes'); },
		icon: 'lucide:workflow',
		hints: () => [
			{ keys: t('Shift+A', null, 'key'), action: t('Add') },
			{ keys: t('Alt+Q', null, 'key'), action: t('Quick Menu') },
			{ keys: t('Ctrl+Enter', null, 'key'), action: t('Run') },
			{ keys: t('M', null, 'key'), action: t('Mute') },
			{ keys: t('Ctrl+G', null, 'key'), action: t('Group') },
			{ keys: t('Tab', null, 'key'), action: t('Enter/exit') },
			{ keys: t('Ctrl+Shift+click', null, 'key'), action: t('View') },
			{ keys: t('T / N', null, 'key'), action: t('Panels') }
		],
		keymap: () => [
			{ keys: t('Shift+A', null, 'key'), action: t('Add menu at the cursor (typing searches)') },
			{ keys: t('Alt+Q', null, 'key'), action: t('Quick Menu: a pie of the commands and nodes you put in it (hold and let go, click, or the number-pad key in its direction)') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete selected nodes and links') },
			{ keys: t('Ctrl+X', null, 'key'), action: t('Delete selected nodes, linking what fed them to what they fed') },
			{ keys: t('Ctrl+C / Ctrl+V', null, 'key'), action: t('Copy selected nodes / paste them at the cursor') },
			{ keys: t('Shift+D', null, 'key'), action: t('Duplicate selected nodes') },
			{ keys: t('F2', null, 'key'), action: t('Rename the active node') },
			{ keys: t('Shift+S', null, 'key'), action: t('Swap the active node for another type') },
			{ keys: t('Right-click a node', null, 'key'), action: t('Node menu (run to here, colour, swap, …)') },
			{ keys: t('Drop a node on a link', null, 'key'), action: t('Insert it into the link') },
			{ keys: t('Shift+Tab', null, 'key'), action: t('Snap nodes to the grid while moving them') },
			{ keys: t('A / Alt+A / Ctrl+I', null, 'key'), action: t('Select all / none / invert') },
			{ keys: t('Drag on empty space', null, 'key'), action: t('Box select') },
			{ keys: t('Shift+click', null, 'key'), action: t('Add to or remove from the selection') },
			{ keys: t('Middle-mouse drag', null, 'key'), action: t('Pan') },
			{ keys: t('Scroll', null, 'key'), action: t('Zoom') },
			{ keys: t('Home', null, 'key'), action: t('Frame all nodes') },
			{ keys: t('Ctrl+right-drag', null, 'key'), action: t('Cut links') },
			{ keys: t('Shift+right-drag', null, 'key'), action: t('Add reroutes on links') },
			{ keys: t('Drag from a linked input', null, 'key'), action: t('Pick the link up') },
			{ keys: t('H', null, 'key'), action: t('Collapse or expand selected nodes') },
			{ keys: t('Ctrl+H', null, 'key'), action: t('Hide or show unused sockets') },
			{ keys: t('M', null, 'key'), action: t('Mute or unmute selected nodes') },
			{ keys: t('Ctrl+J', null, 'key'), action: t('Put selected nodes in a new frame') },
			{ keys: t('Alt+P', null, 'key'), action: t('Take selected nodes out of their frames') },
			{ keys: t('Ctrl+G', null, 'key'), action: t('Make a group from the selection') },
			{ keys: t('Ctrl+Alt+G', null, 'key'), action: t('Ungroup selected group instances') },
			{ keys: t('Tab', null, 'key'), action: t('Enter the selected group, or leave the current one') },
			{ keys: t('Ctrl+Tab', null, 'key'), action: t('Leave the current group') },
			{ keys: t('Ctrl+Shift+click', null, 'key'), action: t("View a node's output (evaluate up to here)") },
			{ keys: t('▶ in a node header', null, 'key'), action: t('Run to here: run the node and what it needs, and show its outputs') },
			{ keys: t('T', null, 'key'), action: t('Toggle the toolbar (node list)') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') },
			{ keys: t('Ctrl+S', null, 'key'), action: t('Save the workflow') },
			{ keys: t('Ctrl+Enter', null, 'key'), action: t('Run (adds it to the queue)') },
			{ keys: t('Ctrl+Shift+Enter', null, 'key'), action: t('Run fresh') },
			{ keys: t('Esc', null, 'key'), action: t('Cancel the run') }
		]
	},
	assets: {
		type: 'assets',
		doc: 'docs/editors/resource-manager.md',
		view: [
			{ key: 'display', get label() { return t('Display'); }, default: 'grid', choices: [{ value: 'list', get label() { return t('List'); } }, { value: 'grid', get label() { return t('Thumbnails'); } }] },
			thumbnailView(64),
			{
				key: 'sort', get label() { return t('Sort By'); }, default: 'name',
				choices: [
					{ value: 'name', get label() { return t('Name'); } }, { value: 'type', get label() { return t('Type'); } }, { value: 'catalogue', get label() { return t('Catalogue'); } },
					{ value: 'users', get label() { return t('Users'); } }, { value: 'modified', get label() { return t('Date Modified'); } }
				]
			},
			{ key: 'reverse', get label() { return t('Reverse'); }, get tooltip() { return tip('Sort the other way'); }, default: false },
			filtersView('menu')
		],
		get label() { return t('Resource Manager'); },
		get about() { return tip('Everything made in JIG, and the asset library'); },
		icon: 'lucide:library',
		hints: () => [
			{ keys: t('Drag', null, 'key'), action: t('Onto a catalogue, or a workflow asset or prompt onto a node editor') },
			{ keys: t('Double-click', null, 'key'), action: t('Open') },
			{ keys: t('T / N', null, 'key'), action: t('Panels') }
		],
		keymap: () => [
			{ keys: t('Drag a workflow asset or prompt onto a node editor', null, 'key'), action: t('Add it (linked from where it’s saved)') },
			{ keys: t('Drag anything onto a catalogue', null, 'key'), action: t('File it in that catalogue') },
			{ keys: t('Drag a catalogue onto another', null, 'key'), action: t('Move it inside') },
			{ keys: t('Double-click / Enter', null, 'key'), action: t('Open: a workflow in a node editor, an agent, skill or prompt in its editor') },
			{ keys: t('Double-click a catalogue / F2', null, 'key'), action: t('Rename it') },
			{ keys: t('Right-click', null, 'key'), action: t('Open, Move to Catalogue, Mark or Clear Asset, Delete') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (name, catalogue, asset metadata)') },
			{ keys: t('T', null, 'key'), action: t('Toggle the catalogue list') }
		]
	},
	agents: {
		type: 'agents',
		doc: 'docs/editors/agents.md',
		autosaved: () => rpt("Changes to agents are saved as you make them: there's nothing to save."),
		records: ['agents'],
		get label() { return t('Agents'); },
		get about() { return tip('Agents: their settings, and what their model costs to run'); },
		icon: 'lucide:bot',
		hints: () => [
			{ keys: t('Right-click', null, 'key'), action: t('Chat, duplicate, delete') },
			{ keys: t('X', null, 'key'), action: t('Delete') },
			{ keys: t('T / N', null, 'key'), action: t('List / sidebar') }
		],
		keymap: () => [
			{ keys: t('Click an agent', null, 'key'), action: t('Edit it') },
			{ keys: t('Up / Down', null, 'key'), action: t('Select the previous / next agent') },
			{ keys: t('Double-click an agent', null, 'key'), action: t('Chat with it') },
			{ keys: t('Right-click an agent', null, 'key'), action: t('Chat with It, Duplicate, Mark or Clear Asset, Delete') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the selected agent (undo brings it back)') },
			{ keys: t('T', null, 'key'), action: t('Toggle the list') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (its model and what it costs to run)') }
		]
	},
	skills: {
		type: 'skills',
		doc: 'docs/editors/skills.md',
		drafts: 'skill:',
		get label() { return t('Skills'); },
		get about() { return tip('Skills: their instructions, tools and files'); },
		icon: 'lucide:book-open',
		hints: () => [
			{ keys: t('Ctrl+S', null, 'key'), action: t('Save the skill') },
			{ keys: t('Right-click', null, 'key'), action: t('Duplicate, delete') },
			{ keys: t('T / N', null, 'key'), action: t('List / sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a skill', null, 'key'), action: t('Edit it') },
			{ keys: t('Up / Down', null, 'key'), action: t('Select the previous / next skill') },
			{ keys: t('Ctrl+S', null, 'key'), action: t('Save the skill (it saves only by hand, or by Auto Save)') },
			{ keys: t('Right-click a skill', null, 'key'), action: t('Duplicate, Open SKILL.md, Delete') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the selected skill (asks first)') },
			{ keys: t('T', null, 'key'), action: t('Toggle the list') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (catalogue, tags, files, who uses it)') }
		]
	},
	prompts: {
		type: 'prompts',
		doc: 'docs/editors/prompts.md',
		drafts: 'prompt:',
		view: [{ key: 'markdown', get label() { return t('Render Markdown'); }, get tooltip() { return tip('Show the filled-in prompt in Try as rendered Markdown'); }, default: true }],
		get label() { return t('Prompts'); },
		get about() { return tip('Prompts: their template, variables, and a form to try them'); },
		icon: 'lucide:message-square-quote',
		hints: () => [
			{ keys: t('Ctrl+S', null, 'key'), action: t('Save the prompt') },
			{ keys: t('Right-click', null, 'key'), action: t('Duplicate, delete') },
			{ keys: t('T / N', null, 'key'), action: t('List / sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a prompt', null, 'key'), action: t('Edit it') },
			{ keys: t('Up / Down', null, 'key'), action: t('Select the previous / next prompt') },
			{ keys: t('Ctrl+S', null, 'key'), action: t('Save the prompt (it saves only by hand, or by Auto Save)') },
			{ keys: t('Right-click a prompt', null, 'key'), action: t('Duplicate, Open in Text Editor, Delete') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the selected prompt (asks first)') },
			{ keys: t('T', null, 'key'), action: t('Toggle the list') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (catalogue, tags, the workflows and agents that use it)') }
		]
	},
	files: {
		type: 'files',
		wall: 'view',
		doc: 'docs/editors/file-browser/README.md',
		view: [
			{ key: 'display', get label() { return t('Display'); }, default: 'list', choices: [{ value: 'list', get label() { return t('List'); } }, { value: 'tree', get label() { return t('Tree'); } }, { value: 'grid', get label() { return t('Thumbnails'); } }] },
			thumbnailView(128),
			{
				key: 'sort', get label() { return t('Sort By'); }, default: 'name',
				choices: [{ value: 'name', get label() { return t('Name'); } }, { value: 'modified', get label() { return t('Date Modified'); } }, { value: 'size', get label() { return t('Size'); } }, { value: 'type', get label() { return t('Type'); } }]
			},
			{ key: 'reverse', get label() { return t('Reverse'); }, get tooltip() { return tip('Sort the other way'); }, default: false },
			{ key: 'hidden', get label() { return t('Hidden Files'); }, get tooltip() { return tip('Show files and folders whose names start with a dot (H)'); }, default: false },
			filtersView('menu')
		],
		get label() { return t('File Browser'); },
		get about() { return tip('Folders and files'); },
		icon: 'lucide:folder-open',
		sockets: () => ({ folder: t('Folder'), show_file: t('Show File'), file: t('Selected File') }),
		hints: () => [
			{ keys: t('Double-click', null, 'key'), action: t('Open') },
			{ keys: t('Backspace', null, 'key'), action: t('Up') },
			{ keys: t('F2', null, 'key'), action: t('Rename') },
			{ keys: t('Drag', null, 'key'), action: t('Move, or add to a node editor') },
			{ keys: t('T / N', null, 'key'), action: t('Panels') }
		],
		keymap: () => [
			{ keys: t('Double-click / Enter', null, 'key'), action: t('Enter a folder, or open a file: a text in a Text Editor, a spreadsheet in a Spreadsheet editor, a PDF, Word or LibreOffice document in a Document Viewer') },
			{ keys: t('Backspace / Alt+Up', null, 'key'), action: t('Go up to the parent folder') },
			{ keys: t('Alt+Left / Alt+Right', null, 'key'), action: t('Back / forward') },
			{ keys: t('Click, Ctrl+click, Shift+click', null, 'key'), action: t('Select, add to the selection, select a range') },
			{ keys: t('A / Alt+A', null, 'key'), action: t('Select all / none') },
			{ keys: t('F2', null, 'key'), action: t('Rename the selected file') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the selected files (asks first)') },
			{ keys: t('Ctrl+C / Ctrl+X / Ctrl+V', null, 'key'), action: t('Copy / cut, and paste into the folder shown') },
			{ keys: t('I', null, 'key'), action: t('New Folder (then type its name)') },
			{ keys: t('H', null, 'key'), action: t('Show or hide hidden files') },
			{ keys: t('Up / Down', null, 'key'), action: t('Select the previous / next file') },
			{ keys: t('R', null, 'key'), action: t('Refresh') },
			{ keys: t('Drag onto a folder', null, 'key'), action: t('Move there (Ctrl: copy)') },
			{ keys: t('Drag onto a node editor', null, 'key'), action: t('Add a Load File (or Load Folder) node for it') },
			{ keys: t('Drop files from your computer', null, 'key'), action: t('Upload them to the folder shown') },
			{ keys: t('T', null, 'key'), action: t('Toggle Places (bookmarks and recent folders)') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (details and preview)') }
		]
	},
	text: {
		type: 'text',
		doc: 'docs/editors/text-editor/README.md',
		view: [
			{ key: 'line_numbers', get label() { return t('Line Numbers'); }, default: true },
			{ key: 'wrap', get label() { return t('Word Wrap'); }, get tooltip() { return tip('Wrap long lines at the edge of the area'); }, default: true },
			{
				key: 'markdown',
				get label() { return t('Markdown'); },
				get tooltip() { return tip('How a Markdown or Fountain text is shown: as it is, formatted as you edit it, or formatted to read'); },
				default: 'live',
				choices: [
					{ value: 'source', get label() { return t('Source'); } },
					{ value: 'live', get label() { return t('Live Preview'); } },
					{ value: 'reading', get label() { return t('Reading'); } }
				]
			},
			{ key: 'scene_numbers', get label() { return t('Number Scenes'); }, get tooltip() { return tip('A Fountain script’s scenes numbered in Reading and its outline, a number written on a heading kept'); }, default: false }
		],
		get label() { return t('Text Editor'); },
		sockets: () => ({ file: t('File'), text: t('Text') }),
		get about() { return tip('A text file, a prompt’s or a skill’s too'); },
		icon: 'lucide:file-text',
		hints: () => [
			{ keys: t('Ctrl+S', null, 'key'), action: t('Save') },
			{ keys: t('Ctrl+F', null, 'key'), action: t('Find') },
			{ keys: t('Alt+N', null, 'key'), action: t('New') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open') }
		],
		keymap: () => [
			{ keys: t('Ctrl+S / Alt+S', null, 'key'), action: t('Save (asks where for a new text)') },
			{ keys: t('Ctrl+E', null, 'key'), action: t('Markdown: switch between editing and Reading') },
			{ keys: t('Ctrl+click', null, 'key'), action: t('Live Preview: open a link') },
			{ keys: t('Tab', null, 'key'), action: t('Fountain: take the name or heading offered') },
			{ keys: t('Ctrl+Shift+Alt+S', null, 'key'), action: t('Save As') },
			{ keys: t('Alt+N', null, 'key'), action: t('New text') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open a file') },
			{ keys: t('Ctrl+F', null, 'key'), action: t('Find and replace') },
			{ keys: t('Ctrl+Z / Ctrl+Shift+Z', null, 'key'), action: t("Undo / redo typing (the text's own history)") },
			{ keys: t('Tab / Shift+Tab', null, 'key'), action: t('Indent / unindent') },
			{ keys: t('Ctrl+/', null, 'key'), action: t('Comment lines (where the language has comments)') },
			{ keys: t('Alt+click', null, 'key'), action: t('Add a cursor') },
			{ keys: t('Shift+Alt+drag', null, 'key'), action: t('Select a column') },
			{ keys: t('T', null, 'key'), action: t('Toggle the outline (with the focus outside the text)') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (with the pointer outside the text)') }
		]
	},
	spreadsheet: {
		type: 'spreadsheet',
		wall: 'use',
		doc: 'docs/editors/spreadsheet.md',
		view: [
			{ key: 'formulas', get label() { return t('Formulas'); }, get tooltip() { return tip('Show each formula as written in place of its value'); }, default: false }
		],
		get label() { return t('Spreadsheet'); },
		sockets: () => ({ file: t('File') }),
		get about() { return tip('A spreadsheet file, viewed and edited'); },
		icon: 'lucide:sheet',
		hints: () => [
			{ keys: t('Type / F2', null, 'key'), action: t('Edit the cell') },
			{ keys: t('Shift+arrows', null, 'key'), action: t('Select cells') },
			{ keys: t('Ctrl+C / Ctrl+V', null, 'key'), action: t('Copy / paste') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open') }
		],
		keymap: () => [
			{ keys: t('Click / drag / Shift+click', null, 'key'), action: t('Select a cell / cells') },
			{ keys: t('Click a heading', null, 'key'), action: t('Select its row or column (Shift: rows or columns to it)') },
			{ keys: t('Arrows / Tab / Enter', null, 'key'), action: t('Select the next cell that way (Shift+Tab, Shift+Enter: back; Shift+arrow: select to it)') },
			{ keys: t('Ctrl+arrow', null, 'key'), action: t('To the edge of the cells in use') },
			{ keys: t('Page Up / Page Down', null, 'key'), action: t('A screen up or down') },
			{ keys: t('Home / Ctrl+Home / Ctrl+End', null, 'key'), action: t('The row’s first cell / A1 / the last cell in use') },
			{ keys: t('Ctrl+A', null, 'key'), action: t('Select every cell') },
			{ keys: t('Type / F2 / double-click', null, 'key'), action: t('Edit the cell: typing replaces it, F2 and a double-click change it') },
			{ keys: t('Enter / Tab / Esc', null, 'key'), action: t('While editing: set it and go down / across, or leave it as it was') },
			{ keys: t('Delete / Backspace', null, 'key'), action: t('Delete the cells’ contents') },
			{ keys: t('Ctrl+X / Ctrl+C / Ctrl+V', null, 'key'), action: t('Cut / copy / paste') },
			{ keys: t('Ctrl++ / Ctrl+-', null, 'key'), action: t('Insert / delete rows (columns, when columns are selected)') },
			{ keys: t('Ctrl+`', null, 'key'), action: t('Show formulas or values') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open a spreadsheet') },
			{ keys: t('Alt+R', null, 'key'), action: t('Read the file again') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar, in a file JIG can’t change') }
		]
	},
	document: {
		type: 'document',
		wall: 'use',
		doc: 'docs/editors/document-viewer.md',
		get label() { return t('Document Viewer'); },
		sockets: () => ({ file: t('File') }),
		get about() { return tip('A PDF, DOCX, ODT, RTF or EPUB'); },
		icon: 'lucide:file-text',
		hints: () => [
			{ keys: t('Ctrl+F', null, 'key'), action: t('Find') },
			{ keys: t('Ctrl+wheel', null, 'key'), action: t('Zoom') },
			{ keys: t('Ctrl+Alt+Space', null, 'key'), action: t('Full Screen') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open') }
		],
		keymap: () => [
			{ keys: t('Ctrl+F', null, 'key'), action: t('Find in the document') },
			{ keys: t('Enter / Shift+Enter', null, 'key'), action: t('In Find: the next / last found') },
			{ keys: t('Ctrl++ / Ctrl+- / Ctrl+0', null, 'key'), action: t('Zoom in / out / Automatic (a document: 100%)') },
			{ keys: t('Ctrl+wheel', null, 'key'), action: t('Zoom in or out') },
			{ keys: t('Home / End', null, 'key'), action: t('The first / last page, or the start / end') },
			{ keys: t('Ctrl+Alt+Space', null, 'key'), action: t('Full Screen (Esc leaves it; F3 the next found there)') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open a document') },
			{ keys: t('T', null, 'key'), action: t('Toggle the outline') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	image: {
		type: 'image',
		wall: 'use',
		doc: 'docs/editors/image-viewer.md',
		overlaps: true,
		get label() { return t('Image Viewer'); },
		sockets: () => ({ image: t('Image') }),
		get about() { return tip('A picture file, an image resource or a run’s image'); },
		icon: 'lucide:image',
		hints: () => [
			{ keys: t('Wheel', null, 'key'), action: t('Zoom') },
			{ keys: t('Middle-drag', null, 'key'), action: t('Pan') },
			{ keys: t('Left-drag', null, 'key'), action: t('Sample') },
			{ keys: t('D and drag', null, 'key'), action: t('Annotate') },
			{ keys: t('Home', null, 'key'), action: t('Frame All') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open') }
		],
		keymap: () => [
			{ keys: t('Wheel', null, 'key'), action: t('Zoom in or out about the pointer') },
			{ keys: t('Middle-drag', null, 'key'), action: t('Pan') },
			{ keys: t('Left-drag', null, 'key'), action: t('Sample: the values of the pixel under the pointer') },
			{ keys: t('Home / Shift+Home', null, 'key'), action: t('Frame All (a power of two that fits) / Frame All Fit') },
			{ keys: t('Numpad 1 / 2 / 4 / 8', null, 'key'), action: t('Zoom 1:1, 1:2, 1:4, 1:8') },
			{ keys: t('Numpad + / Numpad -', null, 'key'), action: t('Zoom in / out') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open an image') },
			{ keys: t('Shift+Alt+S', null, 'key'), action: t('Save the image as a file') },
			{ keys: t('D and drag / Alt+D / Shift+Alt+D', null, 'key'), action: t('Annotate: draw, a line, a polygon') },
			{ keys: t('D and right-drag', null, 'key'), action: t('Erase annotations') },
			{ keys: t('T', null, 'key'), action: t('Toggle the toolbar') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	video: {
		type: 'video',
		wall: 'use',
		doc: 'docs/editors/video-player.md',
		get label() { return t('Media Player'); },
		sockets: () => ({ media: t('Media') }),
		get about() { return tip('A video or sound file, or a run’s media'); },
		icon: 'lucide:clapperboard',
		hints: () => [
			{ keys: t('Space', null, 'key'), action: t('Play') },
			{ keys: t('Left / Right', null, 'key'), action: t('A frame') },
			{ keys: t('Wheel', null, 'key'), action: t('Zoom') },
			{ keys: t('Left-drag', null, 'key'), action: t('Sample') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open') }
		],
		keymap: () => [
			{ keys: t('Space', null, 'key'), action: t('Play or pause') },
			{ keys: t('Left / Right', null, 'key'), action: t('The frame before / after') },
			{ keys: t('Shift+Left / Shift+Right', null, 'key'), action: t('The first / last frame') },
			{ keys: t('Alt+wheel', null, 'key'), action: t('A frame back or on') },
			{ keys: t('Wheel', null, 'key'), action: t('Zoom in or out about the pointer') },
			{ keys: t('Middle-drag', null, 'key'), action: t('Pan') },
			{ keys: t('Left-drag', null, 'key'), action: t('Sample: the values of the pixel under the pointer') },
			{ keys: t('Home / Shift+Home', null, 'key'), action: t('Frame All (a power of two that fits) / Frame All Fit') },
			{ keys: t('Numpad 1 / 2 / 4 / 8', null, 'key'), action: t('Zoom 1:1, 1:2, 1:4, 1:8') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open a video or sound file') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	view3d: {
		type: 'view3d',
		wall: 'use',
		doc: 'docs/editors/3d-viewer.md',
		overlaps: true,
		get label() { return t('3D Viewer'); },
		sockets: () => ({ geometry: t('Geometry') }),
		get about() { return tip('A 3D file, or a run’s geometry'); },
		icon: 'lucide:box',
		hints: () => [
			{ keys: t('Middle-drag', null, 'key'), action: t('Orbit') },
			{ keys: t('Shift+middle-drag', null, 'key'), action: t('Pan') },
			{ keys: t('Wheel', null, 'key'), action: t('Zoom') },
			{ keys: t('Click', null, 'key'), action: t('Select') },
			{ keys: t('Home', null, 'key'), action: t('Frame All') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open') }
		],
		keymap: () => [
			{ keys: t('Middle-drag / Alt+drag', null, 'key'), action: t('Orbit about the view’s centre') },
			{ keys: t('Shift+middle-drag / Shift+Alt+drag', null, 'key'), action: t('Pan') },
			{ keys: t('Ctrl+middle-drag / Ctrl+Alt+drag', null, 'key'), action: t('Zoom') },
			{ keys: t('Wheel / Ctrl+wheel / Shift+wheel', null, 'key'), action: t('Zoom / pan across / pan up and down') },
			{ keys: t('Click / Shift+click', null, 'key'), action: t('Select a part / add or take it away') },
			{ keys: t('A / Alt+A / Ctrl+I', null, 'key'), action: t('Select all / none / invert') },
			{ keys: t('Home / Numpad .', null, 'key'), action: t('Frame All / Frame Selected') },
			{ keys: t('Numpad 1 / 3 / 7', null, 'key'), action: t('Front / Right / Top, with Ctrl the opposite side') },
			{ keys: t('Numpad 2 / 4 / 6 / 8', null, 'key'), action: t('Orbit down / left / right / up; with Ctrl, pan') },
			{ keys: t('Numpad 5 / Numpad 9', null, 'key'), action: t('Perspective or Orthographic / from the other side') },
			{ keys: t('Numpad + / Numpad -', null, 'key'), action: t('Zoom in / out') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open a 3D file') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	sequencer: {
		type: 'sequencer',
		wall: 'use',
		doc: 'docs/editors/sequencer.md',
		get label() { return t('Video Sequencer'); },
		get about() { return tip('A sequence’s strips in video and audio channels, and its preview'); },
		icon: 'lucide:film',
		hints: () => [
			{ keys: t('Drag', null, 'key'), action: t('Move strips, or trim by a handle') },
			{ keys: t('G / K / X', null, 'key'), action: t('Move / Split / Delete') },
			{ keys: t('Shift+A', null, 'key'), action: t('Add') },
			{ keys: t('Space', null, 'key'), action: t('Play') },
			{ keys: t('Wheel', null, 'key'), action: t('Zoom') }
		],
		keymap: () => [
			{ keys: t('Click / Shift+click / Alt+click', null, 'key'), action: t('Select a strip and those linked / add or take away / the strip alone') },
			{ keys: t('Drag a strip / a handle', null, 'key'), action: t('Move the strips selected / trim it') },
			{ keys: t('Drag on nothing', null, 'key'), action: t('Box select') },
			{ keys: t('G', null, 'key'), action: t('Move the strips selected with the pointer: click to put them down, Esc to put them back') },
			{ keys: t('K', null, 'key'), action: t('Split the strips selected at the playhead') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the strips selected') },
			{ keys: t('H / Alt+H', null, 'key'), action: t('Mute / unmute the strips selected') },
			{ keys: t('A / Alt+A / Ctrl+I', null, 'key'), action: t('Select all / none / invert') },
			{ keys: t('Shift+A', null, 'key'), action: t('Add a movie, sound, image, colour or cross-dissolve') },
			{ keys: t('Shift+Tab', null, 'key'), action: t('Snapping on or off (Ctrl while dragging, the other way)') },
			{ keys: t('Space', null, 'key'), action: t('Play or pause') },
			{ keys: t('Left / Right', null, 'key'), action: t('The frame before / after') },
			{ keys: t('Shift+Left / Shift+Right', null, 'key'), action: t('The sequence’s start / end') },
			{ keys: t('Up / Down', null, 'key'), action: t('The next / previous cut') },
			{ keys: t('M', null, 'key'), action: t('Add a marker at the playhead') },
			{ keys: t('Ctrl+T', null, 'key'), action: t('Seconds or frames') },
			{ keys: t('Wheel / Ctrl+wheel / Shift+wheel', null, 'key'), action: t('Zoom about the pointer / pan / scroll the channels') },
			{ keys: t('Middle-drag', null, 'key'), action: t('Pan') },
			{ keys: t('Home / Numpad .', null, 'key'), action: t('Frame All / Frame Selected') },
			{ keys: t('Wheel / Alt+wheel / Middle-drag over the Preview', null, 'key'), action: t('Zoom it about the pointer / a frame back or on / pan it') },
			{ keys: t('Home / Numpad 1, 2, 4, 8 over the Preview', null, 'key'), action: t('Fit the frame to it / zoom 1:1, 1:2, 1:4, 1:8') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open a sequence') },
			{ keys: t('Ctrl+Alt+R', null, 'key'), action: t('Render the sequence as a video') },
			{ keys: t('T', null, 'key'), action: t('Toggle the toolbar: Select and Blade, and buttons for Split, Delete, Mute, Link, Unlink and Cross-dissolve') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	timeline: {
		type: 'timeline',
		wall: 'use',
		doc: 'docs/editors/timeline.md',
		get label() { return t('Timeline'); },
		get about() { return tip('The sequence’s range, a transport, its markers and the frame played to'); },
		icon: 'lucide:clock',
		hints: () => [
			{ keys: t('Space', null, 'key'), action: t('Play every Preview of the sequence') },
			{ keys: t('Click / Drag', null, 'key'), action: t('Move the playhead') },
			{ keys: t('M / G / X', null, 'key'), action: t('Add / move / delete markers') },
			{ keys: t('Wheel', null, 'key'), action: t('Zoom') }
		],
		keymap: () => [
			{ keys: t('Click / Drag', null, 'key'), action: t('Move the playhead (to steps, in steps)') },
			{ keys: t('Click a marker / Shift+click', null, 'key'), action: t('Select it / add or take it away') },
			{ keys: t('Drag a marker', null, 'key'), action: t('Move the markers selected') },
			{ keys: t('M', null, 'key'), action: t('Add a marker at the playhead') },
			{ keys: t('G', null, 'key'), action: t('Move the markers selected with the pointer: click to put them down, Esc to put them back') },
			{ keys: t('F2 / Double-click', null, 'key'), action: t('Rename the marker') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the markers selected') },
			{ keys: t('A / Alt+A', null, 'key'), action: t('Select all markers / none') },
			{ keys: t('Space', null, 'key'), action: t('Play or pause') },
			{ keys: t('Left / Right', null, 'key'), action: t('The frame before / after') },
			{ keys: t('Shift+Left / Shift+Right', null, 'key'), action: t('The sequence’s start / end') },
			{ keys: t('Up / Down', null, 'key'), action: t('The next / previous cut') },
			{ keys: t('Ctrl+Home / Ctrl+End', null, 'key'), action: t('Start / end the range at the playhead') },
			{ keys: t('Ctrl+T', null, 'key'), action: t('Seconds or frames') },
			{ keys: t('Shift+Tab', null, 'key'), action: t('Snapping on or off (Ctrl while dragging, the other way)') },
			{ keys: t('Wheel / Ctrl+wheel / Alt+wheel', null, 'key'), action: t('Zoom about the pointer / pan / step frames') },
			{ keys: t('Middle-drag', null, 'key'), action: t('Pan') },
			{ keys: t('Home', null, 'key'), action: t('Frame the range') },
			{ keys: t('Alt+O', null, 'key'), action: t('Open a sequence here') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	docs: {
		type: 'docs',
		wall: 'use',
		doc: 'docs/editors/docs.md#the-docs-editor',
		get label() { return t('Docs'); },
		get about() { return tip('JIG’s own documentation'); },
		icon: 'lucide:book-open',
		hints: () => [
			{ keys: t('Alt+Left / Alt+Right', null, 'key'), action: t('Back / forward') },
			{ keys: t('T / N', null, 'key'), action: t('Contents / sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a link', null, 'key'), action: t('Go to the page or heading it names, here') },
			{ keys: t('Alt+Left / Alt+Right', null, 'key'), action: t('Back / forward') },
			{ keys: t('T', null, 'key'), action: t('Toggle the contents') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (the page’s headings)') }
		]
	},
	terminal: {
		type: 'terminal',
		doc: 'docs/editors/terminal.md',
		get label() { return t('Terminal'); },
		get about() { return tip('A shell on the engine’s host'); },
		icon: 'lucide:square-terminal',
		hints: () => [
			{ keys: t('Ctrl+Shift+C / V', null, 'key'), action: t('Copy / paste') },
			{ keys: t('Right-click', null, 'key'), action: t('Menu') }
		],
		keymap: () => [
			{ keys: t('Typing', null, 'key'), action: t('Goes to the shell while the terminal has focus (click it first)') },
			{ keys: t('Ctrl+Shift+C', null, 'key'), action: t('Copy the selection') },
			{ keys: t('Ctrl+Shift+V / Shift+Insert', null, 'key'), action: t('Paste') },
			{ keys: t('Ctrl+C', null, 'key'), action: t('Interrupt the running program (with text selected: copy it)') },
			{ keys: t('Select with the mouse', null, 'key'), action: t('Select text (Alt: a rectangle)') },
			{ keys: t('Right-click', null, 'key'), action: t('Copy, paste, clear, new and close') },
			{ keys: t('Scroll', null, 'key'), action: t('Scroll back through the output') }
		]
	},
	containers: {
		type: 'containers',
		doc: 'docs/editors/containers/README.md',
		view: [
			{ key: 'stacks', get label() { return t('Group by Stack'); }, get tooltip() { return tip('Containers under their Compose project, each stack started or stopped whole'); }, default: true },
			filtersView('bar')
		],
		get label() { return t('Containers'); },
		get about() { return tip('Docker’s or Podman’s containers, images, networks and volumes on the engine’s host'); },
		icon: 'lucide:container',
		hints: () => [
			{ keys: t('1–4', null, 'key'), action: t('Containers, images, networks, volumes') },
			{ keys: t('C', null, 'key'), action: t('Add container') },
			{ keys: t('J / K', null, 'key'), action: t('Next / previous') },
			{ keys: t('N', null, 'key'), action: t('Sidebar') }
		],
		keymap: () => [
			{ keys: t('1 / 2 / 3 / 4', null, 'key'), action: t('Show the containers, images, networks or volumes') },
			{ keys: t('Click a row', null, 'key'), action: t('Select it and show it in the sidebar') },
			{ keys: t('Right-click a row', null, 'key'), action: t('What acts on it') },
			{ keys: t('J / K, Down / Up', null, 'key'), action: t('The next / previous row') },
			{ keys: t('C', null, 'key'), action: t('Add Container’s form in the sidebar') },
			{ keys: t('X / Delete', null, 'key'), action: t('Remove the one selected (asks first where it deletes data)') },
			{ keys: t('R', null, 'key'), action: t('Ask Docker again') },
			{ keys: t('/', null, 'key'), action: t('Search') },
			{ keys: t('T', null, 'key'), action: t('Toggle the toolbar (the kinds)') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	automations: {
		type: 'automations',
		doc: 'docs/editors/automations.md',
		view: [filtersView('menu')],
		autosaved: () => rpt("Changes to automations are saved as you make them: there's nothing to save."),
		records: ['automations'],
		get label() { return t('Automations'); },
		get about() { return tip('Workflows that run on their own, and their runs'); },
		icon: 'lucide:alarm-clock',
		hints: () => [
			{ keys: t('Right-click', null, 'key'), action: t('Run Now, duplicate, delete') },
			{ keys: t('X', null, 'key'), action: t('Delete') },
			{ keys: t('N', null, 'key'), action: t('Sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a row', null, 'key'), action: t('Select the automation (its settings are in the sidebar)') },
			{ keys: t('Up / Down', null, 'key'), action: t('Select the previous / next automation') },
			{ keys: t('Right-click a row', null, 'key'), action: t('Run Now, open its workflow, duplicate, enable or disable, delete') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the selected automation') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	tasks: {
		type: 'tasks',
		wall: 'use',
		doc: 'docs/editors/tasks.md',
		view: [{ key: 'display', get label() { return t('Display'); }, get tooltip() { return tip('The tasks as a list, or as a board with a column for each status'); }, default: 'list', choices: [{ value: 'list', get label() { return t('List'); } }, { value: 'board', get label() { return t('Board'); } }] }, filtersView('menu')],
		autosaved: () => rpt("Changes to tasks are saved as you make them: there's nothing to save."),
		records: ['tasks'],
		get label() { return t('Tasks'); },
		get about() { return tip('Task lists'); },
		icon: 'lucide:list-checks',
		sockets: () => ({ list: t('Task List'), search: t('Search'), tag: t('Tag'), task: t('Selected Task') }),
		hints: () => [
			{ keys: t('Drag', null, 'key'), action: t('Reorder, make a subtask, move to a list') },
			{ keys: t('Tab', null, 'key'), action: t('Make a subtask') },
			{ keys: t('X', null, 'key'), action: t('Delete') },
			{ keys: t('T / N', null, 'key'), action: t('Lists / sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a task', null, 'key'), action: t('Select it (its fields are in the sidebar)') },
			{ keys: t('Click its check box', null, 'key'), action: t('Mark it done, or open again') },
			{ keys: t('Up / Down', null, 'key'), action: t('Select the previous / next task') },
			{ keys: t('Tab / Shift+Tab', null, 'key'), action: t('Make it a subtask of the task above / move it out of its parent') },
			{ keys: t('Drag a task', null, 'key'), action: t('Onto the top or bottom of another to put it there, onto its middle to make a subtask, onto a list to move it there; on the board, onto a column to change its status') },
			{ keys: t('Double-click a task', null, 'key'), action: t('Show it in a Task editor (the workspace’s, or a pop-up)') },
			{ keys: t('F2', null, 'key'), action: t('Rename the selected task') },
			{ keys: t('Right-click a task', null, 'key'), action: t('Status, run its workflow, subtasks, delete') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the selected task and its subtasks') },
			{ keys: t('Enter (in Add a task)', null, 'key'), action: t('Add the task') },
			{ keys: t('T', null, 'key'), action: t('Toggle the lists') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	task: {
		type: 'task',
		wall: 'use',
		doc: 'docs/editors/task.md',
		autosaved: () => rpt("Changes to tasks are saved as you make them: there's nothing to save."),
		records: ['tasks'],
		get label() { return t('Task'); },
		get about() { return tip('One task: its notes, subtasks, chats, runs and history'); },
		icon: 'lucide:square-check-big',
		hints: () => [
			{ keys: t('Double-click a task in Tasks', null, 'key'), action: t('Show it here') },
			{ keys: t('N', null, 'key'), action: t('Sidebar') }
		],
		keymap: () => [
			{ keys: t('Choose a task in a Tasks editor', null, 'key'), action: t('Show it here, unless the area keeps its own (the pin)') },
			{ keys: t('Double-click a task in a Tasks editor', null, 'key'), action: t('Show it in a Task editor, or a pop-up when the workspace has none') },
			{ keys: t('Click a subtask or a parent', null, 'key'), action: t('Show it here') },
			{ keys: t('Double-click the notes', null, 'key'), action: t('Edit them; Ctrl+Enter or clicking away saves, Esc puts them back') },
			{ keys: t('Enter (in Add a subtask)', null, 'key'), action: t('Add the subtask') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (its settings)') }
		]
	},
	calendar: {
		type: 'calendar',
		wall: 'use',
		doc: 'docs/editors/calendar.md',
		view: [
			{
				key: 'display', get label() { return t('View'); }, get tooltip() { return tip('Day, Week, Month, Schedule, or a few days'); }, default: 'week',
				choices: [
					{ value: 'day', get label() { return t('Day'); } },
					{ value: 'week', get label() { return t('Week'); } },
					{ value: 'month', get label() { return t('Month'); } },
					{ value: 'schedule', get label() { return t('Schedule'); } },
					{ value: 'days', get label() { return t('Days'); } }
				]
			},
			{ key: 'days', get label() { return t('Days Shown'); }, get tooltip() { return tip('How many days the Days view shows'); }, default: 4, min: 2, max: 7 },
			{ key: 'weekends', get label() { return t('Show Weekends'); }, get tooltip() { return tip('Saturday and Sunday in Week and Month'); }, default: true }
		],
		autosaved: () => rpt("Changes to events are saved as you make them: there's nothing to save."),
		records: ['calendars', 'tasks'],
		get label() { return t('Calendar'); },
		get about() { return tip('Everything dated: events, tasks’ due dates, automations’ runs'); },
		icon: 'lucide:calendar',
		hints: () => [
			{ keys: t('Drag', null, 'key'), action: t('Make, move, resize') },
			{ keys: t('1 2 3 4', null, 'key'), action: t('Day, Week, Month, Schedule') },
			{ keys: t('J / K', null, 'key'), action: t('Next / previous') },
			{ keys: t('C', null, 'key'), action: t('New event') },
			{ keys: t('T / N', null, 'key'), action: t('Calendars / sidebar') }
		],
		keymap: () => [
			{ keys: t('Drag across the hours or days', null, 'key'), action: t('Make an event there: a card asks its title and calendar') },
			{ keys: t('Double-click an empty time', null, 'key'), action: t('Make an event an hour long') },
			{ keys: t('Click an event', null, 'key'), action: t('Select it and show its card') },
			{ keys: t('Double-click an event', null, 'key'), action: t('Show it in an Event editor; a task in a Task editor, a run its automation') },
			{ keys: t('Drag an event', null, 'key'), action: t('Move it; its bottom edge changes its end; a task’s due date moves') },
			{ keys: t('1 / D', null, 'key'), action: t('Day') },
			{ keys: t('2 / W', null, 'key'), action: t('Week') },
			{ keys: t('3 / M', null, 'key'), action: t('Month') },
			{ keys: t('4', null, 'key'), action: t('Schedule') },
			{ keys: t('Home', null, 'key'), action: t('Go to today') },
			{ keys: t('J / K, Page Down / Page Up', null, 'key'), action: t('The next / previous range') },
			{ keys: t('C', null, 'key'), action: t('A new event') },
			{ keys: t('/', null, 'key'), action: t('Search') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete what’s selected') },
			{ keys: t('A / Alt+A', null, 'key'), action: t('Select all / none') },
			{ keys: t('T', null, 'key'), action: t('Toggle the calendars') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	event: {
		type: 'event',
		wall: 'use',
		doc: 'docs/editors/event.md',
		autosaved: () => rpt("Changes to events are saved as you make them: there's nothing to save."),
		records: ['calendars'],
		get label() { return t('Event'); },
		get about() { return tip('One event: its description, attendees, occurrences, runs and history'); },
		icon: 'lucide:calendar-check',
		hints: () => [
			{ keys: t('Double-click an event in Calendar', null, 'key'), action: t('Show it here') },
			{ keys: t('N', null, 'key'), action: t('Sidebar') }
		],
		keymap: () => [
			{ keys: t('Choose an event in a Calendar editor', null, 'key'), action: t('Show it here, unless the area keeps its own (the pin)') },
			{ keys: t('Double-click an event in a Calendar editor', null, 'key'), action: t('Show it in an Event editor, or a pop-up when the workspace has none') },
			{ keys: t('Click an occurrence', null, 'key'), action: t('Show it here') },
			{ keys: t('Double-click the description', null, 'key'), action: t('Edit it; Ctrl+Enter or clicking away saves, Esc puts it back') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (its fields)') }
		]
	},
	contacts: {
		type: 'contacts',
		wall: 'use',
		doc: 'docs/editors/contacts.md',
		view: [
			{ key: 'display', get label() { return t('Display'); }, get tooltip() { return tip('The contacts as a list, or as a card each'); }, default: 'list', choices: [{ value: 'list', get label() { return t('List'); } }, { value: 'cards', get label() { return t('Cards'); } }] },
			{
				key: 'group', get label() { return t('Group By'); }, get tooltip() { return tip('Sections by the name’s first letter, the organization, or the address book each is from while all are shown'); }, default: 'letter',
				choices: [
					{ value: 'none', get label() { return t('None'); } }, { value: 'letter', get label() { return t('First Letter'); } },
					{ value: 'organization', get label() { return t('Organization'); } }, { value: 'book', get label() { return t('Address Book'); } }
				]
			},
			{ key: 'backgrounds', get label() { return t('Card Backgrounds'); }, get tooltip() { return tip('Give each card a background, or let what’s behind the editor show through'); }, default: true },
			filtersView('menu')
		],
		autosaved: () => rpt("Changes to contacts are saved as you make them: there's nothing to save."),
		records: ['contacts'],
		get label() { return t('Contacts'); },
		get about() { return tip('Address books and contacts'); },
		icon: 'lucide:contact',
		hints: () => [
			{ keys: t('C', null, 'key'), action: t('New contact') },
			{ keys: t('J / K', null, 'key'), action: t('Next / previous') },
			{ keys: t('Drag a contact', null, 'key'), action: t('Onto a group or an address book') },
			{ keys: t('T / N', null, 'key'), action: t('Address books / sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a contact', null, 'key'), action: t('Select it and show it in the sidebar') },
			{ keys: t('Double-click a contact', null, 'key'), action: t('Show it in a Contact editor, or a pop-up when the workspace has none') },
			{ keys: t('Ctrl+click / Shift+click', null, 'key'), action: t('Select several, or a run of them') },
			{ keys: t('Drag a contact onto a group', null, 'key'), action: t('Add it, and the others selected, to the group') },
			{ keys: t('Drag a contact onto an address book', null, 'key'), action: t('Move it, and the others selected, there') },
			{ keys: t('Double-click an address book or group', null, 'key'), action: t('Rename it') },
			{ keys: t('C', null, 'key'), action: t('A new contact') },
			{ keys: t('J / K, Down / Up', null, 'key'), action: t('The next / previous contact') },
			{ keys: t('/', null, 'key'), action: t('Search') },
			{ keys: t('Ctrl+D', null, 'key'), action: t('Duplicate what’s selected') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete what’s selected') },
			{ keys: t('A / Alt+A', null, 'key'), action: t('Select all / none') },
			{ keys: t('T', null, 'key'), action: t('Toggle the address books') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	contact: {
		type: 'contact',
		wall: 'use',
		doc: 'docs/editors/contact.md',
		autosaved: () => rpt("Changes to contacts are saved as you make them: there's nothing to save."),
		records: ['contacts'],
		get label() { return t('Contact'); },
		get about() { return tip('One contact: who they are, their details, notes and history'); },
		icon: 'lucide:square-user',
		hints: () => [
			{ keys: t('Double-click a contact in Contacts', null, 'key'), action: t('Show it here') },
			{ keys: t('N', null, 'key'), action: t('Sidebar') }
		],
		keymap: () => [
			{ keys: t('Choose a contact in a Contacts editor', null, 'key'), action: t('Show it here, unless the area keeps its own (the pin)') },
			{ keys: t('Double-click a contact in a Contacts editor', null, 'key'), action: t('Show it in a Contact editor, or a pop-up when the workspace has none') },
			{ keys: t('Double-click the notes', null, 'key'), action: t('Edit them; Ctrl+Enter or clicking away saves, Esc puts them back') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (its fields)') }
		]
	},
	mail: {
		type: 'mail',
		wall: 'use',
		doc: 'docs/editors/mail.md',
		view: [filtersView('menu')],
		autosaved: () => rpt("Changes to mail are sent to its server as you make them: there's nothing to save."),
		records: ['mail'],
		get label() { return t('Mail'); },
		get about() { return tip('Mail: folders, messages and writing them'); },
		icon: 'lucide:mail',
		hints: () => [
			{ keys: t('C', null, 'key'), action: t('New message') },
			{ keys: t('R / F', null, 'key'), action: t('Reply / forward') },
			{ keys: t('J / K', null, 'key'), action: t('Next / previous') },
			{ keys: t('M / S', null, 'key'), action: t('Read / flag') },
			{ keys: t('E / X', null, 'key'), action: t('Archive / delete') },
			{ keys: t('Drag a message', null, 'key'), action: t('Onto a folder') },
			{ keys: t('T / N', null, 'key'), action: t('Folders / sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a message', null, 'key'), action: t('Open it; shown a moment, it’s marked read') },
			{ keys: t('Ctrl+click / Shift+click', null, 'key'), action: t('Select several, or a run of them') },
			{ keys: t('Drag a message onto a folder', null, 'key'), action: t('Move it, and the others selected, there') },
			{ keys: t('Double-click a folder', null, 'key'), action: t('Rename it') },
			{ keys: t('Double-click a draft, Enter', null, 'key'), action: t('Go on writing it') },
			{ keys: t('C', null, 'key'), action: t('New message') },
			{ keys: t('R / Shift+R', null, 'key'), action: t('Reply / reply all') },
			{ keys: t('F', null, 'key'), action: t('Forward') },
			{ keys: t('Ctrl+Enter (writing)', null, 'key'), action: t('Send') },
			{ keys: t('Ctrl+S (writing)', null, 'key'), action: t('Save the draft now') },
			{ keys: t('J / K, Down / Up', null, 'key'), action: t('The next / previous message') },
			{ keys: t('M', null, 'key'), action: t('Mark as read or unread') },
			{ keys: t('S', null, 'key'), action: t('Flag or remove the flag') },
			{ keys: t('E', null, 'key'), action: t('Archive') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete what’s selected: to the Trash, or for good from it (asks first)') },
			{ keys: t('/', null, 'key'), action: t('Search') },
			{ keys: t('A / Alt+A', null, 'key'), action: t('Select all / none') },
			{ keys: t('T', null, 'key'), action: t('Toggle the folders') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	database: {
		type: 'database',
		wall: 'view',
		doc: 'docs/editors/database.md',
		autosaved: () => rpt("Changes to the database are saved as you make them: there's nothing to save."),
		records: ['database'],
		get label() { return t('Database'); },
		get about() { return tip('The database’s tables and records, and SurrealQL'); },
		icon: 'lucide:database',
		hints: () => [
			{ keys: t('Double-click', null, 'key'), action: t('Edit a cell') },
			{ keys: t('X', null, 'key'), action: t('Delete') },
			{ keys: t('Ctrl+D', null, 'key'), action: t('Duplicate') },
			{ keys: t('T / N', null, 'key'), action: t('Tables / sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a record', null, 'key'), action: t('Select it (its fields are in the sidebar)') },
			{ keys: t('Up / Down', null, 'key'), action: t('Select the previous / next record') },
			{ keys: t('Double-click a cell', null, 'key'), action: t('Edit its value (text, numbers, true or false)') },
			{ keys: t('Click a column heading', null, 'key'), action: t('Sort by it; again to reverse') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the selected record') },
			{ keys: t('Ctrl+D', null, 'key'), action: t('Duplicate the selected record') },
			{ keys: t('Right-click a record or table', null, 'key'), action: t('More actions') },
			{ keys: t('Ctrl+Enter (in Query)', null, 'key'), action: t('Run the SurrealQL') },
			{ keys: t('T', null, 'key'), action: t('Toggle the tables') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	chats: {
		type: 'chats',
		// The Chat editor's list does its job (E96); phones' Chat tab still shows it.
		retired: true,
		wall: 'use',
		doc: 'docs/editors/chat/chats-list.md',
		view: [filtersView('menu')],
		autosaved: () => rpt("Chats are saved as you make them: there's nothing to save."),
		records: ['chats'],
		get label() { return t('Chats'); },
		get about() { return tip('The list of chats'); },
		icon: 'lucide:messages-square',
		hints: () => [
			{ keys: t('Click', null, 'key'), action: t('Show in Chat editors') },
			{ keys: t('F2', null, 'key'), action: t('Rename') },
			{ keys: t('X', null, 'key'), action: t('Delete') }
		],
		keymap: () => [
			{ keys: t('Click a chat', null, 'key'), action: t('Show it in the Chat editors of this workspace that aren’t pinned to another') },
			{ keys: t('Up / Down', null, 'key'), action: t('Select the previous / next chat') },
			{ keys: t('Double-click / F2', null, 'key'), action: t('Rename the chat') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the chat (asks first), or the folder (its chats move up a level)') },
			{ keys: t('Click a pinned agent', null, 'key'), action: t('Start a chat with it') },
			{ keys: t('Drag a chat', null, 'key'), action: t('Onto a folder to file it, onto Pinned to pin it, onto Recent to unfile and unpin it') },
			{ keys: t('Drag a folder', null, 'key'), action: t('Onto another to move it inside, onto Folders for the top') },
			{ keys: t('Right-click a chat', null, 'key'), action: t('Pin, rename, move to a folder, export, delete') },
			{ keys: t('Right-click a folder', null, 'key'), action: t('New folder inside, rename, delete') }
		]
	},
	chat: {
		type: 'chat',
		wall: 'use',
		doc: 'docs/editors/chat/chat-editor.md',
		// The messages' boxes, set apart from the toolbar and sidebar's so they can be see-through
		// over an agent's picture while the regions aren't; their defaults and ranges are the regions' (`REGION_OPACITY`, `REGION_BLUR`).
		view: [
			{ key: 'box_overlap', get label() { return t('Message Boxes'); }, get switch_label() { return t('See-through Messages'); }, get on() { return t('See-through'); }, get off() { return t('Solid'); }, default: false, get tooltip() { return tip('The messages’ boxes are see-through, blurring the background behind them, as overlapping toolbars and sidebars are'); } },
			{ key: 'box_opacity', get label() { return t('Message Opacity (%)'); }, ...REGION_OPACITY, needs: 'box_overlap', get tooltip() { return tip('How opaque a see-through message’s box is'); } },
			{ key: 'box_blur', get label() { return t('Message Blur (px)'); }, ...REGION_BLUR, needs: 'box_overlap', get tooltip() { return tip('How much a see-through message’s box blurs what’s behind it'); } },
			{ key: 'box_outline', get label() { return t('Message Outlines'); }, default: false, get tooltip() { return tip('An outline around each message’s box, as the toolbar and sidebar have along their edge'); } }
		],
		autosaved: () => rpt("Chats are saved as you make them: there's nothing to save."),
		records: ['chats'],
		get label() { return t('Chat'); },
		get about() { return tip('One conversation with an agent'); },
		icon: 'lucide:message-square',
		sockets: () => ({ agent: t('Agent'), message: t('Message'), send: t('Send') }),
		hints: () => [
			{ keys: t('Enter', null, 'key'), action: t('Send') },
			{ keys: t('Shift+Enter', null, 'key'), action: t('New line') },
			{ keys: t('/', null, 'key'), action: t('Prompts') },
			{ keys: t('T / N', null, 'key'), action: t('Chats / sidebar') }
		],
		keymap: () => [
			{ keys: t('Enter (in the message box)', null, 'key'), action: t('Send') },
			{ keys: t('Shift+Enter', null, 'key'), action: t('A new line in the message') },
			{ keys: t('/ (starting a word in the message)', null, 'key'), action: t('List the prompts; Up, Down and Enter or Tab pick one, Esc closes the list') },
			{ keys: t('Enter (in a prompt’s form)', null, 'key'), action: t('Put the filled-in prompt in the message') },
			{ keys: t('Esc (while a reply is written)', null, 'key'), action: t('Stop it') },
			{ keys: t('Click a reply’s status line', null, 'key'), action: t('Show the turn’s thinking and tool calls in the sidebar') },
			{ keys: t('T', null, 'key'), action: t('Toggle the toolbar (the Chats list)') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (the agent, and a turn’s steps)') }
		]
	},
	dashboard: {
		type: 'dashboard',
		wall: 'use',
		doc: 'docs/editors/dashboard/README.md',
		autosaved: () => rpt("Changes to dashboards are saved as you make them: there's nothing to save."),
		records: ['dashboards'],
		get label() { return t('Dashboard'); },
		get about() { return tip('A grid of workflow forms, widgets and editors'); },
		icon: 'lucide:layout-dashboard',
		hints: () => [
			{ keys: t('E', null, 'key'), action: t('Edit') },
			{ keys: t('Ctrl+R', null, 'key'), action: t('Refresh all') },
			{ keys: t('T / N', null, 'key'), action: t('Panels') }
		],
		keymap: () => [
			{ keys: t('E', null, 'key'), action: t('Edit mode on or off: move, resize, add and remove what’s on the dashboard') },
			{ keys: t('Drag a widget’s header (Edit)', null, 'key'), action: t('Move it; what it lands on moves down') },
			{ keys: t('Drag a widget’s corner (Edit)', null, 'key'), action: t('Resize it') },
			{ keys: t('Drag a workflow from the toolbar or the Resource Manager', null, 'key'), action: t('Place it as a workflow form') },
			{ keys: t('Drag a widget from the toolbar or the Resource Manager', null, 'key'), action: t('Place it') },
			{ keys: t('Shift+A (Edit)', null, 'key'), action: t('Add a widget, a workflow or an editor where there’s room') },
			{ keys: t('X / Delete (Edit)', null, 'key'), action: t('Remove the selected widget') },
			{ keys: t('Ctrl+R', null, 'key'), action: t('Run every workflow form and widget again') },
			{ keys: t('T', null, 'key'), action: t('Toggle the toolbar (widgets, workflows and editors to place, in Edit mode)') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (the selected widget, the dashboard, Editor Settings)') }
		]
	},
	layout: {
		type: 'layout',
		doc: 'docs/editors/layout-editor/the-editor.md',
		drafts: 'layout:',
		get label() { return t('Layout Editor'); },
		get about() { return tip('One widget’s components, data sources and bindings, live'); },
		icon: 'lucide:app-window',
		hints: () => [
			{ keys: t('Shift+A', null, 'key'), action: t('Add') },
			{ keys: t('E', null, 'key'), action: t('Edit') },
			{ keys: t('X', null, 'key'), action: t('Delete') },
			{ keys: t('T / N', null, 'key'), action: t('Panels') }
		],
		keymap: () => [
			{ keys: t('Shift+A', null, 'key'), action: t('Add a component at the cursor: inside the selected container, or after the selected component') },
			{ keys: t('E', null, 'key'), action: t('Edit mode on or off: clicking selects components, or the controls work') },
			{ keys: t('Click a component (Edit)', null, 'key'), action: t('Select it, to set its properties in the sidebar') },
			{ keys: t('X / Delete (Edit)', null, 'key'), action: t('Delete the selected component and what’s inside it') },
			{ keys: t('Esc', null, 'key'), action: t('Select nothing') },
			{ keys: t('Ctrl+S', null, 'key'), action: t('Save the layout (it saves only by hand, or by Auto Save)') },
			{ keys: t('Ctrl+R', null, 'key'), action: t('Run every data source again') },
			{ keys: t('T', null, 'key'), action: t('Toggle the toolbar (the component tree)') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (Component, Data, Layout, Editor Settings)') }
		]
	},
	widgetview: {
		type: 'widgetview',
		wall: 'use',
		doc: 'docs/editors/layout-editor/the-editor.md#a-widget-area',
		get label() { return t('Widget'); },
		get about() { return tip('One widget, working, without a dashboard'); },
		icon: 'lucide:app-window-mac',
		hints: () => [
			{ keys: t('Ctrl+R', null, 'key'), action: t('Refresh') },
			{ keys: t('N', null, 'key'), action: t('Parameters') }
		],
		keymap: () => [
			{ keys: t('Ctrl+R', null, 'key'), action: t('Run its data sources again') },
			{ keys: t('Drag a widget from the Resource Manager', null, 'key'), action: t('Show it here') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (its parameters here)') }
		]
	},
	theme: {
		type: 'theme',
		doc: 'docs/editors/theme-editor.md',
		autosaved: () => rpt("A theme's changes are saved as you make them: there's nothing to save."),
		records: ['themes'],
		get label() { return t('Theme Editor'); },
		get about() { return tip('One theme: what it sets, and the components drawn in it'); },
		icon: 'lucide:palette',
		hints: () => [
			{ keys: t('N', null, 'key'), action: t('Sidebar') }
		],
		keymap: () => [
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar (what the theme sets)') }
		]
	},
	sites: {
		type: 'sites',
		doc: 'docs/editors/sites/README.md',
		view: [
			{
				key: 'sort', get label() { return t('Sort By'); }, default: 'order',
				choices: [
					{ value: 'order', get label() { return t('Order'); } },
					{ value: 'name', get label() { return t('Title'); } }, { value: 'address', get label() { return t('Address'); } }, { value: 'status', get label() { return t('Status'); } },
					{ value: 'kind', get label() { return t('Kind'); } }, { value: 'date', get label() { return t('Date'); } }
				]
			},
			{ key: 'reverse', get label() { return t('Reverse'); }, get tooltip() { return tip('Sort the other way'); }, default: false },
			filtersView('menu')
		],
		autosaved: () => rpt("Changes to a site and its posts are saved as you make them: there's nothing to save. Publishing is what readers see."),
		records: ['sites', 'database'],
		get label() { return t('Sites'); },
		get about() { return tip('A site’s pages and posts'); },
		icon: 'lucide:globe',
		hints: () => [
			{ keys: t('C', null, 'key'), action: t('New page, post or template') },
			{ keys: t('Double-click', null, 'key'), action: t('Write a post, or open a page’s layout') },
			{ keys: t('1–5', null, 'key'), action: t('Views') },
			{ keys: t('F2', null, 'key'), action: t('Rename') },
			{ keys: t('J / K', null, 'key'), action: t('Next / previous') },
			{ keys: t('N', null, 'key'), action: t('Sidebar') }
		],
		keymap: () => [
			{ keys: t('Click a row', null, 'key'), action: t('Select it and show it in the sidebar') },
			{ keys: t('Double-click a post, Enter', null, 'key'), action: t('Write it') },
			{ keys: t('Double-click a page, Enter', null, 'key'), action: t('Open its layout in the Layout Editor') },
			{ keys: t('Ctrl+click / Shift+click', null, 'key'), action: t('Select several, or a run of them') },
			{ keys: t('Esc (writing)', null, 'key'), action: t('Back to the list') },
			{ keys: t('C', null, 'key'), action: t('A new Page, post or web template, by the view') },
			{ keys: t('1 to 5', null, 'key'), action: t('Pages, Posts, Tags, Templates or Settings') },
			{ keys: t('F2', null, 'key'), action: t('Rename the Page, post or tag selected') },
			{ keys: t('Drag a Page', null, 'key'), action: t('Put it before or after a sibling: its Order') },
			{ keys: t('T', null, 'key'), action: t('Toggle the views') },
			{ keys: t('J / K, Down / Up', null, 'key'), action: t('The next / previous row') },
			{ keys: t('/', null, 'key'), action: t('Search') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the drafts selected, or unpublish what’s selected (asks first)') },
			{ keys: t('A / Alt+A', null, 'key'), action: t('Select all / none') },
			{ keys: t('N', null, 'key'), action: t('Toggle the sidebar') }
		]
	},
	info: {
		type: 'info',
		wall: 'use',
		doc: 'docs/editors/info.md',
		// The levels' counts say what the log holds, so they stay in sight.
		view: [filtersView('bar', true)],
		get label() { return t('Info'); },
		get about() { return tip('The activity log'); },
		icon: 'lucide:scroll-text',
		hints: () => [],
		keymap: () => []
	},
	// A canvas workspace's own (docs/editors/window/canvases.md#the-canvass-header): not an editor
	// type, since a canvas is a workspace's kind, but given a header, settings and a view as one is.
	canvas: {
		type: 'canvas',
		doc: 'docs/editors/window/canvases.md',
		overlaps: true,
		view: [
			{ key: 'grid', get label() { return t('Grid'); }, get tooltip() { return tip('The dots behind the windows and notes'); }, default: true },
			{ key: 'minimap', get label() { return t('Minimap'); }, get tooltip() { return tip('Every window and note in small, in the corner: click or drag in it to pan, scroll to zoom'); }, default: false }
		],
		get label() { return t('Canvas'); },
		get about() { return tip('Windows of editors, widgets, notes and pictures on a plane'); },
		icon: 'lucide:frame',
		hints: () => [
			{ keys: t('Shift+A', null, 'key'), action: t('Add') },
			{ keys: t('Shift+N / Shift+T', null, 'key'), action: t('Note / text') },
			{ keys: t('Space+drag', null, 'key'), action: t('Pan') },
			{ keys: t('Shift+1', null, 'key'), action: t('Zoom to fit') },
			{ keys: t('D+drag', null, 'key'), action: t('Annotate') }
		],
		keymap: () => [
			{ keys: t('Shift+A', null, 'key'), action: t('Add menu at the cursor: a note, a text, or a window of an editor or a workspace’s layout') },
			{ keys: t('Shift+N', null, 'key'), action: t('A note at the cursor') },
			{ keys: t('Shift+T', null, 'key'), action: t('A text at the cursor') },
			{ keys: t('Ctrl+J / Alt+P', null, 'key'), action: t('Put the selected in a new frame / take them out of their frames') },
			{ keys: t('T / N', null, 'key'), action: t('Toolbar / sidebar') },
			{ keys: t('A / Alt+A / Ctrl+I', null, 'key'), action: t('Select all / none / invert') },
			{ keys: t('Drag on empty space', null, 'key'), action: t('Box select') },
			{ keys: t('X / Delete', null, 'key'), action: t('Delete the selected notes, texts, pictures and frames') },
			{ keys: t('Space+drag / middle-mouse drag', null, 'key'), action: t('Pan') },
			{ keys: t('Ctrl+middle-mouse drag', null, 'key'), action: t('Pan over a window') },
			{ keys: t('Scroll over empty space', null, 'key'), action: t('Zoom') },
			{ keys: t('Home / Shift+1', null, 'key'), action: t('Zoom to fit') },
			{ keys: t('Shift+0', null, 'key'), action: t('Zoom to 100%') },
			{ keys: t('D+drag', null, 'key'), action: t('Annotate') }
		]
	},
	preferences: {
		type: 'preferences',
		doc: 'docs/editors/preferences/README.md',
		autosaved: () => rpt("Preferences are saved as you make them: there's nothing to save."),
		get label() { return t('Preferences'); },
		get about() { return tip('Settings'); },
		icon: 'lucide:settings',
		hints: () => [{ keys: t('Ctrl+F', null, 'key'), action: t('Search') }],
		keymap: () => [
			{ keys: t('Ctrl+F', null, 'key'), action: t('Search every page: the pages with nothing that matches fade, and the page shows only the panels that match') },
			{ keys: t('Alt+F', null, 'key'), action: t('Clear the search') }
		]
	}
};

/** Every kind of area, a canvas's too: what Preferences sets per editor and lists keys for. */
export const KIND_LIST = Object.values(EDITORS);

/** The editor types offered for an area: every kind but a canvas's own and those retired. */
export const EDITOR_LIST = KIND_LIST.filter((e) => e.type !== 'canvas' && !e.retired);

/** Shortcuts that work over any area. */
export const windowKeymap = (): Shortcut[] => [

	{ keys: t('Ctrl+S', null, 'key'), action: t('Save what the area under the pointer shows; over an area with nothing to save, the node editor used last') },
	{ keys: t('Ctrl+Z', null, 'key'), action: t('Undo the last change, wherever it was made') },
	{ keys: t('Ctrl+Shift+Z / Ctrl+Y', null, 'key'), action: t('Redo') },
	{ keys: t('Ctrl+Space', null, 'key'), action: t('Maximize the area under the pointer, or restore the layout') },
	{ keys: t('Ctrl+Alt+Space', null, 'key'), action: t('Show the area under the pointer full screen, or return (Esc too)') },
	{ keys: t('Ctrl+PageUp / Ctrl+PageDown', null, 'key'), action: t('Previous / next workspace') },
	{ keys: t('Drag from an area corner inward', null, 'key'), action: t('Split the area') },
	{ keys: t('Drag from an area corner onto a neighbour', null, 'key'), action: t('Join the two areas (the neighbour closes)') },
	{ keys: t('Ctrl+drag from an area corner onto another area', null, 'key'), action: t('Swap the two areas') },
	{ keys: t('Right-click an area header', null, 'key'), action: t('Split, close or maximize the area') },
	{ keys: t('Right-click in an area', null, 'key'), action: t("The editor's menus, unless what's under the pointer has its own") }
];
