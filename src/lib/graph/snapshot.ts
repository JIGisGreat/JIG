/* Generate Preview (docs/library/assets.md#previews): a group drawn small as an asset's preview
   picture, as Blender's Generate Preview renders one. The nodes as boxes with their header
   colours, frames behind them, and the links as the canvas curves them, in the theme's colours;
   no text, which wouldn't read at a tile's size. Drawn from the editor's nodes and their
   measured sizes (a group never shown is placed from its document, at the usual width). */

import type { GraphEditor } from './editor.svelte.ts';
import { defaultColour } from './icons.ts';
import type { GraphNode } from './convert.svelte.ts';
import { nodeDef, socketId } from './registry.svelte.ts';

/** The picture's side, in pixels; the engine keeps previews at this size. */
const SIDE = 512;
/** Space kept around the drawing, a share of the side. */
const MARGIN = 0.06;
const LAYOUT = new Set(['reroute', 'frame']);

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

/** The root font size, which the canvas's rem sizes (rows, widths) are in. */
const rem = () => parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;

interface Box { x: number; y: number; w: number; h: number }

function boxOf(n: GraphNode, width: number, row: number, rows: number): Box {
	const w = n.measured?.width ?? n.width ?? (n.data.ui.width ?? width);
	const h = n.measured?.height ?? n.height ?? n.data.ui.height ?? row * (rows + 1);
	return { x: n.position.x, y: n.position.y, w, h };
}

/** The group the editor shows, drawn as a preview: a PNG, or null when it has no nodes. */
export async function snapshotGroup(ed: GraphEditor): Promise<Blob | null> {
	const nodes = ed.nodes.filter((n) => !n.hidden);
	if (!nodes.length) return null;
	const row = 1.5 * rem() * ed.doc.scale;
	const width = 11 * rem() * ed.doc.scale;
	const css = resolver();
	try {
		const boxes = new Map<string, Box>();
		const sockets = new Map<string, { inputs: string[]; outputs: string[] }>();
		for (const n of nodes) {
			const s = ed.socketsOf(n);
			sockets.set(n.id, { inputs: s.inputs.map((x) => x.id), outputs: s.outputs.map((x) => x.id) });
			boxes.set(n.id, boxOf(n, width, row, s.inputs.length + s.outputs.length));
		}
		const all = [...boxes.values()];
		const left = Math.min(...all.map((b) => b.x));
		const top = Math.min(...all.map((b) => b.y));
		const right = Math.max(...all.map((b) => b.x + b.w));
		const bottom = Math.max(...all.map((b) => b.y + b.h));
		const fit = (SIDE * (1 - 2 * MARGIN)) / Math.max(right - left, bottom - top, 1);
		const ox = (SIDE - (right - left) * fit) / 2 - left * fit;
		const oy = (SIDE - (bottom - top) * fit) / 2 - top * fit;

		const canvas = document.createElement('canvas');
		canvas.width = canvas.height = SIDE;
		const g = canvas.getContext('2d');
		if (!g) return null;
		g.fillStyle = css.colour('var(--colour-bg-base)');
		g.fillRect(0, 0, SIDE, SIDE);
		g.setTransform(fit, 0, 0, fit, ox, oy);
		const radius = 0.375 * rem() * ed.doc.scale;

		// Frames first, behind everything, in their own colour.
		for (const n of nodes) {
			if (ed.kindOf(n) !== 'frame') continue;
			const b = boxes.get(n.id)!;
			g.globalAlpha = 0.25;
			g.fillStyle = css.colour(n.data.ui.colour || 'var(--colour-text-tertiary)');
			g.beginPath();
			g.roundRect(b.x, b.y, b.w, b.h, radius);
			g.fill();
			g.globalAlpha = 1;
		}

		// Where a socket sits: Blender's order, outputs on the rows under the header, then inputs.
		const at = (id: string, handle: string, out: boolean): [number, number] | null => {
			const b = boxes.get(id);
			const s = sockets.get(id);
			if (!b || !s) return null;
			if (ed.kindOf(ed.node(id)!) === 'reroute') return [b.x + b.w / 2, b.y + b.h / 2];
			const sid = socketId(handle);
			const index = out ? s.outputs.indexOf(sid) : s.outputs.length + s.inputs.indexOf(sid);
			const y = b.y + row * (Math.max(index, 0) + 1.5);
			return [out ? b.x + b.w : b.x, Math.min(y, b.y + b.h - row / 2)];
		};
		g.lineWidth = Math.max(2 / fit, 0.12 * rem());
		for (const e of ed.edges) {
			const from = at(e.source, e.sourceHandle ?? '', true);
			const to = at(e.target, e.targetHandle ?? '', false);
			if (!from || !to) continue;
			const type = ed.socketOf(ed.node(e.source), e.sourceHandle)?.type;
			g.strokeStyle = css.colour(type?.colour || 'var(--colour-text-secondary)');
			const bend = Math.max(Math.abs(to[0] - from[0]) / 2, row);
			g.beginPath();
			g.moveTo(from[0], from[1]);
			g.bezierCurveTo(from[0] + bend, from[1], to[0] - bend, to[1], to[0], to[1]);
			g.stroke();
		}

		const body = css.colour('var(--ne-node-bg)');
		const border = css.colour('var(--ne-node-border)');
		for (const n of nodes) {
			const kind = ed.kindOf(n);
			if (kind === 'frame') continue;
			const b = boxes.get(n.id)!;
			if (kind && LAYOUT.has(kind)) {
				g.fillStyle = border;
				g.beginPath();
				g.arc(b.x + b.w / 2, b.y + b.h / 2, Math.max(b.w, b.h) / 2, 0, Math.PI * 2);
				g.fill();
				continue;
			}
			g.fillStyle = body;
			g.strokeStyle = border;
			g.lineWidth = Math.max(1 / fit, 0.06 * rem());
			g.beginPath();
			g.roundRect(b.x, b.y, b.w, b.h, radius);
			g.fill();
			g.stroke();
			g.fillStyle = css.colour(n.data.ui.colour || defaultColour(nodeDef(n.data.type)));
			g.beginPath();
			g.roundRect(b.x, b.y, b.w, Math.min(row, b.h), [radius, radius, 0, 0]);
			g.fill();
		}
		return await new Promise<Blob | null>((done) => canvas.toBlob(done, 'image/png'));
	} finally {
		css.done();
	}
}
