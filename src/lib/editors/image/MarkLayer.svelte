<!-- The marks drawn over a picture being marked for Segment (./marking.svelte.ts): each box, the
     one being dragged, and each point, green to include and red with a bar to leave out, at the
     view's zoom; the picture's pixels count Y from the bottom. -->
<script lang="ts">

    import type { Marks } from './marking.svelte.ts';

    interface Props {
        marks:    Marks;
        dragging: number[] | null;
        /** Screen pixels a picture's pixel. */
        u:        number;
        width:    number;
        height:   number;
    }

    let { marks, dragging, u, width, height }: Props = $props();

    const sx = (x: number) => x * u;
    const sy = (y: number) => (height - y) * u;

    function rect(b: number[]) {
        const [l, r] = [Math.min(b[0], b[2]), Math.max(b[0], b[2])];
        const [lo, hi] = [Math.min(b[1], b[3]), Math.max(b[1], b[3])];
        return { x: sx(l), y: sy(hi), w: (r - l) * u, h: (hi - lo) * u };
    }

</script>

<svg class="ml" width={width * u} height={height * u} aria-hidden="true">
    {#each marks.boxes as b, i (i)}
        {@const r = rect(b)}
        <rect class="ml-box" x={r.x} y={r.y} width={r.w} height={r.h} />
    {/each}
    {#if dragging}
        {@const r = rect(dragging)}
        <rect class="ml-box is-dragging" x={r.x} y={r.y} width={r.w} height={r.h} />
    {/if}
    {#each marks.points as p, i (i)}
        <circle class="ml-point" class:is-out={!p[2]} cx={sx(p[0])} cy={sy(p[1])} r="6" />
        {#if !p[2]}
            <line class="ml-bar" x1={sx(p[0]) - 3} y1={sy(p[1])} x2={sx(p[0]) + 3} y2={sy(p[1])} />
        {/if}
    {/each}
</svg>


<style>

    .ml {
        position:       absolute;
        inset-block-start:  0;
        inset-inline-start: 0;
        overflow:       visible;
        pointer-events: none;
    }

    .ml-box {
        fill:         color-mix(in srgb, var(--colour-accent) 12%, transparent);
        stroke:       var(--colour-accent);
        stroke-width: 2;
    }

    .ml-box.is-dragging { stroke-dasharray: 6 4; }

    .ml-point {
        fill:         var(--colour-feedback-success-text);
        stroke:       white;
        stroke-width: 2;
    }

    .ml-point.is-out { fill: var(--colour-feedback-error-text); }

    .ml-bar {
        stroke:       white;
        stroke-width: 2;
    }

</style>
