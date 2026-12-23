/* The Quick Menu (docs/editors/preferences/interface.md#pies): Alt+Q's pie round the pointer in
   every editor, Blender's Quick Favourites, its wedges Preferences' (`pies.ts`) for the editor type
   under the pointer, or Global's. A wedge runs its command as the command palette does
   (`quickCommands`); one not offered here is greyed. The Node Editor gives its node types'
   wedges (`quickResolver`), placed where the pie opened. Add to and Remove from Quick Menu are on
   menu items' right-click (`quick-items.ts`). */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { PopupMenuItem } from '#lib/components/popup-menu.ts';
import { OVERLAYS, overlayOpen } from '#lib/utils/overlay_open.ts';
import { tip, t } from '#lib/i18n/i18n.svelte.ts';
import { interfacePrefs } from './interface.svelte.ts';
import { findArea, layout } from './layout.svelte.ts';
import { popup } from './open-editor.svelte.ts';
import { quickCommands } from './palette.svelte.ts';
import { hasWedge, toggleWedge, wedgesFor, wedgesFull, type QuickItem } from './pies.ts';
import { typing } from './undo.svelte.ts';

export interface Point {
	x: number;
	y: number;
}

/** The pie open, round a point on screen, over an area or none (the top bar, a canvas's plane). */
export const quickMenu = $state<{ open: (Point & { area: string | null }) | null }>({ open: null });

/** A wedge as the pie shows it, and what picking it does. */
export interface QuickEntry {
	item: PopupMenuItem;
	run?: () => void;
}

/** An editor's own wedges, given the wedge and where the pie opened; undefined for a command. */
export type QuickResolver = (w: QuickItem, at: Point) => QuickEntry | undefined;

const resolvers = new Map<string, QuickResolver>();

/** An area gives its own wedges (the Node Editor's node types) while it lives: call from an
    `$effect`, which the returned function ends. */
export function quickResolver(area: string, resolve: QuickResolver): () => void {
	resolvers.set(area, resolve);
	return () => {
		if (resolvers.get(area) === resolve) resolvers.delete(area);
	};
}

// Where the pointer is, which the key opens the pie round; null until it has moved.
let pointer: Point | null = null;
if (typeof window !== 'undefined')
	window.addEventListener('pointermove', (e) => (pointer = { x: e.clientX, y: e.clientY }), { capture: true, passive: true });

/** Where to open before the pointer has moved: the centre of what has focus, else of the area
    used last (or the first drawn), else of the window. */
function fallbackPoint(): Point & { area: string | null } {
	const focus = document.activeElement;
	const from = focus && focus !== document.body ? focus : null;
	const area = from?.closest<HTMLElement>('[data-area]') ?? document.querySelector<HTMLElement>(`[data-area="${layout.hovered}"]`) ?? document.querySelector<HTMLElement>('[data-area]');
	const box = (from && from.getBoundingClientRect().width ? from : area)?.getBoundingClientRect();
	if (!box) return { x: window.innerWidth / 2, y: window.innerHeight / 2, area: null };
	return { x: box.x + box.width / 2, y: box.y + box.height / 2, area: area?.dataset.area ?? null };
}

/** Whether the only overlay open is the editor pop-up's window, with the pointer inside it. */
function inPopup(at: Point | null): boolean {
	if (!popup.open || !at) return false;
	const overlays = document.querySelectorAll(OVERLAYS);
	const under = document.elementFromPoint(at.x, at.y);
	return overlays.length === 1 && overlays[0].matches('.modal-overlay') && !!under?.closest(`[data-area="${popup.area.id}"]`);
}

/** The scope of an area's quick menu: its editor type, or Global without one. */
export function quickScope(area: string | null): string {
	return (findArea(area) ?? (area && popup.area.id === area ? popup.area : undefined))?.type ?? 'global';
}

/** Alt+Q, by the key's letter or where it's the Q key and types no letter (macOS's Option+Q
    types œ), except while typing or with a pop-up open (the editor pop-up's window allows it
    with the pointer inside). Opens the pie over the area under the
    pointer. */
export function quickKey(e: KeyboardEvent): boolean {
	const key = e.key.toLowerCase();
	const q = key === 'q' || (e.code === 'KeyQ' && !/^[a-z]$/.test(key));
	if (!q || !e.altKey || e.ctrlKey || e.metaKey || e.shiftKey || typing(e) || (overlayOpen() && !inPopup(pointer))) return false;
	e.preventDefault();
	if (e.repeat || quickMenu.open) return true;
	if (!pointer) {
		quickMenu.open = fallbackPoint();
		return true;
	}
	const under = document.elementFromPoint(pointer.x, pointer.y)?.closest<HTMLElement>('[data-area]');
	quickMenu.open = { ...pointer, area: under?.dataset.area ?? null };
	return true;
}


/** The wedges the pie shows over `area`, in slot order, null where one is empty: a command as
    its menu gives it now, an editor's own as it resolves it, and what isn't offered here greyed,
    as it was when it was picked. */
export function quickEntries(area: string | null, at: Point): (QuickEntry | null)[] {
	const wedges = wedgesFor(interfacePrefs.quick_menu, quickScope(area));
	const resolve = area ? resolvers.get(area) : undefined;
	const commands = new Map(quickCommands(area).map((c) => [c.id, c]));
	return wedges.map((w) => {
		if (!w) return null;
		const own = resolve?.(w, at);
		if (own) return own;
		const c = commands.get(w.id);
		if (!c) return { item: { id: w.id, label: w.label, icon: w.icon, disabled: true } };
		return { item: { id: w.id, label: c.label, icon: c.icon ?? w.icon, disabled: c.disabled }, run: c.action };
	});
}

/** Add to Quick Menu, or Remove from it, for a command or a node type in `scope`'s quick menu
    (an editor type's own, started from Global's, or Global's from the top bar): greyed, saying
    why, while it's full. */
export function quickToggleItems(scope: string, item: QuickItem): MenuButtonItem[] {
	const on = hasWedge(interfacePrefs.quick_menu, scope, item.id);
	const full = !on && wedgesFull(interfacePrefs.quick_menu, scope);
	return [{
		id: 'quick-menu',
		label: on ? t('Remove from Quick Menu') : t('Add to Quick Menu'),
		icon: on ? 'lucide:star-off' : 'lucide:star',
		disabled: full,
		description: full ? tip('The Quick Menu is full: remove one of its eight first') : undefined,
		onclick: () => { interfacePrefs.quick_menu = toggleWedge(interfacePrefs.quick_menu, scope, item); }
	}];
}
