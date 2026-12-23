<!-- The lines shown while windows on a canvas line up (docs/editors/window/canvases.md),
     as Miro's smart guides, drawn on the plane a screen pixel wide; and, while one is moved onto
     another's edge, the window they'll make with where it goes in it (./dock.ts). -->
<script lang="ts">

    import type { Box, Guide } from './guides.ts';

    interface Props {
        guides: Guide[];
        dock:   { box: Box; part: Box } | null;
        u:      number;
        /** Above everything on the plane (./stack.ts). */
        z:      number;
    }

    let { guides, dock, u, z }: Props = $props();

</script>

{#each guides as g, i (i)}
    <div
        class="cw-guide cw-guide--{g.axis}"
        style:z-index={z}
        style:translate={g.axis === 'x' ? `${g.at * u}px ${g.from * u}px` : `${g.from * u}px ${g.at * u}px`}
        style:--length="{(g.to - g.from) * u}px"
    ></div>
{/each}

{#if dock}
    {#each [dock.box, dock.part] as b, i (i)}
        <div
            class="cw-dock"
            class:cw-dock--part={i === 1}
            style:z-index={z}
            style:translate="{b.x0 * u}px {b.y0 * u}px"
            style:width="{(b.x1 - b.x0) * u}px"
            style:height="{(b.y1 - b.y0) * u}px"
        ></div>
    {/each}
{/if}

<style>

    .cw-guide {
        position:         absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        background:       var(--colour-accent);
        pointer-events:   none;
    }

    .cw-dock {
        position:          absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        outline:           calc(2px * var(--k)) solid var(--colour-primary);
        border-radius:     calc(var(--radius-md) * var(--k));
        pointer-events:    none;
    }

    .cw-dock--part {
        outline:    none;
        background: color-mix(in srgb, var(--colour-primary) 25%, transparent);
    }

    .cw-guide--x { inline-size: calc(1px * var(--k)); block-size: var(--length); }
    .cw-guide--y { block-size: calc(1px * var(--k)); inline-size: var(--length); }

</style>
