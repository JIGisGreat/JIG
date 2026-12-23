/* The Curve socket's value and Blender's curve mapping (docs/graph/nodes/input-widgets.md#curves),
   the twin of the engine's `curves.py`: a value made whole, and a curve's table made and evaluated
   as Blender's `colortools` does, so the widget draws the curve the engine applies. Both are held
   to `curve_map_cases.json` beside it (`curve_map.test.ts`, `engine/tests/test_curves.py`). */

export type Handle = 'auto' | 'vector' | 'auto_clamped';
export interface CurvePoint { x: number; y: number; handle?: Handle }
export interface Clip { use: boolean; min_x: number; min_y: number; max_x: number; max_y: number }
export interface CurveMapping {
    curves: Record<string, CurvePoint[]>;
    extend: 'extrapolated' | 'horizontal';
    tone:   'standard' | 'film_like';
    clip:   Clip;
}

/** Each kind's curves, in the order the tabs show them. */
export const CHANNELS: Record<string, string[]> = { rgb: ['c', 'r', 'g', 'b'] };
export const HANDLES: Handle[] = ['auto', 'vector', 'auto_clamped'];
export const TABLE = 256;
const RESOLUTION = 32;
const FLT_EPSILON = 1.1920929e-7;
const CLIP: Clip = { use: true, min_x: 0, min_y: 0, max_x: 1, max_y: 1 };

export const line = (): CurvePoint[] => [{ x: 0, y: 0 }, { x: 1, y: 1 }];

const num = (v: unknown, fallback: number) => {
    const n = typeof v === 'number' || typeof v === 'string' ? Number(v) : NaN;
    return Number.isFinite(n) ? n : fallback;
};

function points(raw: unknown): CurvePoint[] {
    if (!Array.isArray(raw)) return line();
    const out: CurvePoint[] = [];
    for (const p of raw) {
        const [x, y, handle] = Array.isArray(p) ? p : p && typeof p === 'object' ? [p.x, p.y, p.handle] : [];
        if (x === undefined && y === undefined) continue;
        const point: CurvePoint = { x: num(x, 0), y: num(y, 0) };
        if (handle === 'vector' || handle === 'auto_clamped') point.handle = handle;
        out.push(point);
    }
    out.sort((a, b) => a.x - b.x);
    return out.length >= 2 ? out : line();
}

/** A value made a curve mapping, as the engine's `normalize`: each curve of `kind` (a line where
    one is missing), points sorted by X, unknown settings their defaults; without a kind, the
    curves the value has. */
export function normalize(value: unknown, kind?: string): CurveMapping {
    const v = (value && typeof value === 'object' && !Array.isArray(value) ? value : {}) as Record<string, unknown>;
    const curves = (v.curves && typeof v.curves === 'object' ? v.curves : {}) as Record<string, unknown>;
    const keys = (kind && CHANNELS[kind]) || (Object.keys(curves).length ? Object.keys(curves) : CHANNELS.rgb);
    const c = (v.clip && typeof v.clip === 'object' ? v.clip : {}) as Record<string, unknown>;
    return {
        curves: Object.fromEntries(keys.map((k) => [k, points(curves[k])])),
        extend: v.extend === 'horizontal' ? 'horizontal' : 'extrapolated',
        tone:   v.tone === 'film_like' ? 'film_like' : 'standard',
        clip:   {
            use:   c.use === undefined ? true : Boolean(c.use),
            min_x: num(c.min_x, CLIP.min_x),
            min_y: num(c.min_y, CLIP.min_y),
            max_x: num(c.max_x, CLIP.max_x),
            max_y: num(c.max_y, CLIP.max_y),
        },
    };
}

type Vec = [number, number];

/** One curve's table: TABLE + 1 values from `low` to `high`, and its ends' slopes. */
export interface Table { low: number; high: number; ys: Float64Array; ext_in: Vec; ext_out: Vec; extrapolate: boolean }

