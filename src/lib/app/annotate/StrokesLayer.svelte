<!-- Annotation strokes drawn on a surface (docs/editors/annotations.md), in its units scaled by
     `u`, so they grow and shrink with it as Blender's do with the view; the one being drawn among
     them. An image's annotation layer gives the colour, thickness and opacity of all its strokes,
     and the image's `height`, so Y counts up from the bottom as its pixels do. Never pointed at: the tool takes presses (./annotating.svelte.ts). -->
<script lang="ts">

    import { penColour, PEN_THICKNESS, polyline, type Point, type Stroke } from './strokes.ts';

    interface Props {
        strokes: Stroke[];
        /** The stroke being drawn. */
        drawing: { points: Point[]; colour?: string; thickness: number } | null;
        u:       number;
        /** Its `z-index` among what else the surface draws: a canvas's, just under the backmost window they touch. */
        z?:      number;
        /** A layer's, over each stroke's own. */
        colour?:    string;
        thickness?: number;
        opacity?:   number;
        /** The surface's height, for Y counted from the bottom. */
        height?:    number;
    }

    let { strokes, drawing, u, z, colour, thickness, opacity, height }: Props = $props();

    const transform = $derived(height === undefined ? `scale(${u})` : `scale(${u}) translate(0 ${height}) scale(1 -1)`);

    const live = $derived(drawing ? polyline(drawing.points.flatMap((p) => [p.x, p.y])) : '');

</script>

<svg class="sl" aria-hidden="true" width="1" height="1" style:z-index={z} style:opacity={opacity}>
    <g {transform}>
        {#each strokes as s (s.id)}
            <polyline points={polyline(s.points)} stroke={penColour(colour ?? s.colour)} stroke-width={thickness ?? s.thickness ?? PEN_THICKNESS} />
        {/each}
        {#if drawing}
            <polyline points={live} stroke={penColour(drawing.colour)} stroke-width={drawing.thickness ?? PEN_THICKNESS} />
        {/if}
    </g>
</svg>

<style>

    .sl {
        position:           absolute;
        inset-block-start:  0;
        inset-inline-start: 0;
        z-index:            0;
        overflow:           visible;
        pointer-events:     none;
    }

    .sl polyline {
        fill:            none;
        stroke-linecap:  round;
        stroke-linejoin: round;
    }

</style>
