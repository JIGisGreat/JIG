<!-- A page's, a template's or a container's background effects
     (docs/editors/layout-editor/layout.md#background-effects), drawn as an editor's are
     (`app/Backdrop.svelte`), over its background and under what's on it, and a flowing page's
     Fixed picture under them (docs/editors/layout-editor/layout.md#background): the first thing inside what has them, which isolates itself. A page
     that flows keeps them in the reader's window as it scrolls, as tall as the window (the Layout
     Editor's sheet places it, `FLOW_VIEW`); a page of a size and a component have them over the
     whole of it. On a published page each canvas effect is marked for the site's script to draw.
     -->
<script lang="ts">

    import Backdrop from '#lib/app/Backdrop.svelte';
    import type { EffectLayer } from '#lib/app/effect-layers.ts';
    import type { FixedPicture } from './background.ts';
    import { getContext } from 'svelte';
    import { FLOW_VIEW, type FlowView } from './flow-view.ts';
    import { publishing } from './site-links.ts';

    interface Props {
        layers:   EffectLayer[];
        /** A flowing page's Fixed picture, kept in the window with its effects. */
        picture?: FixedPicture | null;
        /** A page that flows, read in a window that scrolls. */
        flowing?: boolean;
    }

    let { layers, picture = null, flowing = false }: Props = $props();

    // In the Layout Editor, a sheet that scrolls and zooms says where its view is.
    const view = getContext<FlowView | undefined>(FLOW_VIEW);
    const driven = $derived(flowing && view ? `top: ${view.top}px; height: ${view.height}px` : undefined);

</script>

<div class="se" class:is-flowing={flowing} aria-hidden="true">
    <div class="se-view" class:is-driven={!!driven} style={driven}>
        <Backdrop picture={picture?.url ?? null} dim={picture?.dim ?? 0} blur={picture?.blur ?? 0} fit={picture?.fit} {layers} marked={!!publishing.place} />
    </div>
</div>

<style>

    .se {
        position:       absolute;
        inset:          0;
        z-index:        -1;
        overflow:       clip;
        border-radius:  inherit;
        pointer-events: none;
    }

    .se-view {
        position: absolute;
        inset:    0;
    }

    /* Kept in the window as the page scrolls: `clip`, not `hidden`, so it scrolls with the window.
       The Layout Editor's sheet places it (`FLOW_VIEW`) through `top` and `height`, since a
       sticky box ignores the sheet's zoom. */
    .is-flowing .se-view:not(.is-driven) {
        position: sticky;
        top:      0;
        height:   min(100%, 100vh);
    }

</style>
