/* The window layout (docs/editors/window/README.md): workspaces, each a tree of areas, each area
   showing an editor. Areas are made by splitting, so the layout is a binary tree of horizontal and
   vertical splits; closing an area gives its space to its neighbour (Blender's join).

   Each area keeps state per editor type it has shown (Blender's space data): switching an
   area to another editor and back restores it. The layout is application state, saved in
   the engine's config folder rather than in workflows. */

import { appearance, setAppearance, type Appearance, type Background } from './appearance.svelte.ts';
import { EDITORS, type ViewValues } from './editors.ts';
import { savedInterface, setInterfacePrefs, type Regions, type SavedInterface } from './interface.svelte.ts';
import { setWhatsNew, whatsNew } from './whats-new/whats-new.svelte.ts';
import { holders, layout } from './layout/store.svelte.ts';
import { settleCanvasAreas } from './layout/tree.svelte.ts';
import { ensureHome } from './layout/workspaces.svelte.ts';
import { layoutJson } from './layout/layout-json.ts';
import { recoverLayout } from './layout/recover.svelte.ts';
import { shippedName } from './layout/shipped-names.ts';
import { catalogueReady } from '#lib/i18n/i18n.svelte.ts';
import { fetchLayout, holding, saveSoon, shown } from './layout/sending.ts';
export { loadTemplates, savedWorkspaces, templates, type SavedWorkspace, type WorkspaceTemplate } from './layout/templates.svelte.ts';
import type { Pen, Stroke } from './annotate/strokes.ts';

export { holdLayout, saveOnLeaving } from './layout/sending.ts';

// The layout's parts, by job, in ./layout/.
export {
	activeWorkspace, apart, areas, embedded, findArea, footerShown, headerShown, holders, hover, homeWorkspace, inLayout, isApart, isHomeArea, isWidgetArea, layout, outerArea, PHONE_HOME, shownAreas, workspaceAreas
} from './layout/store.svelte.ts';
export { joinAreas, joinShape, type JoinShape, type JoinTolerance, type Rect } from './layout/join.svelte.ts';
export {
	canClose, closeArea, largestArea, resizeSplit, setAreaType, splitArea, swapAreas, toggleMaximized
} from './layout/areas.svelte.ts';
export {
	addEditorWorkspace, addWorkspace, cycleWorkspace, deleteWorkspace, duplicateWorkspace, moveWorkspace, renameWorkspace, setWorkspaceIcon, workspaceName
} from './layout/workspaces.svelte.ts';

export type EditorType = 'node' | 'assets' | 'agents' | 'skills' | 'prompts' | 'files' | 'text' | 'spreadsheet' | 'document' | 'image' | 'video' | 'view3d' | 'sequencer' | 'timeline' | 'docs' | 'terminal' | 'containers' | 'automations' | 'tasks' | 'task' | 'calendar' | 'event' | 'contacts' | 'contact' | 'mail' | 'database' | 'chats' | 'chat' | 'dashboard' | 'layout' | 'widgetview' | 'theme' | 'sites' | 'info' | 'preferences' | 'canvas';

/** Per-editor state of an area. Each editor reads and writes its own fields. */
export type Space = Record<string, unknown>;

/** What an area showed before something took it over (docs/editors/window/editor-types.md#opening-editors):
    the editor type and a copy of its state, for Back. */
export interface BackEntry {
	type: EditorType;
	space: Space | null;
	/** What Back says it returns to: the editor's name, or what it showed. */
	label: string;
}

/** An area's Editor Settings for one editor type (docs/editors/window/toolbar-and-sidebar.md#editor-settings), apart
    from the editor's own state so every editor has them the same way. */
