/* Pictures on a canvas (docs/editors/window/canvas-items.md#pictures-on-a-canvas), Miro's images: a
   note showing an image resource. A picture dropped from this computer or the File Browser, or
   pasted, is imported as the Resource Manager imports one
   (docs/graph/images/image-values.md#images-as-resources), and one dragged from the Resource
   Manager is placed as it is. Each is placed at its size, smaller if that's more than most of the
   view, and its corners scale it, keeping its shape. Placing them and importing those new to the
   resources is one undo step. */

import type { CanvasNote, Workspace } from '../layout.svelte.ts';
import { uid } from '../layout/tree.svelte.ts';
import { history } from '../undo.svelte.ts';
import { noteStep, notesNow } from './notes.svelte.ts';
import { toFront } from './order.svelte.ts';
import type { Edge } from './ResizeEdges.svelte';
import type { Point } from './view.ts';
import { imageResources, importImage, loadImages, uploadImage, type ImageResource } from '#lib/editors/assets/images.svelte.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

/** A picture's corners scale it; it has no sides, so it keeps its shape. */
export const PICTURE_EDGES: Edge[] = ['ne', 'nw', 'se', 'sw'];

/** The least a picture's shorter side is scaled to. */
const PICTURE_MIN = 24;

/** The gap between pictures placed together, in a row. */
const GAP = 24;

/** What's placed: a picture from this computer, a file's path, or an image resource's key. */
export type PictureSource = File | string;

/** The image resource a source is, imported if it isn't one: null if it couldn't be. */
async function keep(source: PictureSource): Promise<ImageResource | null> {
	if (typeof source !== 'string') return uploadImage(source, null, true);
	if (source.startsWith('image:')) {
		if (!imageResources.loaded) await loadImages();
		return imageResources.list.find((i) => i.key === source) ?? null;
	}
	return importImage(source, null, '', true);
}

/** Place pictures centred on `at` in a row, each no larger than `room` (most of the view, in
    the plane's units). The ids of those placed. */
export async function addPictures(ws: Workspace, at: Point, room: { w: number; h: number }, sources: PictureSource[]): Promise<string[]> {
	const ids: string[] = [];
	const name = sources.length > 1 ? t('Add Pictures') : t('Add Picture');
	await history.together(name, async () => {
		// Taken now: the imports and the step below wait, and push their steps here.
		const into = history.into;
		const kept = (await Promise.all(sources.map(keep))).filter((r): r is ImageResource => !!r);
		const canvas = ws.canvas;
		if (!canvas || !kept.length) return;
		const before = notesNow(canvas);
		const sizes = kept.map((r) => {
			const w = r.width || 256;
			const h = r.height || 256;
			const s = Math.min(1, room.w / w, room.h / h);
			return { w: Math.max(1, Math.round(w * s)), h: Math.max(1, Math.round(h * s)) };
		});
		let x = at.x - (sizes.reduce((sum, s) => sum + s.w, 0) + GAP * (sizes.length - 1)) / 2;
		canvas.notes ??= [];
		kept.forEach((r, i) => {
			const { w, h } = sizes[i];
			const note: CanvasNote = { id: uid('cn'), kind: 'picture', image: r.key, x: Math.round(x), y: Math.round(at.y - h / 2), w, h, text: '' };
			canvas.notes!.push(note);
			toFront(canvas, note.id);
			ids.push(note.id);
			x += w + GAP;
		});
		noteStep(ws, name, before, into);
	});
	return ids;
}

/** A picture resized from `from` by a drag of `dx`, `dy` at a corner: scaled, keeping its shape,
    the opposite corner staying put. */
export function scalePicture(n: CanvasNote, from: { x: number; y: number; w: number; h: number }, edge: Edge, dx: number, dy: number): void {
	const right = edge.includes('e');
	const top = edge.includes('n');
	const sx = (from.w + (right ? dx : -dx)) / from.w;
	const sy = (from.h + (top ? -dy : dy)) / from.h;
	const s = Math.max(PICTURE_MIN / Math.min(from.w, from.h), Math.max(sx, sy));
	const w = from.w * s;
	const h = from.h * s;
	n.w = Math.round(w);
	n.h = Math.round(h);
	n.x = Math.round(right ? from.x : from.x + from.w - w);
	n.y = Math.round(top ? from.y + from.h - h : from.y);
}
