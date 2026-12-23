<!-- A Layout's page as Render Layout draws it (./PrintPage.svelte), scaled to fit the room it's
     given and centred in it, as presenting shows it
     (docs/editors/layout-editor/pages.md#presenting): the screen's, or a box of the presenter
     window's. The room is given rather than measured, so it draws in another window too. -->
<script lang="ts">

    import PrintPage from './PrintPage.svelte';
    import type { LayoutPage, PageSize, WidgetInstance } from './layouts.svelte.ts';

    interface Props {
        inst:      WidgetInstance;
        size:      PageSize;
        page:      LayoutPage;
        /** Its Document Template's instance, drawn under it. */
        template?: WidgetInstance;
        number:    number;
        count:     number;
        /** The room it fits in, in pixels. */
        room:      { w: number; h: number };
        /** Drawn to look at only: its controls don't work. */
        still?:    boolean;
    }

    let { inst, size, page, template, number, count, room, still = false }: Props = $props();

    const scale = $derived(Math.max(0, Math.min(room.w / size.w, room.h / size.h)));

</script>

<div class="fp" style:width="{size.w * scale}px" style:height="{size.h * scale}px" inert={still}>
    <div class="fp-draw" style:transform="scale({scale})">
        <PrintPage {inst} {size} components={page.components} {number} {count} {template} />
    </div>
</div>

<style>

    .fp {
        position:   relative;
        flex:       none;
        overflow:   hidden;
        box-shadow: var(--shadow-md);
    }

    /* physical: the page is drawn from its top left corner, as print has it. */
    .fp-draw {
        position:         absolute;
        top:              0;
        left:             0; /* physical: as the page is drawn */
        transform-origin: top left;
    }

</style>
