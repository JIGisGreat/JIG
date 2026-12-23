/* A canvas's right-click menus (docs/editors/window/canvases.md): the empty plane's (Add,
   Select, framing, and deleting the annotations), a window's title bar's, and a note's, a text's, a picture's or a frame's. Each acts on everything
   selected of its kind, and Align, Order and the frame commands on everything selected
   (./align.svelte.ts, ./order.svelte.ts, ./frames.svelte.ts). */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { Canvas, CanvasNote, Workspace } from '../layout.svelte.ts';
import { imageItems } from '#lib/graph/images.svelte.ts';
import { deleteLabel, deleteNotes, isText, NOTE_COLOURS, noteColour, noteColourName, setNoteColour, TEXT_COLOURS } from './notes.svelte.ts';
import { setTextSize, TEXT_SIZE, TEXT_SIZES } from './text.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

export function planeMenu(o: { add: MenuButtonItem[]; select: MenuButtonItem[]; clear?: () => void; fit: () => void; actual: () => void; zoomIn: () => void; zoomOut: () => void }): MenuButtonItem[] {
	return [
		{ id: 'add', label: t('Add'), icon: 'lucide:plus', keys: t('Shift+A', null, 'key'), children: o.add },
		{ id: 'select', label: t('Select'), icon: 'lucide:mouse-pointer-2', children: o.select },
		{ id: 'fit', separator: true, label: t('Zoom to Fit'), icon: 'lucide:scan', keys: t('Shift+1', null, 'key'), onclick: o.fit },
		{ id: 'actual', label: t('Zoom to 100%'), icon: 'lucide:square', keys: t('Shift+0', null, 'key'), onclick: o.actual },
		{ id: 'in', label: t('Zoom In'), icon: 'lucide:zoom-in', separator: true, onclick: o.zoomIn },
		{ id: 'out', label: t('Zoom Out'), icon: 'lucide:zoom-out', onclick: o.zoomOut },
		...(o.clear ? [{ id: 'clear', separator: true, label: t('Delete Annotations'), icon: 'lucide:eraser', onclick: o.clear }] : [])
	];
}

/** What Align and Order act on: every window, note, text and picture selected. */
export function stacked(canvas: Canvas, selected: string[]): string[] {
	const here = new Set([...canvas.windows, ...(canvas.notes ?? [])].map((x) => x.id));
	return selected.filter((id) => here.has(id));
}

/** A window's bar: `ids` the windows it acts on, the one clicked alone while one is maximized. */
export function windowMenu(ids: string[], o: { maximized: boolean; rename: () => void; maximize: () => void; close: () => void; align?: MenuButtonItem; order?: MenuButtonItem; frames?: MenuButtonItem[] }): MenuButtonItem[] {
	const several = ids.length > 1;
	return [
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', disabled: several, onclick: o.rename },
		{ id: 'maximize', label: o.maximized ? t('Back') : t('Maximize'), icon: o.maximized ? 'lucide:arrow-left' : 'lucide:maximize-2', disabled: several, onclick: o.maximize },
		...(o.align ? [o.align] : []),
		...(o.order ? [o.order] : []),
		...(o.frames ?? []),
		{
			id: 'close', separator: true, icon: 'lucide:x', onclick: o.close,
			label: several ? t('Close {n} Windows', { n: ids.length }) : t('Close Window')
		}
	];
}

/** A note or a text, `note` the one clicked: write in it, its colour (every selected one's), a
    text's size, Align and Order, or delete them. */
export function noteMenu(ws: Workspace, ids: string[], note: CanvasNote, o: { edit: () => void; align: MenuButtonItem; order: MenuButtonItem; frames: MenuButtonItem[]; deleted: () => void }): MenuButtonItem[] {
	const several = ids.length > 1;
	const text = isText(note);
	const colours: readonly string[] = text ? TEXT_COLOURS : NOTE_COLOURS;
	const now = note.colour ?? colours[0];
	const size = note.size ?? TEXT_SIZE;
	return [
		{ id: 'edit', label: t('Edit Text'), icon: 'lucide:pencil', disabled: several, onclick: o.edit },
		{
			id: 'colour', label: t('Colour'), icon: 'lucide:palette',
			children: colours.map((c) => ({
				id: c, label: noteColourName(c), swatch: noteColour({ colour: c, kind: note.kind }), checked: !several && c === now,
				onclick: () => setNoteColour(ws, ids, c)
			}))
		},
		...(text ? [{
			id: 'size', label: t('Size'), icon: 'lucide:a-large-small',
			children: TEXT_SIZES().map((s) => ({ id: `size-${s.size}`, label: s.label, checked: !several && s.size === size, onclick: () => setTextSize(ws, ids, s.size) }))
		}] : []),
		o.align,
		o.order,
		...o.frames,
		{
			id: 'delete', separator: true, icon: 'lucide:trash-2', keys: t('Delete', null, 'key'),
			label: deleteLabel(ws, ids),
			onclick: () => {
				deleteNotes(ws, ids);
				o.deleted();
			}
		}
	];
}

/** A frame, `note` the one clicked: rename it, its colour (every selected one's), Align, Join in
    New Frame and Remove from Frame, or delete them, leaving what's in them. A frame's place in the stack is its size's,
    so it has no Order. */
export function frameMenu(ws: Workspace, ids: string[], note: CanvasNote, o: { rename: () => void; align: MenuButtonItem; frames: MenuButtonItem[]; deleted: () => void }): MenuButtonItem[] {
	const several = ids.length > 1;
	const now = note.colour ?? TEXT_COLOURS[0];
	return [
		{ id: 'rename', label: t('Rename'), icon: 'lucide:pencil', disabled: several, onclick: o.rename },
		{
			id: 'colour', label: t('Colour'), icon: 'lucide:palette',
			children: TEXT_COLOURS.map((c) => ({
				id: c, label: noteColourName(c), swatch: noteColour({ colour: c, kind: 'frame' }), checked: !several && c === now,
				onclick: () => setNoteColour(ws, ids, c)
			}))
		},
		o.align,
		...o.frames,
		{
			id: 'delete', separator: true, icon: 'lucide:trash-2', keys: t('Delete', null, 'key'),
			label: deleteLabel(ws, ids),
			onclick: () => {
				deleteNotes(ws, ids);
				o.deleted();
			}
		}
	];
}

/** A picture, `note` the one clicked: its image's own items (View Full Size, Copy Reference, Save
    As…), Align and Order, and Delete for every selected one. */
export function pictureMenu(ws: Workspace, ids: string[], note: CanvasNote, o: { align: MenuButtonItem; order: MenuButtonItem; frames: MenuButtonItem[]; deleted: () => void }): MenuButtonItem[] {
	const several = ids.length > 1;
	const image = note.image && !several ? imageItems(note.image).filter((i) => i.id !== 'keep') : [];
	return [
		...image,
		{ ...o.align, separator: image.length > 0 },
		o.order,
		...o.frames,
		{
			id: 'delete', separator: true, icon: 'lucide:trash-2', keys: t('Delete', null, 'key'),
			label: deleteLabel(ws, ids),
			onclick: () => {
				deleteNotes(ws, ids);
				o.deleted();
			}
		}
	];
}
