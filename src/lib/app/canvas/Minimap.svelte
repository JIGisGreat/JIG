<!-- A canvas's minimap (docs/editors/window/canvases.md#getting-around-a-large-canvas), drawn as
     the Node Editor's: every window as a rectangle (the selected ones in the primary colour), every
     note in its colour (a picture grey, a frame its outline), and what's out of view shaded, the
     view framed. A press puts the view's middle there, as Miro's, and a drag pans it; one in the
     view drags it from where it was taken. What it shows is fixed while dragging, so nothing moves
     under the pointer. The wheel over it zooms about the view's middle (CanvasWorkspace). -->
<script lang="ts">

    import type { CanvasNote, CanvasWindow } from '../layout.svelte.ts';
    import { noteColour } from './notes.svelte.ts';
    import type { Point, Rect } from './view.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        windows:  CanvasWindow[];
        notes:    CanvasNote[];
        /** The plane in view. */
        shown:    Rect;
        selected: string[];
        /** Put the view's middle at a point of the plane. */
        onpan:    (at: Point) => void;
    }

    let { windows, notes, shown, selected, onpan }: Props = $props();

    /** Space around what's shown, as a share of it. */
    const PAD = 0.06;

    let svg = $state<SVGSVGElement>();
    let held = $state<{ id: number; bounds: Rect; grip: Point } | null>(null);

    // Every window, note and the view.
    const bounds = $derived.by((): Rect => {
        if (held) return held.bounds;
        let { x0, y0, x1, y1 } = shown;
        for (const w of [...windows, ...notes]) {
            x0 = Math.min(x0, w.x);
            y0 = Math.min(y0, w.y);
            x1 = Math.max(x1, w.x + w.w);
            y1 = Math.max(y1, w.y + w.h);
        }
        const p = PAD * Math.max(x1 - x0, y1 - y0);
        return { x0: x0 - p, y0: y0 - p, x1: x1 + p, y1: y1 + p };
    });

    // Everything but the view, shaded.
    const mask = $derived.by(() => {
        const b = bounds, v = shown;
        const rect = (x0: number, y0: number, x1: number, y1: number) => `M${x0} ${y0}H${x1}V${y1}H${x0}Z`;
        return rect(b.x0 - 1e5, b.y0 - 1e5, b.x1 + 1e5, b.y1 + 1e5) + rect(v.x0, v.y0, v.x1, v.y1);
    });

    function plane(e: PointerEvent): Point | null {
        const m = svg?.getScreenCTM();
        if (!m) return null;
        const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse());
        return { x: p.x, y: p.y };
    }

    function down(e: PointerEvent) {
        if (e.button !== 0) return;
        const p = plane(e);
        if (!p) return;
        e.preventDefault();
        e.stopPropagation();
        svg!.setPointerCapture(e.pointerId);
        const on_frame = p.x >= shown.x0 && p.x <= shown.x1 && p.y >= shown.y0 && p.y <= shown.y1;
        const grip = on_frame ? { x: p.x - (shown.x0 + shown.x1) / 2, y: p.y - (shown.y0 + shown.y1) / 2 } : { x: 0, y: 0 };
        held = { id: e.pointerId, bounds, grip };
        onpan({ x: p.x - grip.x, y: p.y - grip.y });
    }

    function move(e: PointerEvent) {
        if (!held || e.pointerId !== held.id) return;
        const p = plane(e);
        if (p) onpan({ x: p.x - held.grip.x, y: p.y - held.grip.y });
    }

    function up(e: PointerEvent) {
        if (!held || e.pointerId !== held.id) return;
        held = null;
        svg?.releasePointerCapture(e.pointerId);
    }

</script>

<div class="cwn view-panel win-chrome" data-no-box data-minimap>
    <svg
        bind:this={svg}
        class="cwn-map"
        class:is-held={!!held}
        role="img"
        aria-label={t('Minimap')}
        viewBox="{bounds.x0} {bounds.y0} {bounds.x1 - bounds.x0} {bounds.y1 - bounds.y0}"
        preserveAspectRatio="xMidYMid meet"
        onpointerdown={down}
        onpointermove={move}
        onpointerup={up}
        onpointercancel={up}
    >
        {#each notes as n (n.id)}
            <rect class="cwn-note" class:cwn-text={n.kind === 'text'} class:cwn-picture={n.kind === 'picture'} class:cwn-frame={n.kind === 'frame'} class:is-selected={selected.includes(n.id)} style:--note={noteColour(n)} x={n.x} y={n.y} width={n.w} height={n.h} vector-effect="non-scaling-stroke" />
        {/each}
        {#each windows as w (w.id)}
            <rect class="cwn-win" class:is-selected={selected.includes(w.id)} x={w.x} y={w.y} width={w.w} height={w.h} vector-effect="non-scaling-stroke" />
        {/each}
        <path class="cwn-mask" fill-rule="evenodd" d={mask} />
        <rect class="cwn-view" x={shown.x0} y={shown.y0} width={shown.x1 - shown.x0} height={shown.y1 - shown.y0} vector-effect="non-scaling-stroke" />
    </svg>
</div>

<style>

    /* The Node Editor's look (`view-panel` and the `--minimap-*` tokens,
       styles/components/view-chrome.css): its size, border and colours. */
    .cwn {
        position:         absolute;
        inset-block-end:  var(--space-md);
        /* Clear of a toolbar or sidebar over the plane
           (docs/editors/window/toolbar-and-sidebar.md#overlap-and-sides); the plane is left to
           right, so its end is the right. */
        inset-inline-end: calc(var(--space-md) + var(--region-inset-right, 0px));
        z-index:          var(--z-raised);
        background:       var(--minimap-bg);
    }

    .cwn-map {
        display:      block;
        inline-size:  var(--minimap-inline-size);
        block-size:   var(--minimap-block-size);
        cursor:       pointer;
        touch-action: none;
    }

    .cwn-map.is-held { cursor: grabbing; }

    .cwn-win {
        fill:         var(--minimap-node);
        stroke:       none;
    }

    .cwn-win.is-selected {
        fill:         color-mix(in srgb, var(--colour-primary) 45%, transparent);
        stroke:       var(--colour-primary);
        stroke-width: 1;
    }

    .cwn-note { fill: var(--note); }

    /* A text is its words, so it's fainter than a note's card. */
    .cwn-text { fill-opacity: 0.4; }

    /* A picture, grey: drawing each would cost more than a minimap is worth. */
    .cwn-picture { fill: var(--colour-text-secondary); fill-opacity: 0.5; }

    /* A frame, its outline alone, so what's in it shows. */
    .cwn-frame { fill: none; stroke: var(--note); stroke-width: 1; }

    .cwn-note.is-selected {
        stroke:       var(--colour-primary);
        stroke-width: 1;
    }

    .cwn-mask { fill: var(--minimap-mask); }

    .cwn-view {
        fill:         none;
        stroke:       var(--minimap-view-stroke);
        stroke-width: var(--minimap-view-stroke-width);
    }

</style>
