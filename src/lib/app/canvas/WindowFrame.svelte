<!-- A window on a canvas (docs/editors/window/canvases.md): its tiled layout, with a title
     bar above it, as a Miro frame's title, to move it by, and edges and corners to resize it by.
     The bar, the edges and the border stay the same size on screen at any zoom. Together they're
     a board card, as a dashboard's placement is (`.board-card` in styles/components/window.css).
     A widget's window is bare: the widget alone, its bar shown while the pointer is over it.
     Zoomed far out, it's an outline with its icon, its editors not drawn. -->
<script lang="ts">

    import AreaTree from '../AreaTree.svelte';
    import ResizeEdges, { type Edge } from './ResizeEdges.svelte';
    import { Presses } from './presses.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { CanvasWindow } from '../layout.svelte.ts';
    import { renameWindow, windowIcon, windowTitle } from './windows.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        win:        CanvasWindow;
        /** The zoom it's drawn at, so the bar and edges can undo it. */
        zoom:       number;
        u:          number;
        z:          number;
        selected:   boolean;
        /** Being moved onto another window's edge, to join it: what's under it shows through. */
        faded:      boolean;
        /** Filling the view (Maximize); `hidden` while another does. */
        maximized:  boolean;
        hidden:     boolean;
        /** Zoomed far out: its outline, with its icon, its editors not drawn. */
        outline:    boolean;
        /** Renaming is asked for from the bar's menu. */
        renaming:   boolean;
        onrenamed:  () => void;
        onbar:      (e: PointerEvent) => void;
        onedge:     (e: PointerEvent, edge: Edge) => void;
        /** Pressed, but for a right-click on its bar, which leaves the stack for Order (4ab0). */
        onused:     () => void;
        onmenu:     (e: MouseEvent) => void;
        onmaximize: () => void;
        onclose:    () => void;
        /** An outline double-clicked: zoom in to the window. */
        ongo:       () => void;
    }

    let { win, zoom, u, z, selected, faded, maximized, hidden, outline, renaming, onrenamed, onbar, onedge, onused, onmenu, onmaximize, onclose, ongo }: Props = $props();

    const title = $derived(windowTitle(win));
    const icon = $derived(windowIcon(win));

    let editing = $state(false);
    const shown_editing = $derived(editing || renaming);

    function commit(input: HTMLInputElement) {
        if (!shown_editing) return;
        renameWindow(win, input.value);
        editing = false;
        onrenamed();
    }

    function focus_input(el: HTMLElement) {
        const input = el.querySelector('input');
        input?.focus();
        input?.select();
    }

    // A double-click on an outline zooms in to the window, on the title it renames it.
    const presses = new Presses();

    function outline_down(e: PointerEvent) {
        if (e.button !== 0) return;
        if (presses.twice(e)) {
            e.stopPropagation();
            ongo();
        } else onbar(e);
    }

    function bar_down(e: PointerEvent) {
        if ((e.target as Element).closest('button, input')) return;
        if (e.button === 0 && presses.twice(e, !!(e.target as Element).closest('.board-card-title'))) {
            e.preventDefault();
            e.stopPropagation();
            editing = true;
        } else onbar(e);
    }

</script>

<div
    class="cwf board-card"
    class:is-selected={selected}
    class:is-faded={faded}
    class:is-bare={win.widget}
    class:is-max={maximized}
    class:is-hidden={hidden}
    data-canvas-window={win.id}
    style:--k={maximized ? 1 : 1 / zoom}
    style:z-index={z}
    style:translate={maximized ? null : `${win.x * u}px ${win.y * u}px`}
    style:width={maximized ? null : `${win.w * u}px`}
    style:height={maximized ? null : `${win.h * u}px`}
    onpointerdowncapture={(e) => (e.button !== 2 || !(e.target as Element).closest('.cwf-bar')) && onused()}