export interface EditorSettings {
	/** The sidebar shows the Editor Settings tab. */
	open?: boolean;
	/** The sidebar shows the Docs tab, the editor's document (docs/editors/docs.md#help). */
	docs?: boolean;
	/** This area's background, over Preferences › Themes' (docs/editors/window/backgrounds.md).
	    Read it through `asBackground`: layouts from before pictures kept an effect's name. */
	background?: Background | string;
	/** The sidebar's and the toolbar's widths in pixels, once resized. */
	sidebar_width?: number;
	toolbar_width?: number;
	/** The sidebar shown, where it's only Editor Settings (`EditorBody`); others keep their own. */
	sidebar?: boolean;
	/** Blender's header options (docs/editors/window/area-header.md#header-options), `menus_collapsed`
	    Show Menus off, and the footer hidden (#footer). Unset `header_hidden` shows the header, except
	    on Home, where it starts hidden. */
	header_hidden?: boolean;
	header_bottom?: boolean;
	menus_collapsed?: boolean;
	footer_hidden?: boolean;
	/** The toolbar and sidebar's Overlap and Swap Sides, over Preferences'
	    (docs/editors/window/toolbar-and-sidebar.md#overlap-and-sides). */
	regions?: Partial<Regions>;
	/** The editor's view options, over Preferences'
	    (docs/editors/window/toolbar-and-sidebar.md#view-options). Read them through `viewFor`. */
	view?: Partial<ViewValues>;
}

export interface AreaLeaf {
	kind: 'area';
	id: string;
	type: EditorType;
	spaces: Partial<Record<EditorType, Space>>;
	/** Editor Settings per editor type. */
	settings?: Partial<Record<EditorType, EditorSettings>>;
	/** Back to Previous, newest last. */
	back?: BackEntry[];
}

export interface AreaSplit {
	kind: 'split';
	id: string;
	/** `row`: side by side (a vertical line between). `column`: one above the other. */
	dir: 'row' | 'column';
	/** Share of the first child, 0–1. */
	ratio: number;
	a: AreaTree;
	b: AreaTree;
}

export type AreaTree = AreaLeaf | AreaSplit;

/** Whatever holds an area tree: a tiled workspace, or a window on a canvas. */
export interface TreeHolder {
	root: AreaTree;
}

/** A window on a canvas (docs/editors/window/canvases.md): a tiled layout of its own in a
    rectangle of the plane, in pixels at Resolution Scale 1. */
export interface CanvasWindow extends TreeHolder {
	id: string;
	x: number;
	y: number;
	w: number;
	h: number;
	/** Its title bar's name, once renamed; unset shows its first area's editor. */
	name?: string;
	/** A widget placed on the plane: one Widget area, with no header and no corners, its bar
	    shown only while the pointer is over it (docs/editors/window/canvases.md). */
	widget?: true;
	/** The frame it's in (docs/editors/window/canvas-items.md#frames-on-a-canvas), the Node Editor's `parent`. */
	frame?: string;
}

/** A canvas's view: the plane's point at the middle of the workspace, and the zoom (1 is 100%),
    so resizing the window keeps what's in the middle where it is. */
export interface CanvasView {
	x: number;
	y: number;
	zoom: number;
}

/** A note on a canvas (docs/editors/window/canvas-items.md#notes-on-a-canvas), Miro's sticky:
    Markdown on a coloured card; or a text or a picture, kept and arranged as one is. `h` is the
    least it's drawn, grown to fit its text. */
export interface CanvasNote {
	id: string;
	x: number;
	y: number;
	w: number;
	h: number;
	text: string;
	/** One of the design system's palettes (`NOTE_COLOURS`); unset is yellow, or a text's the
	    theme's text colour, or a frame's grey. */
	colour?: string;
	/** Text: words with no card, Miro's text (docs/editors/window/canvas-items.md#text-on-a-canvas); a
	    picture: an image resource, Miro's image
	    (docs/editors/window/canvas-items.md#pictures-on-a-canvas); a frame: a named box round others,
	    its text its name (docs/editors/window/canvas-items.md#frames-on-a-canvas). */
	kind?: 'text' | 'picture' | 'frame';
	/** A picture's image, its reference (`image:<id>`); its text is empty. */
	image?: string;
	/** A text's font size, in the plane's units; unset is `TEXT_SIZE`. */
	size?: number;
	/** A text's width was set by its edges, its words wrapped to it; unset, it's as wide as they are. */
	fixed?: boolean;
	/** The frame it's in, a frame's the one round it; one naming a frame that's gone is in none. */
	frame?: string;
}

