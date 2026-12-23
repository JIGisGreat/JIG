<!-- An area's footer (docs/editors/window/area-header.md#footer), Blender's footer region: a bar
     along the bottom of the area, below the editor's toolbar, sidebar and body and above a header
     flipped there, for what an editor keeps at hand there (the Timeline's and the Video Sequencer's
     transport and Frame, as Blender's Playback Controls). An editor that has one places it after
     its body, in the same flex column as its header, and offers View › Footer (`footerItem`);
     hidden, it leaves nothing. Too narrow, it scrolls sideways as a header does. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { sideScroll } from '#lib/utils/side_scroll.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { EDITORS } from './editors.ts';
    import { footerShown, type AreaLeaf } from './layout.svelte.ts';

    interface Props {
        area:    AreaLeaf;
        left?:   Snippet;
        /** Alone in the middle, centred on the whole footer. */
        centre?: Snippet;
        right?:  Snippet;
    }

    let { area, left, centre, right }: Props = $props();

    const scroll = sideScroll((at, el) => at === el || at.classList.contains('af-side') || at.classList.contains('af-centre'));

</script>

{#if footerShown(area)}
    <div class="af" role="toolbar" aria-label={t('{editor} footer', { editor: EDITORS[area.type].label })} tabindex="-1" {@attach scroll}>
        <div class="af-side">{@render left?.()}</div>
        <div class="af-centre">{@render centre?.()}</div>
        <div class="af-side af-side--right">{@render right?.()}</div>
    </div>
{/if}


<style>

    .af {
        order:                 1;
        display:               grid;
        grid-template-columns: minmax(min-content, 1fr) auto minmax(min-content, 1fr);
        align-items:           center;
        gap:                   var(--space-xs);
        flex:                  none;
        height:                var(--window-header-height);
        padding-inline:        var(--space-2xs);
        border-top:            var(--border-width-sm) solid var(--colour-border-default);
        background:            var(--window-header-bg);
        font-size:             var(--font-size-xs);
        outline:               none;
        min-width:             0;
        overflow-x:            auto;
        overflow-y:            hidden;
        scrollbar-width:       none;
    }

    .af-side {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        min-width:   0;
        overflow:    hidden;
    }

    .af-side--right { justify-content: safe flex-end; }

    .af-centre {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-width:   min-content;
    }

</style>
