/* The Quick Menu as Preferences keeps it (docs/editors/preferences/interface.md#pies), Global's and
   each editor type's, under `interface.quick_menu`, and opened on Alt+Q (`quick-menu.svelte.ts`):
   its wedges commands, and in the Node Editor's node types too. Without state, so it's tested
   beside it. */

import { PIE_SLOTS } from '#lib/components/pie-menu.ts';

/** One wedge of the quick menu (docs/editors/preferences/interface.md#pies): a command of an
    editor's header menus, the top bar's or an area's, by the command palette's id for it, which is
    the same in every area of a type (`palette.svelte.ts`); or in the Node Editor's, a node type, by
    `add:` and the type (`NODE_WEDGE`). Its name, icon, shortcut and menus are
    kept as they were when it was picked, so it's shown while no area offers it. */
export interface QuickItem {
	id: string;
	label: string;
	icon?: string;
	hint?: string;
	/** The menus it's in ("Top Bar › File"). */
	path?: string;
}

/** A quick menu's eight wedges in Blender's order (`PIE_ANGLES`), null where one is empty. */
export type QuickWedges = (QuickItem | null)[];

/** The quick menus Preferences keeps: Global's, and each editor type's own where it has one;
    a type without one has Global's. */
export type QuickMenus = Partial<Record<string, QuickWedges>>;

export const emptyWedges = (): QuickWedges => Array.from({ length: PIE_SLOTS }, () => null);

/** Commands that moved, by their old ids: File's New Workflow and New Behaviour, now in File ›
    Add (E95). A wedge saved with one runs it where it is now. */
const MOVED: Record<string, string> = {
	'top:file/new': 'top:file/add/workflow',
	'top:file/new-behaviour': 'top:file/add/behaviour'
};

/** A saved wedge, or null. */
function asQuickItem(saved: unknown): QuickItem | null {
	const s = (saved && typeof saved === 'object' ? saved : {}) as Record<string, unknown>;
	if (typeof s.id !== 'string' || !s.id || typeof s.label !== 'string') return null;
	const moved = MOVED[s.id];
	const item: QuickItem = { id: moved ?? s.id, label: s.label };
	// A moved one's menus are no longer where it was.
	for (const key of moved ? (['icon', 'hint'] as const) : (['icon', 'hint', 'path'] as const)) if (typeof s[key] === 'string' && s[key]) item[key] = s[key] as string;
	return item;
}

/** Saved quick menus, keeping what's sound: eight wedges each, and none of an empty one but
    Global's, so a Global emptied by hand isn't given the defaults again. */
export function asQuickMenus(saved: unknown): QuickMenus {
	const out: QuickMenus = {};
	if (!saved || typeof saved !== 'object') return out;
	for (const [scope, wedges] of Object.entries(saved)) {
		if (!Array.isArray(wedges)) continue;
		const kept = emptyWedges().map((_, i) => asQuickItem(wedges[i]));
		if (kept.some(Boolean) || scope === 'global') out[scope] = kept;
	}
	return out;
}

/** The wedges a kind of editor shows: its own, or Global's, or none. */
export const wedgesFor = (menus: QuickMenus, type: string): QuickWedges => menus[type] ?? menus.global ?? emptyWedges();

/** Put `item` (or nothing) in a scope's wedge `slot`. An editor type setting its first wedge
    starts from Global's; an editor type left with none is cleared, so it follows Global again. */
export function setWedge(menus: QuickMenus, scope: string, slot: number, item: QuickItem | null): QuickMenus {
	const wedges = [...(menus[scope] ?? (scope === 'global' ? emptyWedges() : wedgesFor(menus, scope)))];
	wedges[slot] = item;
	const next = { ...menus };
	if (wedges.some(Boolean) || scope === 'global') next[scope] = wedges;
	else delete next[scope];
	return next;
}

/** Put `item` in a scope's wedge `slot` as the picker does: a command already in another wedge
    of the scope moves, so it's never in two. */
