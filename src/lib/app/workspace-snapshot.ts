/* Generate Preview for a saved workspace (docs/library/assets.md#previews), drawn from its layout
   as a workflow's is from its nodes (`graph/snapshot.ts`): a tiled one's area tree as boxes, or a
   canvas's windows (each its own tree) and notes placed as they are, each area in its editor's
   colour with its icon, in the theme's colours; no text, which wouldn't read at a tile's size. */

import { iconDocument } from '#lib/components/Icon.svelte';
import { editorColour } from './editor-groups.ts';
import { EDITORS } from './editors.ts';
import type { AreaTree, Canvas, CanvasNote } from './layout.svelte.ts';
import type { WorkspaceTemplate } from './layout.svelte.ts';
import { isFrame, isPicture, isText, noteColour } from './canvas/notes.svelte.ts';

/** The picture's side, in pixels; the engine keeps previews at this size. */
const SIDE = 512;
/** Space kept around the drawing, a share of the side. */
const MARGIN = 0.06;
/** A tiled workspace is drawn as a window is wide: 16 by 10. */
const ASPECT = 10 / 16;

interface Box { x: number; y: number; w: number; h: number }

/** Any CSS colour, a token included, as the browser resolves it. */
function resolver(): { colour: (css: string) => string; done: () => void } {
	const probe = document.createElement('div');
	probe.style.display = 'none';
	document.body.append(probe);
	return {
		colour: (css) => {
			probe.style.color = '';
			probe.style.color = css;
			return getComputedStyle(probe).color;
		},
		done: () => probe.remove()
	};
}

/** An area tree's leaves in a box, each with its editor type: walked with a stack. */
function leaves(root: AreaTree, box: Box): { type: string; box: Box }[] {
	const out: { type: string; box: Box }[] = [];
	const stack: [AreaTree, Box][] = [[root, box]];
	while (stack.length) {
		const [node, b] = stack.pop()!;
		if (node.kind === 'area') {
			out.push({ type: node.type, box: b });
			continue;
		}
		const r = Math.min(Math.max(node.ratio, 0), 1);
		if (node.dir === 'row') {
			stack.push([node.a, { ...b, w: b.w * r }], [node.b, { ...b, x: b.x + b.w * r, w: b.w * (1 - r) }]);
		} else {
			stack.push([node.a, { ...b, h: b.h * r }], [node.b, { ...b, y: b.y + b.h * r, h: b.h * (1 - r) }]);
		}
	}
	return out;
}

/** Each icon as a picture to draw, loaded once per colour. */
async function pictures(names: string[], colour: string): Promise<Map<string, HTMLImageElement>> {
	const out = new Map<string, HTMLImageElement>();
	await Promise.all([...new Set(names)].map(async (name) => {
		const svg = iconDocument(name, colour);
		if (!svg) return;
		const img = new Image();
		img.src = `data:image/svg+xml,${encodeURIComponent(svg)}`;
		try {
			await img.decode();
			out.set(name, img);
		} catch {
			/* drawn without it */
		}
	}));
	return out;
}

const iconOf = (type: string): string => EDITORS[type as keyof typeof EDITORS]?.icon ?? 'lucide:square';

/** Where a canvas's windows and notes are, the plane's bounds round them. */
function canvasBounds(canvas: Canvas): Box | null {
	const all: Box[] = [...canvas.windows, ...(canvas.notes ?? [])];
	if (!all.length) return null;
	const left = Math.min(...all.map((b) => b.x));
	const top = Math.min(...all.map((b) => b.y));
	return { x: left, y: top, w: Math.max(...all.map((b) => b.x + b.w)) - left, h: Math.max(...all.map((b) => b.y + b.h)) - top };
}

/** A saved workspace, or a template, drawn as a preview: a PNG. A canvas with nothing on it is
    its empty plane. */