/** A canvas workspace's plane: its windows, notes and annotations, and its view. */
export interface Canvas {
	windows: CanvasWindow[];
	notes?: CanvasNote[];
	/** Its windows' and notes' ids, back to front, one stack
	    (docs/editors/window/canvas-items.md#order-on-a-canvas); what it lacks goes on top, notes under
	    windows (`stackOf`). */
	order?: string[];
	view: CanvasView;
	/** A window filling the view (Maximize), the plane kept for Back. */
	maximized?: string | null;
	/** Its annotations, one layer just under the backmost window they touch (docs/editors/annotations.md).
	    Replaced as a whole list, never changed in place: its JSON is kept (./layout/layout-json.ts). */
	strokes?: Stroke[];
	/** What new strokes are drawn with. */
	pen?: Pen;
	/** The canvas's own header, Editor Settings and view options, kept as an area's are, though
	    it's no area of a layout: a `canvas` one, never offered as an editor type (`canvasArea`). */
	area?: AreaLeaf;
}

export interface Workspace {
	id: string;
	name: string;
	/** Shown on its tab before the name (an Iconify name). Home's is always the house. */
	icon?: string | null;
	/** The icon's colour: `primary`, `accent` or `#rrggbb`; unset is the tab's text's. */
	icon_colour?: string | null;
	/** A tiled workspace's areas. A canvas has `canvas` instead; read either through `holders`. */
	root?: AreaTree;
	canvas?: Canvas;
	/** Home (docs/editors/dashboard/home.md): always the first tab, one Dashboard area that
	    can't be split, joined, swapped, closed or changed. */
	home?: boolean;
	/** An area shown alone (Ctrl+Space), the rest of the layout kept for later. */
	maximized?: string | null;
	/** The saved workspace it was saved as or added from (`workspace:<id>`), which Update Saved
	    Workspace writes again (docs/editors/window/workspaces.md#saved-workspaces). */
	saved?: string | null;
}

/** The File Browser's bookmarks and recent folders (docs/editors/file-browser/browsing.md#layout):
    the window's, like Blender's, so every File Browser shares them. */
export interface Places {
	bookmarks: string[];
	recent: string[];
}

export interface SavedLayout {
	version: 1;
	workspaces: Workspace[];
	active: string;
	places?: Places;
	/** The active task, which Task editors show (docs/editors/task.md). */
	active_task?: string | null;
	/** The active event, which Event editors show (docs/editors/event.md). */
	active_event?: string | null;
	/** The active contact, which Contact editors show (docs/editors/contact.md). */
	active_contact?: string | null;
	/** The active sequence, which Timelines show (docs/editors/timeline.md). */
	active_sequence?: string | null;
	/** Theme, palettes and background effects (docs/editors/preferences/themes.md). */
	appearance?: Appearance;
	/** Preferences › Interface (docs/editors/preferences/interface.md). */
	interface?: SavedInterface;
	/** The newest What's New entry seen (docs/editors/window/commands.md#whats-new). */
	whats_new?: string | null;
	/** The command palette's Recent (docs/editors/window/commands.md#command-palette). */
	palette_recent?: string[];
}

/** The area's state for an editor type, made with `init` the first time. */
export function space<T extends Space>(leaf: AreaLeaf, type: EditorType, init: () => T): T {
	const have = leaf.spaces[type];
	if (!have) leaf.spaces[type] = init();
	else {
		moveView(leaf, type, have);
		// A state written elsewhere (a shipped dashboard's area widget, an older layout) may set
		// only some fields: the rest start as the editor's own.
		for (const [k, v] of Object.entries(init())) if (!(k in have)) have[k] = v;
	}
	return leaf.spaces[type] as T;
}

/** View options kept in an editor's state before they could follow Preferences, by their
    state's name: they were set in every area, so those still at the editor's default are
    dropped and the rest become the area's own. Remove after v0.1. */
const OLD_VIEW: Partial<Record<EditorType, Record<string, string>>> = {
	node: { grid: 'grid', snap: 'snap' },
	text: { line_numbers: 'line_numbers', wrap: 'wrap' },
	files: { view: 'display', sort: 'sort', reverse: 'reverse', hidden: 'hidden' },
	tasks: { view: 'display' }
};