export function placeWedge(menus: QuickMenus, scope: string, slot: number, item: QuickItem | null): QuickMenus {
	const wedges = wedgesFor(menus, scope);
	const twin = item ? wedges.findIndex((w, i) => i !== slot && w?.id === item.id) : -1;
	if (twin < 0) return setWedge(menus, scope, slot, item);
	// Both changes at once, so an editor type left with only the moved one isn't cleared between.
	const next = [...wedges];
	next[twin] = null;
	next[slot] = item;
	return { ...menus, [scope]: next };
}

/** A node type's wedge id, and the type of one, or undefined for a command's. */
export const NODE_WEDGE = 'add:';
export const nodeWedge = (type: string): string => NODE_WEDGE + type;
export const wedgeNodeType = (id: string): string | undefined => (id.startsWith(NODE_WEDGE) ? id.slice(NODE_WEDGE.length) : undefined);

/** Whether a scope's quick menu has `id`, and whether it's full. */
export const hasWedge = (menus: QuickMenus, scope: string, id: string): boolean => wedgesFor(menus, scope).some((w) => w?.id === id);
export const wedgesFull = (menus: QuickMenus, scope: string): boolean => wedgesFor(menus, scope).every(Boolean);

/** Add to Quick Menu, into its first empty wedge, or Remove from it; unchanged when it's to go in
    and the menu is full. */
export function toggleWedge(menus: QuickMenus, scope: string, item: QuickItem): QuickMenus {
	const wedges = wedgesFor(menus, scope);
	const at = wedges.findIndex((w) => w?.id === item.id);
	if (at >= 0) return setWedge(menus, scope, at, null);
	const free = wedges.indexOf(null);
	return free < 0 ? menus : setWedge(menus, scope, free, item);
}

/** Global's defaults, for a layout with none yet, in Blender's order (left, right, bottom, top,
    then the corners). `label` translates the names, which the commands' own replace once shown. */
const GLOBAL_DEFAULTS: ([string, string, string] | null)[] = [
	['top:edit/undo', 'Undo', 'lucide:undo-2'],
	['top:edit/redo', 'Redo', 'lucide:redo-2'],
	['top:edit/palette', 'Command Palette…', 'lucide:search'],
	['area:max', 'Maximize Area', 'lucide:maximize-2'],
	['area:full', 'Toggle Full Screen Area', 'lucide:fullscreen'],
	['top:edit/preferences', 'Preferences…', 'lucide:settings'],
	['top:edit/dictate', 'Dictate', 'lucide:mic'],
	['top:edit/voice_note', 'Record Voice Note', 'lucide:audio-lines']
];

export const defaultGlobal = (label: (english: string) => string = (s) => s): QuickWedges =>
	GLOBAL_DEFAULTS.map((d) => (d ? { id: d[0], label: label(d[1]), icon: d[2] } : null));

/** The quick menus as a saved layout gives them: Global's defaults where it has none, and the
    Node Editor's Quick Add picks of before (`pies.node.picks`, which the layout no longer
    keeps) moved into its empty wedges, so nobody loses them. */
export function readUpQuickMenus(saved: { quick_menu?: unknown; pies?: unknown } | null | undefined, label?: (english: string) => string): QuickMenus {
	const menus = asQuickMenus(saved?.quick_menu);
	if (!menus.global) menus.global = defaultGlobal(label);
	const old = (saved?.pies as { node?: { picks?: unknown } } | undefined)?.node?.picks;
	const picks = Array.isArray(old) ? [...new Set(old.filter((p): p is string => typeof p === 'string' && !!p))] : [];
	if (!picks.length) return menus;
	const wedges = [...(menus.node ?? emptyWedges())];
	for (const type of picks) {
		const free = wedges.indexOf(null);
		if (free < 0) break;
		if (!wedges.some((w) => w?.id === nodeWedge(type))) wedges[free] = { id: nodeWedge(type), label: type };
	}
	if (wedges.some(Boolean)) menus.node = wedges;
	return menus;
}