const unit = (dx: number, dy: number): Vec => {
    const n = Math.hypot(dx, dy);
    return n > 0 ? [dx / n, dy / n] : [-1, 0];
};

/** Blender's `curvemap_calc_extend`: flat, or along the end's handle. */
function extend(t: Table, x: number, first: Vec, last: Vec): number {
    if (!t.extrapolate) return x <= first[0] ? first[1] : last[1];
    const [ix, iy] = t.ext_in, [ox, oy] = t.ext_out;
    if (x <= first[0]) return ix === 0 ? first[1] + iy * 10000 : first[1] + (iy * (x - first[0])) / ix;
    return ox === 0 ? last[1] - oy * 10000 : last[1] + (oy * (x - last[0])) / ox;
}

/** Blender's `BKE_curvemap_evaluateF`. */
export function evaluate(t: Table, value: number): number {
    const span = t.high - t.low;
    const fi = (value - t.low) * (span > 0 ? TABLE / span : 0);
    if (fi < 0 || fi > TABLE) return extend(t, value, [t.low, t.ys[0]], [t.high, t.ys[TABLE]]);
    const i = Math.min(Math.trunc(fi), TABLE - 1);
    const f = fi - i;
    return (1 - f) * t.ys[i] + f * t.ys[i + 1];
}

type Bez = [Vec, Vec, Vec];

/** Blender's `calchandle_curvemap`: point i's two handles. */
function handles(b: Bez[], kinds: Handle[], i: number) {
    const p2 = b[i][1];
    const prev = i > 0 ? b[i - 1][1] : null;
    const next = i < b.length - 1 ? b[i + 1][1] : null;
    const p1: Vec = prev ?? [2 * p2[0] - next![0], 2 * p2[1] - next![1]];
    const p3: Vec = next ?? [2 * p2[0] - p1[0], 2 * p2[1] - p1[1]];
    const da: Vec = [p2[0] - p1[0], p2[1] - p1[1]];
    const db: Vec = [p3[0] - p2[0], p3[1] - p2[1]];
    const la = Math.hypot(...da) || 1;
    const lb = Math.hypot(...db) || 1;
    const kind = kinds[i];
    if (kind === 'auto' || kind === 'auto_clamped') {
        const t: Vec = [db[0] / lb + da[0] / la, db[1] / lb + da[1] / la];
        const len = Math.hypot(...t) * 2.5614;
        if (len !== 0) {
            const a = la / len, c = lb / len;
            b[i][0] = [p2[0] - t[0] * a, p2[1] - t[1] * a];
            b[i][2] = [p2[0] + t[0] * c, p2[1] + t[1] * c];
            if (kind === 'auto_clamped' && prev && next) {
                const y1 = prev[1] - p2[1], y2 = next[1] - p2[1];
                for (const [h, other] of [[0, prev], [2, next]] as const) {
                    if ((y1 <= 0 && y2 <= 0) || (y1 >= 0 && y2 >= 0)) b[i][h][1] = p2[1];
                    else if (other[1] - p2[1] <= 0) b[i][h][1] = Math.max(other[1], b[i][h][1]);
                    else b[i][h][1] = Math.min(other[1], b[i][h][1]);
                }
            }
        }
    }
    if (kind === 'vector') {
        b[i][0] = [p2[0] - da[0] / 3, p2[1] - da[1] / 3];
        b[i][2] = [p2[0] + db[0] / 3, p2[1] + db[1] / 3];
    }
}

/** The first or last auto handle aimed at its neighbour's nearer handle, at its length. */
function endHandle(b: Bez[], end: number, toward: Vec, h: 0 | 2) {
    const p = b[end][1];
    const len = Math.hypot(b[end][h][0] - p[0], b[end][h][1] - p[1]);
    const x = h === 2 ? Math.max(toward[0], p[0]) : Math.min(toward[0], p[0]);
    let v: Vec = [x - p[0], toward[1] - p[1]];
    const n = Math.hypot(...v);
    if (n > FLT_EPSILON) {
        v = [(v[0] * len) / n, (v[1] * len) / n];
        b[end][h] = [p[0] + v[0], p[1] + v[1]];
        b[end][2 - h] = [p[0] - v[0], p[1] - v[1]];
    }
}

