/* The command palette (docs/editors/window/commands.md#command-palette): Blender's menu search
   (F3), also on Ctrl+K. It walks the top bar's menus and the header menus of the area under the
   pointer, or the one used last, each item with the path of menus it's in. The items are the menus'
   own, so each acts on the area it came from, whichever is under the pointer once it's picked. The
   window's own follow: a canvas's windows and notes to go to, workspaces to switch to, editor types for the
   area, and Preferences' pages. What was picked last is listed first while the field is empty, as
   Blender's search does. */

import type { CommandItem } from '#lib/components/CommandPalette.svelte';
import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import { PREF_PAGES } from '#lib/editors/preferences/pages.ts';
import { areaMenu, headerItems, layoutItems } from './area-menu.ts';
import { areaContextItems, menuAreas } from './context-menu.svelte.ts';
import { EDITOR_LIST, EDITORS } from './editors.ts';
import { findArea, inLayout, isHomeArea, layout, setAreaType, workspaceName, type AreaLeaf, type EditorType } from './layout.svelte.ts';
import { popup } from './open-editor.svelte.ts';
import { openPreferences, topMenus } from './top-menus.svelte.ts';
import { goToWindow, windowIcon, windowTitle } from './canvas/windows.svelte.ts';
import { goToNote, isText, noteTitle } from './canvas/notes.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

export const palette = $state<{ open: boolean; area: string | null }>({ open: false, area: null });

/** How many Recent keeps, as Blender's recent searches. */
const RECENT = 10;

/** Opens it for the area under the pointer (the last one hovered, so the one used last when
    the pointer is over the top bar), or closes it. */
export function togglePalette(): void {
	if (palette.open) {
		palette.open = false;
		return;
	}
	palette.area = layout.hovered;
	palette.open = true;
}

/** Opens it, as its key does: Edit › Command Palette…, and its wedge in the Quick Menu. */
export function openPalette(): void {
	if (!palette.open) togglePalette();
}

/** Every leaf of the menus, walked with a stack, its path the menus it's in ("File › Open").
    A disabled menu's items are disabled. */
export function leaves(menus: MenuButtonItem[], group: string, prefix: string): CommandItem[] {
	const out: CommandItem[] = [];
	const stack: { item: MenuButtonItem; path: string[]; ids: string[]; off: boolean }[] = [];
	const push = (items: MenuButtonItem[], path: string[], ids: string[], off: boolean) => {
		for (let i = items.length - 1; i >= 0; i--) stack.push({ item: items[i], path, ids, off });
	};
	push(menus, [], [], false);
	while (stack.length) {
		const { item, path, ids, off } = stack.pop()!;
		const disabled = off || !!item.disabled;
		if (item.children?.length) {
			push(item.children, [...path, item.label], [...ids, item.id], disabled);
			continue;
		}
		const run = item.onclick;
		if (!run) continue;
		out.push({
			id: `${prefix}:${[...ids, item.id].join('/')}`,
			label: item.label,
			subtitle: path.join(' › ') || undefined,
			keywords: item.keywords,
			icon: item.icon,
			shortcut: item.keys ?? item.hint,
			group,
			disabled,
			action: run
		});
	}
	return out;
}

/** The windows of the canvas shown, to go to. */
function canvasWindows(): CommandItem[] {
	const canvas = layout.workspaces.find((ws) => ws.id === layout.active)?.canvas;
	return (canvas?.windows ?? []).map((win): CommandItem => ({
		id: `window:${win.id}`,
		label: windowTitle(win),
		subtitle: t('Window'),
		icon: windowIcon(win),
		group: t('Windows'),
		action: () => goToWindow(canvas!, win.id)
	}));
}

/** The notes and texts of the canvas shown, found by what they say, to go to; pictures have no
    words to find. */
function canvasNotes(): CommandItem[] {
	const canvas = layout.workspaces.find((ws) => ws.id === layout.active)?.canvas;
	return (canvas?.notes ?? []).flatMap((note): CommandItem[] => {
		const label = noteTitle(note);
		if (!label) return [];
		return [{
			id: `note:${note.id}`,
			label,
			subtitle: isText(note) ? t('Text') : t('Note'),
			keywords: note.text,
			icon: isText(note) ? 'lucide:type' : 'lucide:sticky-note',
			group: t('Notes'),
			mine: true,
			action: () => goToNote(canvas!, note.id)
		}];
	});
}

/** The window's own: a canvas's windows and notes, the other workspaces, the other editor types for the
    area (none for Home's, which can't change), and Preferences' pages. */
