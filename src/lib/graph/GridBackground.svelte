<!-- The canvas's dot grid (docs/editors/node-editor/editing.md#placing-nodes): dots the same size
     on screen at every zoom, in levels ten times apart. A level fades out as zooming out crowds its
     dots, and each level's dots are heavier than the finer ones still shown, so a grid always
     shows. -->
<script lang="ts">

    import { useViewport } from '@xyflow/svelte';

    interface Props {
        /** The finest level's spacing, in canvas units: the grid snapping follows. */
        gap: number;
    }

    let { gap }: Props = $props();

    const viewport = useViewport();
    const uid = $props.id();

    /** On-screen spacing (px) at which a level's dots have faded out, and where they're whole. */
    const GONE = 6;
    const WHOLE = 18;
    /** A dot's radius on screen (px), and how much heavier each level shown under it makes it. */
    const RADIUS = 1;
    const HEAVIER = 0.5;

    const shown = (s: number) => Math.min(1, Math.max(0, Math.log(s / GONE) / Math.log(WHOLE / GONE)));

    const levels = $derived.by(() => {
        const { x, y, zoom } = viewport.current;
        // The finest level whose dots aren't crowded out, and the two above it.
        let step = gap * zoom;
        while (step < GONE) step *= 10;
        let r = RADIUS;
        return [0, 1, 2].map((k) => {
            const s = step * 10 ** k;
            const level = { s, x: (x % s) - s / 2, y: (y % s) - s / 2, r, alpha: shown(s) };
            r += HEAVIER * level.alpha;
            return level;
        });
    });

</script>

<svg class="gbg svelte-flow__background svelte-flow__container" aria-hidden="true">
    <defs>
        {#each levels as l, i (i)}
            <pattern id="{uid}-{i}" x={l.x} y={l.y} width={l.s} height={l.s} patternUnits="userSpaceOnUse">
                <circle cx={l.s / 2} cy={l.s / 2} r={l.r} opacity={l.alpha} />
            </pattern>
        {/each}
    </defs>
    {#each levels as _, i (i)}
        <rect width="100%" height="100%" fill="url(#{uid}-{i})" />
    {/each}
</svg>

<style>

    .gbg circle { fill: var(--xy-background-pattern-color); }

</style>
