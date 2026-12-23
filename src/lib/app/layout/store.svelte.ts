/* The layout's state (../layout.svelte.ts) and finding areas in it: a workspace's, or one shown
   in a dashboard's widget. */

import type { AreaLeaf, AreaSplit, AreaTree, Places, TreeHolder, Workspace } from '../layout.svelte.ts';
import { nodes } from './tree.svelte.ts';

export const layout = $state<{
	ready: boolean;
	workspaces: Workspace[];
	active: string;
	/** The area under the pointer: shortcuts go to it, as in Blender. */
	hovered: string | null;
	/** The node editor area used last, for shortcuts pressed elsewhere (Ctrl+S, say). */
	lastNode: string | null;
	/** The Text Editor area used last: where the File Browser opens texts. */
	lastText: string | null;
	/** The Terminal used last: where Open Terminal Here opens one. */
	lastTerminal: string | null;
	/** The Info editor used last: where a container's Logs opens. */
	lastInfo: string | null;
	places: Places;
	/** The task selected last in a Tasks editor, or shown from elsewhere: what a Task editor
	    shows unless it keeps its own, as Blender's Properties editor shows the active object. */
	activeTask: string | null;
	/** The event chosen last in a Calendar editor, or shown from elsewhere: what an Event editor
	    shows unless it keeps its own (docs/editors/event.md). */
	activeEvent: string | null;
	/** The contact chosen last in a Contacts editor, or shown from elsewhere: what a Contact
	    editor shows unless it keeps its own (docs/editors/contact.md). */
	activeContact: string | null;
	/** The sequence of the Video Sequencer used last: what a Timeline shows unless it keeps its
	    own (docs/editors/timeline.md#what-it-shows). */
	activeSequence: string | null;
	/** The command palette's items picked last, newest first, by id
	 * (docs/editors/window/commands.md#command-palette). */
	paletteRecent: string[];
}>({ ready: false, workspaces: [], active: '', hovered: null, lastNode: null, lastText: null, lastTerminal: null, lastInfo: null, places: { bookmarks: [], recent: [] }, activeTask: null, activeEvent: null, activeContact: null, activeSequence: null, paletteRecent: [] });

export function activeWorkspace(): Workspace | undefined {
	return layout.workspaces.find((w) => w.id === layout.active) ?? layout.workspaces[0];
}

// ── Finding areas ────────────────────────────────────────────────────────────

export function areas(root: AreaTree): AreaLeaf[] {
	return [...nodes(root)].map((n) => n.node).filter((n): n is AreaLeaf => n.kind === 'area');
}

/** What holds a workspace's area trees: the workspace itself, or a canvas's windows. */
export function holders(ws: Workspace): TreeHolder[] {
	if (ws.canvas) return ws.canvas.windows;
	return ws.root ? [ws as TreeHolder] : [];
}

/** Every area of a workspace's trees, a canvas's windows' too (not those in widgets: `shownAreas`). */
export function workspaceAreas(ws: Workspace): AreaLeaf[] {
	return holders(ws).flatMap((h) => areas(h.root));
}

/** An area or split in a workspace, with the tree holding it (the workspace, or a canvas's window). */
export function locate(id: string): { ws: Workspace; holder: TreeHolder; node: AreaTree; parent: AreaSplit | null } | null {
	for (const ws of layout.workspaces) {
		for (const holder of holders(ws)) {
			for (const { node, parent } of nodes(holder.root)) if (node.id === id) return { ws, holder, node, parent };
		}
	}
	return null;
}

/** A widget's area on a canvas: it is the window, so it has no header, corners or splits, and
    nothing else is shown in it (docs/editors/window/canvases.md). */
export function isWidgetArea(id: string | null | undefined): boolean {
	const found = id ? locate(id) : null;
	return !!found && 'widget' in found.holder && !!found.holder.widget;
}

/** Areas shown inside dashboard widgets (docs/editors/dashboard/placements.md#area-widgets), by id,
    with the area that shows the dashboard they're on (`host`, itself maybe another widget's). They
    aren't in any workspace's tree: they can't be split, joined, swapped, maximized or closed. */
export const embedded = $state<Record<string, { leaf: AreaLeaf; host: string }>>({});

/** Areas in no workspace, each drawn on its own: a phone's, one for each of its tabs
    (docs/editors/window/phone.md). They're never saved with the layout. */
export const apart = $state<Record<string, AreaLeaf>>({});

/** The phone's Home tab, which shows Home's dashboard as Home's own area does. */
export const PHONE_HOME = 'phone-home';

/** Whether the area is one of the phone's. */
export function isApart(id: string | null | undefined): boolean {
	return !!id && id in apart;
}

/** An area of a workspace, one inside a widget, a canvas's own, or a phone's. */
export function findArea(id: string | null | undefined): AreaLeaf | undefined {
	const found = id ? locate(id) : null;
	if (found?.node.kind === 'area') return found.node;
	if (!id) return undefined;
	return embedded[id]?.leaf ?? apart[id] ?? layout.workspaces.find((ws) => ws.canvas?.area?.id === id)?.canvas?.area;
}

/** The area is the one under the pointer: hovered, and the last of its type for the shortcuts
 * and status bar that follow the last node editor, text editor, terminal or info area. */
export function hover(id: string): void {
	layout.hovered = id;
	const type = findArea(id)?.type;
	if (type === 'node') layout.lastNode = id;
	if (type === 'text') layout.lastText = id;
	if (type === 'terminal') layout.lastTerminal = id;
	if (type === 'info') layout.lastInfo = id;
}

/** Whether the area is in a workspace's tree, where the layout can change around it. */
export function inLayout(id: string | null | undefined): boolean {
	return !!id && locate(id)?.node.kind === 'area';
}

/** A workspace's areas and those shown in its dashboards' widgets: everything it shows. */
export function shownAreas(ws: Workspace): AreaLeaf[] {
	const own = workspaceAreas(ws);
	const ids = new Set(own.map((a) => a.id));
	const inWidgets = Object.keys(embedded).filter((id) => ids.has(outerArea(id) ?? ''));
	return [...own, ...inWidgets.map((id) => embedded[id].leaf)];
}

/** The workspace area that shows an area: itself, or the one holding the dashboard it's a widget
    of, however deep. */
export function outerArea(id: string | null | undefined): string | null {
	let at = id ?? null;
	for (let i = 0; at && embedded[at] && i < 64; i++) at = embedded[at].host;
	return at;
}

/** The Home workspace. */
export function homeWorkspace(): Workspace | undefined {
	return layout.workspaces.find((w) => w.home);
}

/** Home's one area: it can't be split, joined, swapped, closed or given another editor. A phone's
    Home tab is Home too. */
export function isHomeArea(id: string | null | undefined): boolean {
	if (id === PHONE_HOME) return true;
	const home = homeWorkspace();
	return !!id && home?.root?.kind === 'area' && home.root.id === id;
}

/** Whether the area's header is shown: Show Header, which starts off on Home (on a desktop). */
export function headerShown(leaf: AreaLeaf): boolean {
	// A phone's editor always has its header: it's where the toolbar and sidebar open from.
	if (isApart(leaf.id)) return true;
	return !(leaf.settings?.[leaf.type]?.header_hidden ?? isHomeArea(leaf.id));
}

/** Whether the area's footer is shown, for an editor that has one: View › Footer, on at first. */
export function footerShown(leaf: AreaLeaf): boolean {
	return !leaf.settings?.[leaf.type]?.footer_hidden;
}