>
    <div
        class="cwf-bar board-card board-card-head"
        data-canvas-chrome
        role="toolbar"
        tabindex="-1"
        aria-label={t('Window')}
        style:width={maximized || win.widget ? null : `calc(${100 * zoom}% + 2 * var(--border-width-sm))`}
        onpointerdown={bar_down}
        oncontextmenu={onmenu}
    >
        {#if maximized}
            <!-- The editors' Back (AreaHeader): solid, in the primary colour, at the start (298b). -->
            <Button compact size="xs" icon="lucide:arrow-left" tooltip={tip('Back to the canvas')} onclick={onmaximize}>{t('Back')}</Button>
        {/if}
        {#if shown_editing}
            <div class="cwf-rename" use:focus_input>
                <TextField
                    compact
                    aria_label={t('Window name')}
                    value={title}
                    onblur={(e) => commit(e.currentTarget as HTMLInputElement)}
                    onkeydown={(e) => {
                        e.stopPropagation();
                        if (e.key === 'Enter') commit(e.currentTarget as HTMLInputElement);
                        if (e.key === 'Escape') { editing = false; onrenamed(); }
                    }}
                />
            </div>
        {:else}
            <Icon {icon} size="var(--space-sm)" colour="currentColor" />
            <span
                class="board-card-title"
                role="presentation"
                data-tooltip={tip('Drag to move, double-click to rename, right-click for more')}
            >{title}</span>
        {/if}
        <span class="cwf-gap"></span>
        {#if !maximized}
            <Button compact variant="ghost" size="xs" icon="lucide:maximize-2" aria_label={t('Maximize')} tooltip={tip('Fill the view with this window, with Back to return')} onclick={onmaximize} />
            <Button compact variant="ghost" size="xs" icon="lucide:x" aria_label={t('Close')} tooltip={tip('Close this window')} onclick={onclose} />
        {/if}
    </div>

    {#if outline}
        <!-- The plane's, as its bar is: the wheel zooms the canvas, a drag moves the window. -->
        <div
            class="cwf-outline"
            role="img"
            aria-label={title}
            data-tooltip={tip('Zoomed out, windows are outlines: double-click to zoom in to this one')}
            onpointerdown={outline_down}
        >
            <div class="cwf-outline-icon"><Icon {icon} size="100%" colour="var(--colour-text-tertiary)" /></div>
        </div>
    {:else}
        <div class="cwf-body" data-canvas-body data-area-root>
            <AreaTree node={win.root} />
        </div>
    {/if}

    {#if !maximized}
        <ResizeEdges {onedge} />
    {/if}
</div>

<style>

    /* The window's border is a screen pixel at any zoom, and the bar above it is its top. */
    .cwf {
        position:                   absolute;
        display:                    flex;
        border-width:               calc(var(--border-width-sm) * var(--k));
        border-block-start:         none;
        border-start-start-radius:  0;
        border-start-end-radius:    0;
        border-end-start-radius:    calc(var(--radius-md) * var(--k));
        border-end-end-radius:      calc(var(--radius-md) * var(--k));
        background:                 var(--window-gap-bg);
        backdrop-filter:            none;
    }

    /* Selected: the window and its bar outlined as one. */
    .cwf.is-selected::after {
        content:            '';
        position:           absolute;
        inset-block:        calc(-1 * var(--cw-bar) * var(--k)) calc(-1 * var(--border-width-sm) * var(--k));
        inset-inline:       calc(-1 * var(--border-width-sm) * var(--k));
        border-radius:      calc(var(--radius-md) * var(--k));
        outline:            calc(2px * var(--k)) solid var(--colour-primary);
        outline-offset:     calc(1px * var(--k));
        pointer-events:     none;
    }

    .cwf.is-max {
        inset:         var(--cw-bar) 0 0 0;
        border:        none;
        border-radius: 0;
    }

    .cwf.is-faded { opacity: 0.5; }

    /* A widget: bordered all round, its bar a tab over its start, shown while it's pointed at,
       selected or in use. */
    .cwf.is-bare {
        border-block-start:        calc(var(--border-width-sm) * var(--k)) solid var(--colour-border-default);
        border-start-start-radius: calc(var(--radius-md) * var(--k));
        border-start-end-radius:   calc(var(--radius-md) * var(--k));
    }

    .cwf.is-bare.is-selected::after { inset-block-start: calc(-1 * var(--border-width-sm) * var(--k)); }

    .cwf.is-bare:not(.is-max) .cwf-bar {
        inline-size:               max-content;
        max-inline-size:           calc(100% / var(--k));
        border-block-end:          none;
        border-start-start-radius: var(--radius-md);
        border-start-end-radius:   var(--radius-md);
        opacity:                   0;
        pointer-events:            none;
        transition:                opacity 0.12s;
    }

    .cwf.is-bare .board-card-title { flex: 0 1 auto; }
    .cwf.is-bare .cwf-gap { flex: 0 0 var(--space-sm); }

    .cwf.is-bare:hover .cwf-bar,
    .cwf.is-bare.is-selected .cwf-bar,
    .cwf.is-bare .cwf-bar:focus-within {
        opacity:        1;
        pointer-events: auto;
    }

    .cwf.is-hidden {
        visibility:     hidden;
        pointer-events: none;
    }

    /* As a dashboard's scaffolding (`.dg-scaffold`), a screen pixel dashed at any zoom. */
    .cwf-outline {
        display:         flex;
        flex:            1;
        align-items:     center;
        justify-content: center;
        min-width:       0;
        margin:          calc(var(--space-2xs) * var(--k));
        border:          calc(var(--border-width-sm) * var(--k)) dashed var(--colour-border-default);
        border-radius:   calc(var(--radius-sm) * var(--k));
        cursor:          grab;
    }

    .cwf-outline-icon {
        display:     flex;
        inline-size: calc(1.5rem * var(--k));
        block-size:  calc(1.5rem * var(--k));
    }

    .cwf-body {
        display:   flex;
        flex:      1;
        min-width: 0;
        position:  relative;
    }

    /* Above the window, the same size on screen at any zoom. */
    .cwf-bar {
        position:                 absolute;
        inset-block-end:          100%;
        inset-inline-start:       calc(-1 * var(--border-width-sm) * var(--k));
        block-size:               var(--cw-bar);
        border-end-start-radius:  0;
        border-end-end-radius:    0;
        transform:                scale(var(--k));
        transform-origin:         0 100%;
        cursor:                   grab;
        user-select:              none;
        white-space:              nowrap;
        overflow:                 hidden;
    }

    .cwf.is-max .cwf-bar {
        inset-inline-start: 0;
        inline-size:        100%;
        border-inline:      none;
        border-block-start: none;
        border-radius:      0;
    }

    .cwf-gap { flex: 1; }

    .cwf-rename { min-width: 8rem; }

</style>
