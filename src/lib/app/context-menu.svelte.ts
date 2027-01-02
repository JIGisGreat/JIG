/* Right-click menus (docs/editors/window/commands.md#context-menus). Editors open their own for
   what's under the pointer (a node, a file, a workspace tab) through `openContextMenu`; anywhere
   else in an area, right-click shows that area's header menus (View, Select, …) with Area at the
   end, so there's always a menu and never the browser's, except in text fields, which keep theirs
   (copy, paste). One menu is shown at a time, by the window. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { areaMenu } from './area-menu.ts';
import { inLayout } from './layout.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** One of an editor's header menus: what AreaHeader shows as a button, and what right-click
    offers as a submenu. */
export interface HeaderMenu {
	id: string;
	label: string;
	items: () => MenuButtonItem[];
	disabled?: boolean;
	searchable?: boolean;
	/** The header's button opens this instead of a menu of `items` (the node editor's Add, a
	    mega menu), given the button; `items` is still what right-clicking the area offers. */
	open?: (button: HTMLElement) => void;
}

const menus = new Map<string, () => HeaderMenu[]>();

/** An area's header menus, as its header shows them now. Returns a function that removes them. */
export function setAreaMenus(area: string, list: () => HeaderMenu[]): () => void {
	menus.set(area, list);
	return () => {
		if (menus.get(area) === list) menus.delete(area);
	};
}

/** The areas whose header menus are drawn now, by id: what the quick menu's choices are read
    from (`palette.svelte.ts`). */
export const menuAreas = (): string[] => [...menus.keys()];

/** The area's header menus as submenus, then Area (with the header's options). The pop-up
    window's editor gets only the header's options, and the File Browser in a file dialog none. */
export function areaContextItems(area: string, replace: Record<string, () => MenuButtonItem[]> = {}): MenuButtonItem[] {
	const list = menus.get(area)?.() ?? [];
	// View › Area is left out of View here: Area comes at the end anyway (1cb9).
	const items: MenuButtonItem[] = list.map((m) => ({
		id: m.id,
		label: m.label,
		disabled: m.disabled,
		children: (replace[m.id] ?? m.items)().filter((i) => i.id !== 'area')
	}));
	const options = areaMenu(area);
	if (options.length) items.push({ id: 'area', label: inLayout(area) ? t('Area') : t('Header'), separator: list.length > 0, children: options });
	return items;
}

export const contextMenu = $state<{
	open: { x: number; y: number; title?: string; items: MenuButtonItem[]; searchable?: boolean } | null;
}>({ open: null });

/** `searchable` gives it a search field that filters every item, as a pop-up Add menu has. */
// What had focus as the menu opened (a row given the context-menu key), given it back as it closes.
let opener: HTMLElement | null = null;

export function openContextMenu(x: number, y: number, items: MenuButtonItem[], title?: string, searchable = false): void {
	const now = document.activeElement;
	if (!contextMenu.open) opener = now instanceof HTMLElement && now !== document.body && !now.closest('.pm') ? now : null;
	contextMenu.open = { x, y, title, items, searchable };
}

/** Closed: focus back where it was, as a menu button's is, unless what was picked put it
    somewhere else already (a dialog, a field to rename in). */
export function closeContextMenu(): void {
	contextMenu.open = null;
	const now = document.activeElement;
	if (opener?.isConnected && (!now || now === document.body || now.closest('.pm'))) opener.focus({ preventScroll: true });
	opener = null;
}