export async function snapshotWorkspace(ws: WorkspaceTemplate): Promise<Blob | null> {
	const css = resolver();
	try {
		const canvas = document.createElement('canvas');
		canvas.width = canvas.height = SIDE;
		const g = canvas.getContext('2d');
		if (!g) return null;
		g.fillStyle = css.colour('var(--colour-bg-base)');
		g.fillRect(0, 0, SIDE, SIDE);
		const inner = SIDE * (1 - 2 * MARGIN);

		// What's drawn, in the plane's units, and how it's fitted into the picture.
		const areas: { type: string; box: Box }[] = [];
		const windows: Box[] = [];
		let notes: CanvasNote[] = [];
		let fit = 1;
		if (ws.canvas) {
			const bounds = canvasBounds(ws.canvas);
			if (bounds) {
				fit = inner / Math.max(bounds.w, bounds.h, 1);
				const ox = (SIDE - bounds.w * fit) / 2 - bounds.x * fit;
				const oy = (SIDE - bounds.h * fit) / 2 - bounds.y * fit;
				const place = (b: Box): Box => ({ x: ox + b.x * fit, y: oy + b.y * fit, w: b.w * fit, h: b.h * fit });
				notes = (ws.canvas.notes ?? []).map((n) => ({ ...n, ...place(n) }));
				for (const w of ws.canvas.windows) {
					const at = place(w);
					windows.push(at);
					areas.push(...leaves(w.root, at));
				}
			}
		} else if (ws.root) {
			const h = inner * ASPECT;
			areas.push(...leaves(ws.root, { x: (SIDE - inner) / 2, y: (SIDE - h) / 2, w: inner, h }));
		}

		const border = css.colour('var(--colour-border-default)');
		const radius = Math.max(2, Math.min(8, 6 * fit));

		// Frames first, behind everything, then the notes, texts and pictures.
		for (const n of notes.filter(isFrame)) {
			g.globalAlpha = 0.2;
			g.fillStyle = css.colour(noteColour(n));
			g.beginPath();
			g.roundRect(n.x, n.y, n.w, n.h, radius);
			g.fill();
			g.globalAlpha = 1;
		}
		for (const n of notes) {
			if (isFrame(n)) continue;
			g.fillStyle = isPicture(n) ? border : css.colour(noteColour(n));
			if (isText(n)) {
				// A text as a line of its colour, as a word too small to read is.
				const line = Math.max(2, Math.min(n.h, 24 * fit) * 0.5);
				g.fillRect(n.x, n.y + (n.h - line) / 2, n.w, line);
				continue;
			}
			g.beginPath();
			g.roundRect(n.x, n.y, n.w, n.h, radius / 2);
			g.fill();
		}

		// Each window's ground, then its areas, a gap between them as the window has.
		const surface = css.colour('var(--colour-bg-surface)');
		for (const w of windows) {
			g.fillStyle = surface;
			g.strokeStyle = border;
			g.lineWidth = 1;
			g.beginPath();
			g.roundRect(w.x, w.y, w.w, w.h, radius);
			g.fill();
			g.stroke();
		}
		const ink = css.colour('var(--primitive-neutral-50)');
		const icons = await pictures(areas.map((a) => iconOf(a.type)), ink);
		for (const { type, box } of areas) {
			const gap = Math.min(4, box.w / 8, box.h / 8);
			const b = { x: box.x + gap / 2, y: box.y + gap / 2, w: box.w - gap, h: box.h - gap };
			if (b.w <= 0 || b.h <= 0) continue;
			g.fillStyle = css.colour(editorColour(type as keyof typeof EDITORS));
			g.beginPath();
			g.roundRect(b.x, b.y, b.w, b.h, Math.min(radius, b.w / 4, b.h / 4));
			g.fill();
			const icon = icons.get(iconOf(type));
			const size = Math.min(b.w, b.h) * 0.45;
			if (icon && size >= 6) g.drawImage(icon, b.x + (b.w - size) / 2, b.y + (b.h - size) / 2, size, size);
		}
		return await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/png'));
	} finally {
		css.done();
	}
}
