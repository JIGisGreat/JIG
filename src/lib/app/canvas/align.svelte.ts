/* Align and distribute on a canvas (docs/editors/window/canvas-items.md#align-and-distribute): the
   selected windows, notes, texts and pictures lined up or spaced evenly (./align.ts), each one undo
   step, windows' places too, as Order's are (2ab6). A frame moved takes what's in it (./frames.ts).
   The step keeps each one's place before and after, and finds the canvas again by its workspace's
   id. */

import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
import type { Canvas, Workspace } from '../layout.svelte.ts';
import { layout } from '../layout/store.svelte.ts';
import { history } from '../undo.svelte.ts';
import { aligned, type Align } from './align.ts';
import { withContents } from './frames.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

type Places = Map<string, { x: number; y: number }>;

const itemsOf = (canvas: Canvas) => [...canvas.windows, ...(canvas.notes ?? [])];

/** Put each one named back at its place. */
function put(canvas: Canvas | undefined, places: Places) {
	for (const item of canvas ? itemsOf(canvas) : []) {
		const p = places.get(item.id);
		if (p) [item.x, item.y] = [p.x, p.y];
	}
}

/** Line up or space what's selected, as one undo step. */
export function setAlign(ws: Workspace, ids: string[], how: Align): void {
	const canvas = ws.canvas;
	if (!canvas) return;
	const items = itemsOf(canvas).filter((x) => ids.includes(x.id));
	const after = aligned(items, how);
	const all = itemsOf(canvas);
	const before: Places = new Map(all.filter((x) => after.has(x.id)).map((x) => [x.id, { x: x.x, y: x.y }]));
	// What's in a frame moved goes with it, unless it's lined up itself.
	const frames = (canvas.notes ?? []).filter((n) => n.kind === 'frame');
	for (const f of frames.filter((f) => after.has(f.id))) {
		const [dx, dy] = [after.get(f.id)!.x - f.x, after.get(f.id)!.y - f.y];
		const inside = withContents([f.id], all, frames);
		for (const x of all) {
			if (!inside.has(x.id) || after.has(x.id)) continue;
			before.set(x.id, { x: x.x, y: x.y });
			after.set(x.id, { x: x.x + dx, y: x.y + dy });
		}
	}
	if ([...after].every(([id, p]) => before.get(id)!.x === p.x && before.get(id)!.y === p.y)) return;
	put(canvas, after);
	const find = () => layout.workspaces.find((w) => w.id === ws.id);
	history.push({ name: ALIGN_NAMES[how](), undo: () => put(find()?.canvas, before), redo: () => put(find()?.canvas, after), where: () => find()?.name });
}

export const ALIGN_NAMES: Record<Align, () => string> = {
	left: () => t('Align Left'),
	centre: () => t('Align Centre'),
	right: () => t('Align Right'),
	top: () => t('Align Top'),
	middle: () => t('Align Middle'),
	bottom: () => t('Align Bottom'),
	across: () => t('Distribute Horizontally'),
	down: () => t('Distribute Vertically')
};

/** The right-click's Align, for every window, note, text and picture selected: two or more to
    line up, three to space. */
export const alignItem = (ws: Workspace, ids: string[]): MenuButtonItem => alignMenu(ids.length, 2, (how) => setAlign(ws, ids, how));

/** Align's menu for `n` selected, lining up `least` or more and spacing three, each choice
    given to `run`: a canvas's, and a fixed-size page's, whose one component lines up with the
    page (editors/layout/place-edits.ts). */
export function alignMenu(n: number, least: number, run: (how: Align) => void): MenuButtonItem {
	const item = (how: Align, icon: string, separator = false): MenuButtonItem => ({
		id: how, label: ALIGN_NAMES[how](), icon, separator,
		disabled: n < (how === 'across' || how === 'down' ? 3 : least),
		onclick: () => run(how)
	});
	return {
		id: 'align', label: t('Align'), icon: 'lucide:align-center-vertical', disabled: n < least,
		children: [
			item('left', 'lucide:align-start-vertical'),
			item('centre', 'lucide:align-center-vertical'),
			item('right', 'lucide:align-end-vertical'),
			item('top', 'lucide:align-start-horizontal', true),
			item('middle', 'lucide:align-center-horizontal'),
			item('bottom', 'lucide:align-end-horizontal'),
			item('across', 'lucide:align-horizontal-space-around', true),
			item('down', 'lucide:align-vertical-space-around')
		]
	};
}
