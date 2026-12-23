<!-- What's around a canvas's plane (docs/editors/window/canvases.md#the-canvass-header): its own
     area's header, and the toolbar (./CanvasToolPanel.svelte) and sidebar (its frames,
     ./CanvasFrames.svelte, and Editor Settings) beside the
     plane, as an editor's are, the toolbar hidden while a window is maximized. Over the header,
     the regions or the plane, the canvas's area has the pointer: its hints, palette and keys. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import AreaHeader from '../AreaHeader.svelte';
    import EditorToolbar from '../EditorToolbar.svelte';
    import EditorSidebar from '../EditorSidebar.svelte';
    import CanvasToolPanel from './CanvasToolPanel.svelte';
    import CanvasFrames from './CanvasFrames.svelte';
    import RegionToggles from './RegionToggles.svelte';
    import type { Annotating } from '../annotate/annotating.svelte.ts';
    import type { HeaderMenu } from '../context-menu.svelte.ts';
    import { layout, type AreaLeaf, type Canvas } from '../layout.svelte.ts';
    import { TOOLBAR_REM, canvasSpace } from './canvas.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area:       AreaLeaf;
        canvas:     Canvas;
        menus:      () => HeaderMenu[];
        annotating: Annotating;
        /** The Add menu, placing what it adds in the middle of the view. */
        add:        () => MenuButtonItem[];
        maximized:  boolean;
        /** What's selected on the plane. */
        selected:   string[];
        /** Go to a frame (the sidebar's View tab). */
        ongoto:     (id: string) => void;
        /** The plane. */
        children:   Snippet;
    }

    let { area, canvas, menus, annotating, add, maximized, selected, ongoto, children }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = canvasSpace(area);

    function over(e: PointerEvent) {
        if (!(e.target as Element).closest?.('[data-canvas-body]')) layout.hovered = area.id;
    }

</script>

<div class="cws" role="presentation" onpointerover={over}>
    <AreaHeader {area} {menus}>
        {#snippet right()}<RegionToggles {area} />{/snippet}
    </AreaHeader>
    <div class="cws-body">
        {#if space.toolbar && !maximized}
            <EditorToolbar {area} width="{TOOLBAR_REM}rem" label={t('Canvas toolbar')}>
                <CanvasToolPanel {area} {canvas} {annotating} items={add} />
            </EditorToolbar>
        {/if}
        {@render children()}
        {#if space.sidebar}
            <EditorSidebar {area} tabs={[{ value: 'view', label: t('View'), icon: 'lucide:eye' }]} tab="view" label={t('Canvas sidebar')} onclose={() => (space.sidebar = false)}>
                <CanvasFrames {canvas} {selected} {ongoto} />
            </EditorSidebar>
        {/if}
    </div>
</div>

<style>

    /* The corners areas have in a tiled workspace. */
    .cws {
        border-radius:  var(--window-area-radius);
        overflow:       hidden;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .cws-body {
        position:   relative;
        display:    flex;
        flex:       1;
        min-width:  0;
        min-height: 0;
    }

</style>