function windowItems(leaf: AreaLeaf | undefined): CommandItem[] {
	const workspaces = layout.workspaces
		.filter((ws) => ws.id !== layout.active)
		.map((ws): CommandItem => ({
			id: `workspace:${ws.id}`,
			label: workspaceName(ws),
			subtitle: t('Workspace'),
			icon: ws.home ? 'lucide:house' : (ws.icon ?? 'lucide:layout-dashboard'),
			group: t('Workspaces'),
			action: () => { layout.active = ws.id; }
		}));
	const area = leaf && inLayout(leaf.id) && !isHomeArea(leaf.id) ? leaf : undefined;
	const editors = area
		? EDITOR_LIST.filter((e) => e.type !== area.type).map((e): CommandItem => ({
				id: `editor:${e.type}`,
				label: e.label,
				subtitle: t('Editor Type'),
				icon: e.icon,
				group: t('Editor Types'),
				action: () => setAreaType(area.id, e.type)
			}))
		: [];
	const prefs = PREF_PAGES.map((p): CommandItem => ({
		id: `preferences:${p.id}`,
		label: p.label,
		subtitle: t('Preferences'),
		icon: p.icon,
		group: t('Preferences'),
		action: () => openPreferences(p.id)
	}));
	return [...canvasWindows(), ...canvasNotes(), ...workspaces, ...editors, ...prefs];
}

/** Picked: first in Recent, saved with the layout. */
function remember(id: string): void {
	layout.paletteRecent = [id, ...layout.paletteRecent.filter((r) => r !== id)].slice(0, RECENT);
}

/** What the palette offers for the area: its editor's menus, then the top bar's, then the
    window's; and of them, those picked last, newest first. An item's id is the same in every
    area of a type, so Recent finds it in another. */
export function paletteItems(area: string | null): { items: CommandItem[]; recent: CommandItem[] } {
	const leaf = findArea(area);
	const own = leaf ? leaves(areaContextItems(leaf.id), EDITORS[leaf.type].label, leaf.type) : [];
	const top = leaves(
		topMenus().map((m) => ({ id: m.id, label: m.label, disabled: m.disabled, children: m.items() })),
		t('Top Bar'),
		'top'
	);
	const items = [...own, ...top, ...windowItems(leaf)].map((it) => {
		const run = it.action;
		return { ...it, action: () => { remember(it.id); run(); } };
	});
	const by_id = new Map(items.map((it) => [it.id, it]));
	const recent = layout.paletteRecent.flatMap((id) => by_id.get(id) ?? []);
	return { items, recent };
}

/** An area by id, the pop-up window's too. */
const anyArea = (id: string | null): AreaLeaf | undefined => findArea(id) ?? (id && popup.area.id === id ? popup.area : undefined);

/** The top bar's menus' commands, `top:` ids. */
const topCommands = (): CommandItem[] => leaves(
	topMenus().map((m) => ({ id: m.id, label: m.label, disabled: m.disabled, children: m.items() })),
	t('Top Bar'),
	'top'
).map((it) => ({ ...it, subtitle: [t('Top Bar'), it.subtitle].filter(Boolean).join(' › ') }));

/** An area's header menus' commands, by its type's ids, without Area, which `areaCommands` gives. */
const ownCommands = (leaf: AreaLeaf): CommandItem[] => leaves(areaContextItems(leaf.id).filter((m) => m.id !== 'area'), EDITORS[leaf.type].label, leaf.type);

/** An area's options, by `area:` ids, the same for every area. */
const areaCommands = (id: string): CommandItem[] => leaves(areaMenu(id), t('Area'), 'area').map((it) => ({ ...it, subtitle: t('Area') }));

/** What the quick menu's wedges can hold (docs/editors/preferences/interface.md#pies), by the
    palette's ids, so the quick menu finds them as Recent does: for `global`, what every editor
    shares, the top bar's menus and an area's options (Area, by `area:` ids that any area's own
    give); for an editor type, its header menus too, read from an area of that type drawn now, if
    there is one (`own` says whether there was). */
export function quickOptions(scope: 'global' | EditorType): { items: CommandItem[]; own: boolean } {
	const shown = menuAreas().map(anyArea).filter((a) => !!a);
	const of_type = scope === 'global' ? undefined : shown.find((a) => a.type === scope);
	const own = of_type ? ownCommands(of_type) : [];
	return { items: [...own, ...topCommands(), ...sharedAreaCommands(shown)], own: !!of_type };
}

/** Whether an area of the type is drawn now with header menus, which `quickOptions` reads. */
export const hasOwnOptions = (type: EditorType): boolean => menuAreas().some((id) => anyArea(id)?.type === type);

/** The area options every area shares (`area:` ids): split, maximize, full screen and close, by
    their idle labels whichever areas are drawn (Preferences has no header menus, so there may be
    none), and the header's own from an area drawn now, if there is one. */
function sharedAreaCommands(shown: AreaLeaf[]): CommandItem[] {
	const any = shown.find((a) => inLayout(a.id)) ?? shown[0];
	const menu = [...(any ? headerItems(any) : []), ...layoutItems(null)];
	return leaves(menu, t('Area'), 'area').map((it) => ({ ...it, subtitle: t('Area'), disabled: false }));
}

/** What the quick menu opened over `area` (or none: the top bar, a canvas's plane) runs, by the
    same ids, each acting on that area: its header menus, the top bar's, its options and the
    window's own. */
export function quickCommands(area: string | null): CommandItem[] {
	const leaf = anyArea(area);
	return [...(leaf ? [...ownCommands(leaf), ...areaCommands(leaf.id)] : []), ...topCommands(), ...windowItems(leaf)];
}
