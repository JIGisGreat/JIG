/* Editing the area tree (../layout.svelte.ts): split, swap, close, maximize and resize areas, and
   change the editor one shows. Joining is in ./join.svelte.ts. */

import type { AreaLeaf, AreaSplit, AreaTree, CanvasWindow, EditorType, Workspace } from '../layout.svelte.ts';
import { rects } from './join.svelte.ts';
import { findArea, holders, inLayout, isHomeArea, locate, workspaceAreas } from './store.svelte.ts';
import { copyOf, nodes, replace, split } from './tree.svelte.ts';

/** Split an area in two. The new area shows the same editor with a copy of its state, as
    in Blender. `dir` is the direction the two areas sit in; `ratio` is the first part's
    share, and `newFirst` puts the new area in that part (a corner drag makes the new area
    on the corner's side). */
export function splitArea(id: string, dir: AreaSplit['dir'], ratio = 0.5, newFirst = false): void {
	const found = locate(id);
	if (!found || found.node.kind !== 'area' || found.ws.home) return;
	const leaf = found.node;
	const copy = copyOf(leaf);
	const kept = $state.snapshot(leaf) as AreaLeaf;
	found.ws.maximized = null;
	replace(found.holder, found.parent, leaf, newFirst ? split(dir, ratio, copy, kept) : split(dir, ratio, kept, copy));
}

/** Blender's Ctrl+drag from a corner: two areas trade places. */
export function swapAreas(a: string, b: string): void {
	if (!inLayout(a) || !inLayout(b)) return;
	const la = findArea(a);
	const lb = findArea(b);
	if (!la || !lb || la === lb || isHomeArea(a) || isHomeArea(b)) return;
	const sa = $state.snapshot(la) as AreaLeaf;
	const sb = $state.snapshot(lb) as AreaLeaf;
	Object.assign(la, sb);
	Object.assign(lb, sa);
}

/** Close an area; its neighbour takes the space (Blender's join). The last area of a
    workspace can't be closed. */
export function closeArea(id: string): void {
	const found = locate(id);
	if (!found?.parent) return;
	const { ws, holder, parent } = found;
	const keep = parent.a.id === id ? parent.b : parent.a;
	const grand = [...nodes(holder.root)].find((n) => n.node.id === parent.id)?.parent ?? null;
	ws.maximized = null;
	replace(holder, grand, parent, $state.snapshot(keep) as AreaTree);
}

export function canClose(id: string): boolean {
	return !!locate(id)?.parent;
}

/** The editor-type menu. Choosing another editor by hand forgets Back: the area is the user's
    again. */
export function setAreaType(id: string, type: EditorType): void {
	const leaf = findArea(id);
	if (!leaf || leaf.type === type || isHomeArea(id)) return;
	leaf.type = type;
	leaf.back = undefined;
}

/** The largest area of a workspace (its maximized one while there is one); on a canvas, by the
    windows' sizes too. */
export function largestArea(ws: Workspace): AreaLeaf | undefined {
	if (ws.maximized) {
		const max = workspaceAreas(ws).find((a) => a.id === ws.maximized);
		if (max) return max;
	}
	let best: { leaf: AreaLeaf; size: number } | undefined;
	for (const holder of holders(ws)) {
		const whole = 'w' in holder ? (holder as CanvasWindow).w * (holder as CanvasWindow).h : 1;
		for (const { leaf, rect } of rects(holder.root)) {
			const size = (rect.x1 - rect.x0) * (rect.y1 - rect.y0) * whole;
			if (!best || size > best.size) best = { leaf, size };
		}
	}
	return best?.leaf;
}

/** Blender's Ctrl+Space: show the area alone, or put the layout back. */
export function toggleMaximized(id: string): void {
	const found = locate(id);
	if (!found || found.node.kind !== 'area' || found.ws.home) return;
	found.ws.maximized = found.ws.maximized === id ? null : id;
}

export function resizeSplit(id: string, ratio: number): void {
	const found = locate(id);
	if (found?.node.kind === 'split') found.node.ratio = Math.min(0.95, Math.max(0.05, ratio));
}