function moveView(leaf: AreaLeaf, type: EditorType, have: Space): void {
	const old = OLD_VIEW[type];
	if (!old || !Object.keys(old).some((k) => k in have)) return;
	const view: Partial<ViewValues> = {};
	for (const [k, key] of Object.entries(old)) {
		const v = have[k];
		delete have[k];
		const option = EDITORS[type].view?.find((o) => o.key === key);
		if (option && v !== undefined && v !== option.default) view[key] = v as boolean | string | number;
	}
	if (!Object.keys(view).length) return;
	leaf.settings ??= {};
	leaf.settings[type] ??= {};
	const s = leaf.settings[type]!;
	s.view = { ...view, ...s.view };
}

/** The area's Editor Settings for the editor it shows, made the first time. Call from event
    handlers, not while rendering; read `area.settings?.[area.type]` there. */
export function editorSettings(leaf: AreaLeaf): EditorSettings {
	leaf.settings ??= {};
	leaf.settings[leaf.type] ??= {};
	return leaf.settings[leaf.type]!;
}

// ── Saving ───────────────────────────────────────────────────────────────────

/** Load the saved layout (or the default one when there's none), then save every change after
    it. Throws if the engine can't be reached; nothing is shown or saved until it loads. */
export async function loadLayout(): Promise<void> {
	const got = await fetchLayout();
	await showLayout(got.data);
	shown(got.revision, { show: showLayout, json: () => layoutJson(layoutData()) });
	layout.ready = true;
}

/** A layout, shown: the saved one as it loads, or another tab's with this tab's change made over
    it (./layout/sending.ts). */
async function showLayout(saved: unknown): Promise<void> {
	const { data, fresh } = await recoverLayout(saved);
	// A layout the window never saved (a new install's, the engine's startup set) has its
	// shipped workspaces named in the language shown, once: then they're the user's names.
	if (fresh || !data.interface) {
		await catalogueReady();
		for (const ws of data.workspaces) if (!ws.home) ws.name = shippedName(ws.name);
	}
	layout.workspaces = data.workspaces;
	layout.active = data.active;
	ensureHome(fresh);
	for (const ws of layout.workspaces) for (const h of holders(ws)) settleCanvasAreas(h.root);
	layout.places = { bookmarks: data.places?.bookmarks ?? [], recent: data.places?.recent ?? [] };
	layout.activeTask = data.active_task ?? null;
	layout.activeEvent = data.active_event ?? null;
	layout.activeContact = data.active_contact ?? null;
	layout.activeSequence = data.active_sequence ?? null;
	layout.paletteRecent = Array.isArray(data.palette_recent) ? data.palette_recent.filter((id) => typeof id === 'string') : [];
	// A layout saved before appearance settings existed keeps this browser's.
	if (data.appearance) setAppearance(data.appearance);
	setInterfacePrefs(data.interface);
	// A new install's layout is the engine's, written at first start: the editor never saved it.
	setWhatsNew(data.whats_new, fresh || !data.interface);
}

/** Call from an effect: saves the layout half a second after it stops changing. */
export function saveLayoutSoon(): void {
	if (!layout.ready || holding()) return;
	saveSoon(layoutJson(layoutData()));
}

/** The layout as it's saved. The workspaces as they are, read through by JSON, which follows
    every field as a snapshot would: `$state.snapshot` clones each number on its own, slow for a
    canvas's many strokes, whose JSON is kept until they're replaced (./layout/layout-json.ts). */
function layoutData(): SavedLayout {
	return {
		version: 1,
		workspaces: layout.workspaces,
		active: layout.active,
		places: $state.snapshot(layout.places),
		active_task: layout.activeTask,
		active_event: layout.activeEvent,
		active_contact: layout.activeContact,
		active_sequence: layout.activeSequence,
		appearance: $state.snapshot(appearance),
		interface: savedInterface(),
		whats_new: whatsNew.seen,
		palette_recent: $state.snapshot(layout.paletteRecent)
	};
}
