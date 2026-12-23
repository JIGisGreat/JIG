<!-- A flowing page's sheet in the Layout Editor
     (docs/editors/layout-editor/web-pages.md#widths-and-zoom): a Page's, alone or in its Web
     Template (./SlottedCanvas.svelte), a Web Template's and any page without a size
     (./PageCanvas.svelte). It's drawn at the width chosen, a phone's, a tablet's, a desktop's or
     the area's, zoomed (fitted at first: a width wider than the view fitted into it), as tall as
     the view and growing with what's on it. The page is the `page` container, as wide as a reader's
     window, so what a reader sees at that width is what's drawn. Ctrl and the wheel zoom about the
     pointer; the buttons at the lower left, and the editor's keys, do too. -->
<script lang="ts">

    import { setContext, tick, type Snippet } from 'svelte';
    import { tip } from '#lib/i18n/i18n.svelte.ts';
    import { clampZoom, FLOW_VIEW, flowWidth, flowZoom, ZOOM_STEP, type FlowView, type PreviewWidth } from './flow-view.ts';
    import ZoomButtons from './ZoomButtons.svelte';

    interface Props {
        /** The width chosen; null for the area's. */
        width:          PreviewWidth | null;
        /** The zoom, view state; null fits. */
        zoom:           number | null;
        onzoom:         (zoom: number | null) => void;
        /** The page's look, as an inline style: its theme, Background and Padding. */
        look:           string;
        /** Over the sheet, kept at the top as it scrolls (a template's bar). */
        top?:           Snippet;
        children:       Snippet;
        onclick?:       (e: MouseEvent) => void;
        onclickcapture?: (e: MouseEvent) => void;
        ondblclick?:    (e: MouseEvent) => void;
        oncontextmenu?: (e: MouseEvent) => void;
    }

    let { width, zoom, onzoom, look, top, children, onclick, onclickcapture, ondblclick, oncontextmenu }: Props = $props();

    let scroller = $state<HTMLDivElement>();
    let stage = $state<HTMLDivElement>();
    let viewW = $state(0);
    let viewH = $state(0);
    let barH = $state(0);
    let pageH = $state(0);
    /** The stage's padding on each side, read as the view's size changes. */
    let pad = $state(32);
    $effect(() => {
        void viewW;
        void viewH;
        if (stage) pad = parseFloat(getComputedStyle(stage).paddingTop) || 0;
    });

    const room = $derived(Math.max(0, viewW - 2 * pad));
    const z = $derived(flowZoom(zoom, width, room));
    const w = $derived(flowWidth(width, room, z));
    const tall = $derived(Math.max(0, (viewH - barH - 2 * pad) / z));
    // The part of the page in the view, in its pixels: a page's effects fill it as it scrolls.
    let scrolled = $state(0);
    const seen: FlowView = {
        get top() { return Math.max(0, (scrolled - barH - pad) / z); },
        get height() { return Math.max(0, viewH / z); }
    };
    setContext(FLOW_VIEW, seen);
    const sheet = $derived(`width: ${w * z}px; height: ${pageH * z}px`);
    const page = $derived(`width: ${w}px; min-height: max(20rem, ${tall}px)${z === 1 ? '' : `; transform: scale(${z})`}`);

    /** Zoom to `next` (null fits), keeping what's under `at` (a point on the screen; the view's
        centre at first) where it is. */
    export async function zoomTo(next: number | null, at?: { x: number; y: number }): Promise<void> {
        if (!scroller) return;
        const r = scroller.getBoundingClientRect();
        const px = (at?.x ?? r.left + r.width / 2) - r.left;
        const py = (at?.y ?? r.top + r.height / 2) - r.top;
        const before = z;
        const cx = scroller.scrollLeft + px;
        const cy = scroller.scrollTop + py;
        onzoom(next === null ? null : clampZoom(next));
        await tick();
        const by = z / before;
        scroller.scrollLeft = cx * by - px;
        scroller.scrollTop = cy * by - py;
    }

    export const zoomIn = () => zoomTo(z * ZOOM_STEP);
    export const zoomOut = () => zoomTo(z / ZOOM_STEP);

    // Ctrl and the wheel zoom about the pointer; the wheel alone scrolls. Not passive, to stop
    // the browser's own zoom.
    $effect(() => {
        const el = scroller;
        if (!el) return;
        const wheel = (e: WheelEvent) => {
            if (!e.ctrlKey) return;
            e.preventDefault();
            void zoomTo(z * (e.deltaY < 0 ? 1.1 : 1 / 1.1), { x: e.clientX, y: e.clientY });
        };
        el.addEventListener('wheel', wheel, { passive: false });
        return () => el.removeEventListener('wheel', wheel);
    });

</script>

<!-- svelte-ignore a11y_click_events_have_key_events -->
<div class="fs nowheel" bind:this={scroller} onscroll={() => (scrolled = scroller?.scrollTop ?? 0)} bind:clientWidth={viewW} bind:clientHeight={viewH} role="presentation" {onclick} {onclickcapture} {ondblclick} {oncontextmenu}>
    {#if top}
        <div class="fs-top" bind:offsetHeight={barH}>{@render top()}</div>
    {/if}
    <div class="fs-stage" bind:this={stage}>
        <div class="fs-sheet" style={sheet}>
            <div class="fs-page" style={page} bind:offsetHeight={pageH} dir="ltr" role="presentation">
                <div class="fs-look" style={look}>
                    {@render children()}
                </div>
            </div>
        </div>
    </div>
</div>

<ZoomButtons zoom={z} fit={width ? tip('Fit its width in the view (Home)') : tip('Its size, as wide as the view (Home)')} onin={() => void zoomIn()} onout={() => void zoomOut()} onfit={() => void zoomTo(null)} />

<style>

    /* The gutter is kept, so a scroll bar coming doesn't narrow the area's width and flow it again. */
    .fs {
        position:        absolute;
        inset:           0;
        overflow:        auto;
        scrollbar-gutter: stable;
    }

    .fs-top {
        position: sticky;
        top:      0;
        left:     0; /* physical: kept over the view as it scrolls sideways. */
        z-index:  var(--z-raised);
    }

    .fs-stage {
        display:    flex;
        box-sizing: border-box;
        width:      max-content;
        min-width:  100%;
        padding:    var(--space-xl);
    }

    .fs-sheet {
        position:     relative;
        flex:         none;
        margin-inline: auto;
        box-shadow:   var(--shadow-md);
    }

    /* The page is scaled from its top left corner, as a sized one is. It's the `page` container
       a grid's Columns on a Phone ask about, as wide as the width chosen, a published page's
       window, so its look, Padding too, is inside it. */
    .fs-page {
        position:         absolute;
        top:              0;
        left:             0; /* physical: scaled from its top left corner. */
        display:          flex;
        flex-direction:   column;
        container:        page / inline-size;
        transform-origin: top left;
    }

    .fs-look {
        position:         relative;
        isolation:        isolate;
        display:          flex;
        flex-direction:   column;
        flex:             1 0 auto;
        box-sizing:       border-box;
        background:       var(--colour-bg-base);
        font-family:      var(--font-family-body);
        font-size:        var(--font-size-xs);
        color:            var(--colour-text-primary);
    }

</style>