/** Blender's `correct_bezpart`: handles overlapping in X shortened in proportion. */
function correct(v1: Vec, v2: Vec, v3: Vec, v4: Vec) {
    const h1: Vec = [v1[0] - v2[0], v1[1] - v2[1]];
    const h2: Vec = [v4[0] - v3[0], v4[1] - v3[1]];
    const span = v4[0] - v1[0], l1 = Math.abs(h1[0]), l2 = Math.abs(h2[0]);
    if (l1 + l2 === 0 || l1 + l2 <= span) return;
    const fac = span / (l1 + l2);
    v2[0] = v1[0] - fac * h1[0]; v2[1] = v1[1] - fac * h1[1];
    v3[0] = v4[0] - fac * h2[0]; v3[1] = v4[1] - fac * h2[1];
}

const bezier = (q0: number, q1: number, q2: number, q3: number, t: number) => {
    const u = 1 - t;
    return u ** 3 * q0 + 3 * u * u * t * q1 + 3 * u * t * t * q2 + t ** 3 * q3;
};

/** Blender's `curvemap_make_table`: the Bézier through the points sampled, then read at
    TABLE + 1 even steps over the clipping's X and the points'. */
export function makeTable(pts: CurvePoint[], clip: Clip, extrapolate: boolean): Table {
    const xs = pts.map((p) => p.x);
    const low = Math.min(clip.min_x, ...xs), high = Math.max(clip.max_x, ...xs);
    const b: Bez[] = pts.map((p) => [[p.x, p.y], [p.x, p.y], [p.x, p.y]]);
    const kinds = pts.map((p) => p.handle ?? 'auto');
    b.forEach((_, i) => handles(b, kinds, i));
    const n = b.length;
    if (n > 2) {
        if (kinds[0] === 'auto') endHandle(b, 0, b[1][0], 2);
        if (kinds[n - 1] === 'auto') endHandle(b, n - 1, b[n - 2][2], 0);
    }
    const samples: Vec[] = [];
    for (let i = 0; i < n - 1; i++) {
        const v1 = b[i][1], v2: Vec = [...b[i][2]], v3: Vec = [...b[i + 1][0]], v4 = b[i + 1][1];
        correct(v1, v2, v3, v4);
        for (let k = 0; k < RESOLUTION; k++) {
            const t = k / (RESOLUTION - 1);
            samples.push([bezier(v1[0], v2[0], v3[0], v4[0], t), bezier(v1[1], v2[1], v3[1], v4[1], t)]);
        }
    }
    const table: Table = {
        low, high, ys: new Float64Array(TABLE + 1), extrapolate,
        ext_in:  unit(b[0][0][0] - b[0][1][0], b[0][0][1] - b[0][1][1]),
        ext_out: unit(b[n - 1][1][0] - b[n - 1][2][0], b[n - 1][1][1] - b[n - 1][2][1]),
    };
    const first = samples[0], last = samples[samples.length - 1];
    let k = 0;
    for (let a = 0; a <= TABLE; a++) {
        const x = low + ((high - low) / TABLE) * a;
        while (k < samples.length - 1 && x >= samples[k][0]) k++;
        const p = samples[k];
        if (k === 0 || (k === samples.length - 1 && x >= p[0])) {
            table.ys[a] = Math.abs(x - p[0]) < 1e-6 ? p[1] : extend(table, x, first, last);
        } else {
            const q = samples[k - 1], span = p[0] - q[0];
            const fac = span > FLT_EPSILON ? (p[0] - x) / span : 0;
            table.ys[a] = fac * q[1] + (1 - fac) * p[1];
        }
    }
    return table;
}
