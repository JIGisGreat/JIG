<!-- One curve of a curve mapping drawn over its grid, edited as Blender's curve widget is
     (docs/graph/nodes/input-widgets.md#curves): a click selects the nearest point and Shift+click
     adds it to the selection, Ctrl+click or a click on the curve adds a point, a drag moves the
     selected (Shift finely, Ctrl on a grid of eighths), and a drag on empty space pans the view.
     -->
<script lang="ts">

    import { evaluate, type Clip, type CurvePoint, type Table } from '#lib/utils/curve_map.ts';
    import { clipped, drawn, panned, sorted, withoutDoubles, type View } from '#lib/utils/curve_edit.ts';

    interface Props {
        points:   CurvePoint[];
        table:    Table;
        selected: Set<number>;
        view:     View;
        clip:     Clip;
        /** The curve's colour, as CSS. */
        colour:   string;
        label:    string;
        /** Points changed or selected; `done` once a drag ends. */
        onedit:   (points: CurvePoint[], selected: Set<number>, done: boolean) => void;
        onview:   (view: View) => void;
    }

    let { points, table, selected, view, clip, colour, label, onedit, onview }: Props = $props();

    const HIT = 14, ON_CURVE = 8, MOVED = 3, SNAP = 0.125, FINE = 0.05;

    let svg: SVGSVGElement | undefined = $state();

    const w = $derived(view.max_x - view.min_x);
    const h = $derived(view.max_y - view.min_y);
    const sx = (x: number) => ((x - view.min_x) / w) * 100;
    const sy = (y: number) => 100 - ((y - view.min_y) / h) * 100;

    const path = $derived(
        drawn(table, view).map(([x, y]) => `${sx(x).toFixed(3)},${Math.min(Math.max(sy(y), -1000), 1000).toFixed(3)}`).join(' '),
    );
    const grid = $derived.by(() => {
        const lines: number[] = [];
        for (let g = Math.ceil(view.min_x / 0.25) * 0.25; g <= view.max_x; g += 0.25) lines.push(g);
        const rows: number[] = [];
        for (let g = Math.ceil(view.min_y / 0.25) * 0.25; g <= view.max_y; g += 0.25) rows.push(g);
        return { lines, rows };
    });

    interface Drag {
        start_x:  number;
        start_y:  number;
        /** The points and selection as the drag began: each move starts from them. */
        from:     CurvePoint[];
        sel:      Set<number>;
        moved:    boolean;
        pan:      boolean;
        hit:      number;
        shift:    boolean;
        view:     View;
    }
    let drag: Drag | null = null;

    function at(e: PointerEvent) {
        const r = svg!.getBoundingClientRect();
        const fx = (e.clientX - r.left) / r.width, fy = (e.clientY - r.top) / r.height;
        return { x: view.min_x + fx * w, y: view.max_y - fy * h, px: r.width / w, py: r.height / h };
    }

    function down(e: PointerEvent) {
        if (e.button !== 0 || !svg) return;
        svg.setPointerCapture(e.pointerId);
        const p = at(e);
        let near = -1, best = HIT;
        points.forEach((q, i) => {
            const d = Math.hypot((q.x - p.x) * p.px, (q.y - p.y) * p.py);
            if (d < best) { best = d; near = i; }
        });
        let pts = points, sel = selected;
        if (e.ctrlKey || (near < 0 && Math.abs(evaluate(table, p.x) - p.y) * p.py < ON_CURVE)) {
            const y = e.ctrlKey ? p.y : evaluate(table, p.x);
            const added = sorted([...points, clipped({ x: p.x, y }, clip)], new Set([points.length]));
            pts = added.points; sel = added.selected;
            near = [...sel][0];
        } else if (near >= 0 && e.shiftKey) {
            sel = new Set(selected);
            if (sel.has(near)) sel.delete(near); else sel.add(near);
        } else if (near >= 0 && !selected.has(near)) {
            sel = new Set([near]);
        }
        drag = { start_x: e.clientX, start_y: e.clientY, from: pts, sel, moved: false, pan: near < 0, hit: near, shift: e.shiftKey, view };
        if (pts !== points || sel !== selected) onedit(pts, sel, false);
    }

    function move(e: PointerEvent) {
        if (!drag || !svg) return;
        const r = svg.getBoundingClientRect();
        const dx_px = e.clientX - drag.start_x, dy_px = e.clientY - drag.start_y;
        if (!drag.moved && Math.hypot(dx_px, dy_px) < MOVED) return;
        drag.moved = true;
        const fine = e.shiftKey ? FINE : 1;
        const dx = (dx_px / r.width) * w * fine, dy = (-dy_px / r.height) * h * fine;
        if (drag.pan) {
            onview(panned(drag.view, -dx, -dy, clip));
            return;
        }
        const moved = drag.from.map((q, i) => {
            if (!drag!.sel.has(i)) return q;
            let x = q.x + dx, y = q.y + dy;
            if (e.ctrlKey) { x = SNAP * Math.round(x / SNAP); y = SNAP * Math.round(y / SNAP); }
            return clipped({ ...q, x, y }, clip);
        });
        const out = sorted(moved, drag.sel);
        onedit(out.points, out.selected, false);
    }

    function up(e: PointerEvent) {
        if (!drag) return;
        svg?.releasePointerCapture(e.pointerId);
        const d = drag;
        drag = null;
        if (d.pan) return;
        if (d.moved) {
            const out = withoutDoubles(points, selected, clip);
            onedit(out.points, out.selected, true);
        } else if (!d.shift && d.hit >= 0 && selected.size > 1) {
            onedit(points, new Set([d.hit]), true);
        }
    }

</script>

<svg
    bind:this={svg}
    class="cg"
    viewBox="0 0 100 100"
    preserveAspectRatio="none"
    role="img"
    aria-label={label}
    onpointerdown={down}
    onpointermove={move}
    onpointerup={up}
    onpointercancel={up}
>
    {#each grid.lines as g (g)}
        <line class="cg-grid" class:cg-grid--major={g === 0 || g === 1} x1={sx(g)} x2={sx(g)} y1="0" y2="100" />
    {/each}
    {#each grid.rows as g (g)}
        <line class="cg-grid" class:cg-grid--major={g === 0 || g === 1} x1="0" x2="100" y1={sy(g)} y2={sy(g)} />
    {/each}
    <polyline class="cg-curve" points={path} style:stroke={colour} />
    {#each points as p, i (i)}
        <circle class="cg-point" class:cg-point--selected={selected.has(i)} cx={sx(p.x)} cy={sy(p.y)} r="2.4" />
    {/each}
</svg>

<style>

    .cg {
        display:       block;
        width:         100%;
        aspect-ratio:  1;
        background:    var(--colour-field-inner);
        border:        var(--border-width-sm) solid var(--colour-field-outline);
        border-radius: var(--radius-sm);
        cursor:        crosshair;
        touch-action:  none;
        overflow:      hidden;
    }

    .cg-grid {
        stroke:         var(--colour-text-tertiary);
        stroke-width:   1px;
        opacity:        0.25;
        vector-effect:  non-scaling-stroke;
    }

    .cg-grid--major { opacity: 0.5; }

    .cg-curve {
        fill:            none;
        stroke-width:    1.5px;
        vector-effect:   non-scaling-stroke;
        stroke-linejoin: round;
    }

    .cg-point {
        fill:          var(--colour-field-inner);
        stroke:        var(--colour-text-primary);
        stroke-width:  1px;
        vector-effect: non-scaling-stroke;
    }

    .cg-point--selected { fill: var(--colour-text-primary); }

</style>
