/* A canvas's Add menu (docs/editors/window/canvases.md), on the empty plane's right-click
   and Shift+A, as Blender's Add menu is: a note or a text, an image, a frame, a window of one editor, of a tiled workspace's
   layout (an open one or a saved one, as + offers them), or a widget. Centred where the pointer
   was. Its toolbar lists the same as sections (`addSections`), each entry also dragged onto the
   plane (`addDrop`). */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { AreaTree, Canvas, CanvasWindow } from '../layout.svelte.ts';
import { layout, templates } from '../layout.svelte.ts';
import { shippedName } from '../layout/shipped-names.ts';
import { EDITOR_LIST } from '../editors.ts';
import { addLayoutWindow, addWidgetWindow, addWindow } from './windows.svelte.ts';
import { createLayout, isWidget, showLayout, layouts } from '#lib/editors/layout/layouts.svelte.ts';
import type { Point } from './view.ts';
import type { AddSection } from '../AddList.svelte';
import { t, tip } from '#lib/i18n/i18n.svelte.ts';

/** An Add entry dragged from the toolbar: its section and id, as JSON. */
export const CANVAS_ADD_DRAG_TYPE = 'application/x-jig-canvas-add';

/** The items, for a point of the plane, asked for when one is picked (so a list kept open, as the
    toolbar's, isn't remade as the view moves); `added` is told of the window made, `note`
    makes a note there, or a text, `image` picks a picture to place there, and `frame` makes a
    frame round what's selected, else there. */
export function addMenu(canvas: Canvas, at: () => Point, added: (win: CanvasWindow) => void, note: (text?: boolean) => void, image: () => void, frame: () => void): MenuButtonItem[] {
	const tiled = layout.workspaces.filter((w): w is typeof w & { root: AreaTree } => !w.home && !w.canvas && !!w.root);
	const shipped = templates.list.filter((tpl): tpl is typeof tpl & { root: AreaTree } => !!tpl.root);
	const workspaces: MenuButtonItem[] = [
		...tiled.map((w) => ({ id: w.id, label: w.name, icon: w.icon ?? 'lucide:layout-dashboard', keywords: t('layout window'), onclick: () => added(addLayoutWindow(canvas, w, at())) })),
		...shipped.map((tpl, i) => ({
			id: `tpl-${tpl.id}`, label: shippedName(tpl.name),
			icon: tpl.icon || 'lucide:layout-dashboard',
			separator: i === 0 && tiled.length > 0, keywords: t('layout window template'),
			onclick: () => added(addLayoutWindow(canvas, { name: shippedName(tpl.name), root: tpl.root }, at()))
		}))
	];
	const widget = async () => {
		const made = await createLayout();
		if (!made) return;
		added(addWidgetWindow(canvas, made, at()));
		void showLayout(made.key, true);
	};
	const placed: MenuButtonItem[] = [
		{ id: 'new', label: t('New Widget'), icon: 'lucide:plus', keywords: t('window make'), description: tip('Make one, place it here and build it in the Layout Editor'), onclick: () => void widget() },
		...layouts.list.filter(isWidget).map((w, i) => ({
			id: w.id, label: w.name, icon: w.icon || 'lucide:app-window', separator: i === 0, keywords: t('widget window'),
			onclick: () => added(addWidgetWindow(canvas, w, at()))
		}))
	];
	return [
		{ id: 'note', label: t('Note'), icon: 'lucide:sticky-note', keywords: t('sticky memo'), keys: t('Shift+N', null, 'key'), onclick: () => note() },
		{ id: 'text', label: t('Text'), icon: 'lucide:type', keywords: t('label heading words'), keys: t('Shift+T', null, 'key'), onclick: () => note(true) },
		{ id: 'image', label: t('Image…'), icon: 'lucide:image', keywords: t('picture photo'), description: tip('Pick a picture from the files or the image resources and place it here'), onclick: image },
		{ id: 'frame', label: t('Frame'), icon: 'lucide:frame', keywords: t('group box bookmark'), keys: t('Ctrl+J', null, 'key'), description: tip("A named box that keeps what's selected in it, or an empty one here, to go to from View › Go to Frame"), onclick: frame },
		{
			id: 'editor', separator: true, label: t('Editor'), icon: 'lucide:app-window',
			children: EDITOR_LIST.map((ed) => ({ id: ed.type, label: ed.label, icon: ed.icon, keywords: t('window'), onclick: () => added(addWindow(canvas, ed.type, at())) }))
		},
		{ id: 'workspace', label: t('Workspace'), icon: 'lucide:layout-dashboard', disabled: !workspaces.length, children: workspaces },
		{ id: 'widget', label: t('Widget'), icon: 'lucide:app-window-mac', children: placed }
	];
}

/** The toolbar's sections: the items without submenus (Note, Text) first, then one per submenu,
    each folded by its id. Disabled ones are left out. */
export function addSections(items: MenuButtonItem[]): AddSection[] {
	const all = items.filter((i) => !i.disabled);
	return [
		{ key: 'add', title: t('Add'), entries: all.filter((i) => !i.children) },
		...all.filter((i) => i.children).map((i) => ({ key: i.id, title: i.label, entries: i.children!.filter((c) => !c.disabled) }))
	];
}

/** The item of a section, as `addSections` has it. */
function addedItem(items: MenuButtonItem[], section: string, id: string): MenuButtonItem | undefined {
	const list = section === 'add' ? items.filter((i) => !i.children) : items.find((i) => i.id === section && i.children)?.children;
	const item = list?.find((i) => i.id === id);
	return item && !item.disabled ? item : undefined;
}

interface DropHost {
	/** Whether the event is over the empty plane, not a window. */
	onPlane: (target: EventTarget | null) => boolean;
	/** The Add menu for where the event is. */
	items:   (e: DragEvent) => MenuButtonItem[];
}

/** An entry dragged from the toolbar onto the empty plane, added where it's let go. */
export function addDrop(host: DropHost) {
	const over = (e: DragEvent) => {
		if (!e.dataTransfer?.types.includes(CANVAS_ADD_DRAG_TYPE) || !host.onPlane(e.target)) return;
		e.preventDefault();
		e.dataTransfer.dropEffect = 'copy';
	};
	const drop = (e: DragEvent) => {
		const data = e.dataTransfer?.getData(CANVAS_ADD_DRAG_TYPE);
		if (!data || !host.onPlane(e.target)) return;
		e.preventDefault();
		let picked: unknown;
		try { picked = JSON.parse(data); } catch { return; }
		if (!Array.isArray(picked) || picked.length !== 2) return;
		addedItem(host.items(e), String(picked[0]), String(picked[1]))?.onclick?.();
	};
	return { over, drop };
}
