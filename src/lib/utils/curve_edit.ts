/* Editing a curve as Blender's curve widget does (docs/graph/nodes/input-widgets.md#curves): points
   kept in order of X with the selection following them, added on the curve, removed but for the
   ends, doubles dropped after a drag, and the view zoomed and panned within the clipping. Without
   state: `CurveMapping.svelte` and `CurveGraph.svelte` hold it. */

import { evaluate, type Clip, type CurvePoint, type Table } from './curve_map.ts';

/** What the widget shows of the curve's plane: Blender's `curr`. */
export interface View { min_x: number; min_y: number; max_x: number; max_y: number }

export interface Edited { points: CurvePoint[]; selected: Set<number> }

/** Points sorted by X, the selection kept on the same points. */
export function sorted(points: CurvePoint[], selected: Set<number>): Edited {
    const order = points.map((p, i) => ({ p, i })).sort((a, b) => a.p.x - b.p.x);
    return {
        points:   order.map((o) => o.p),
        selected: new Set(order.flatMap((o, j) => (selected.has(o.i) ? [j] : []))),
    };
}

/** A point added at X, Y (Blender's `BKE_curvemap_insert`), it alone selected. */
export function insert(points: CurvePoint[], x: number, y: number): Edited {
    const at = points.findIndex((p) => p.x > x);
    const i = at < 0 ? points.length : at;
    return { points: [...points.slice(0, i), { x, y }, ...points.slice(i)], selected: new Set([i]) };
}

/** The selected points removed, but never the first and last (Blender's `BKE_curvemap_remove`). */
export function remove(points: CurvePoint[], selected: Set<number>): Edited {
    const last = points.length - 1;
    return { points: points.filter((_, i) => i === 0 || i === last || !selected.has(i)), selected: new Set() };
}

export const removable = (points: CurvePoint[], selected: Set<number>) =>
    [...selected].some((i) => i > 0 && i < points.length - 1);

/** A selected point within 1% of the clipping's width of its neighbour removed, as Blender
    does once a drag ends, keeping two points at least. */
export function withoutDoubles(points: CurvePoint[], selected: Set<number>, clip: Clip): Edited {
    const near = 0.01 * (clip.max_x - clip.min_x);
    let out = points, sel = selected;
    for (let i = 0; i < out.length - 1 && out.length > 2; i++) {
        const a = out[i], b = out[i + 1];
        if (Math.hypot(a.x - b.x, a.y - b.y) >= near) continue;
        const last = out.length - 1;
        // The selected one goes, but never an end.
        const drop = sel.has(i + 1) && i + 1 !== last ? i + 1 : sel.has(i) && i !== 0 ? i : i + 1 !== last ? i + 1 : i;
        out = out.filter((_, j) => j !== drop);
        sel = new Set([...sel].filter((j) => j !== drop).map((j) => (j > drop ? j - 1 : j)));
        i--;
    }
    return { points: out, selected: sel };
}

/** A point kept inside the clipping, when it's used. */
export function clipped(p: CurvePoint, clip: Clip): CurvePoint {
    if (!clip.use) return p;
    const x = Math.min(Math.max(p.x, clip.min_x), clip.max_x);
    const y = Math.min(Math.max(p.y, clip.min_y), clip.max_y);
    return { ...p, x, y };
}

export const viewOf = (clip: Clip): View => ({ min_x: clip.min_x, min_y: clip.min_y, max_x: clip.max_x, max_y: clip.max_y });

/** The view kept within the clipping, when it's used, at its size. */
function kept(v: View, clip: Clip): View {
    if (!clip.use) return v;
    const w = Math.min(v.max_x - v.min_x, clip.max_x - clip.min_x);
    const h = Math.min(v.max_y - v.min_y, clip.max_y - clip.min_y);
    const x = Math.min(Math.max(v.min_x, clip.min_x), clip.max_x - w);
    const y = Math.min(Math.max(v.min_y, clip.min_y), clip.max_y - h);
    return { min_x: x, min_y: y, max_x: x + w, max_y: y + h };
}

/** Zoomed about its centre by `factor` (Blender's 0.7692 in, 1.3 out). */
export function zoomed(v: View, factor: number, clip: Clip): View {
    const cx = (v.min_x + v.max_x) / 2, cy = (v.min_y + v.max_y) / 2;
    const w = ((v.max_x - v.min_x) * factor) / 2, h = ((v.max_y - v.min_y) * factor) / 2;
    return kept({ min_x: cx - w, min_y: cy - h, max_x: cx + w, max_y: cy + h }, clip);
}

export function panned(v: View, dx: number, dy: number, clip: Clip): View {
    return kept({ min_x: v.min_x + dx, min_y: v.min_y + dy, max_x: v.max_x + dx, max_y: v.max_y + dy }, clip);
}

/** The curve as a line across the view, from its table and its extension past the ends. */
export function drawn(t: Table, v: View, steps = 256): [number, number][] {
    const out: [number, number][] = [];
    for (let i = 0; i <= steps; i++) {
        const x = v.min_x + ((v.max_x - v.min_x) * i) / steps;
        out.push([x, evaluate(t, x)]);
    }
    return out;
}
