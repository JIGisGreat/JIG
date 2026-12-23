<!-- What's behind a canvas's plane: its area's background (docs/editors/window/backgrounds.md)
     and, with View › Grid, the dots, which pan and zoom with the plane. -->
<script lang="ts">

    import Backdrop from '../Backdrop.svelte';
    import { areaBackground } from '../appearance.svelte.ts';
    import { viewFor } from '../interface.svelte.ts';
    import type { AreaLeaf } from '../layout.svelte.ts';
    import type { Point } from './view.ts';

    interface Props {
        area: AreaLeaf;
        /** The dots' spacing and the plane's origin, in the canvas's pixels. */
        gap:  number;
        at:   Point;
    }

    let { area, gap, at }: Props = $props();

    const bg = $derived(areaBackground(area));

</script>

{#if bg.picture || bg.layers.length > 0}
    <div class="pb"><Backdrop {...bg} /></div>
{/if}
{#if viewFor(area).grid}
    <div class="pb pb-grid" style:background-size="{gap}px {gap}px" style:background-position="{at.x - gap / 2}px {at.y - gap / 2}px"></div>
{/if}

<style>

    .pb {
        position:       absolute;
        inset:          0;
        pointer-events: none;
    }

    .pb-grid { background-image: radial-gradient(circle, color-mix(in srgb, var(--colour-text-primary) 22%, transparent) 1px, transparent 1.5px); }

</style>
