<!-- The Layout Editor's canvas for a fixed-size page
     (docs/editors/layout-editor/pages.md#placing-on-a-page): the page at its size, zoomed (fitted
     at first), drawn as Render Layout draws it (PrintPage.svelte): its Background, its Document
     Template's layer under it, then each component at its place. In Edit mode a component on the
     page is dragged to move it, with the others selected, and resized by its handles, snapped to
     the page's edges and centre and to the others with guides (Ctrl while dragging doesn't snap, as
     Blender's Ctrl turns snapping over); each drag is one undo step, and a click on empty space, on
     the page or around it, selects nothing. A layout without a page size flows on a
     ./FlowSheet.svelte, at the width chosen and zoomed, as tall as the view and growing with what's
     on it. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { setContext, tick } from 'svelte';
    import { setLocalLook } from '#lib/components/chart-look.svelte.ts';
    import { pageEffects, pagePicture, sticky, widgetStyle } from './layout-style.ts';
    import SurfaceEffects from './SurfaceEffects.svelte';
    import { pageLook, templateLook } from './page-look.ts';
    import { drawnLook } from '../sites/page-template.ts';
    import { childrenOf, type LayoutComponent, type LayoutInfo, type PageSize, type WidgetInstance } from './layouts.svelte.ts';
    import { bounds, HANDLES, resize, SNAP_PX, snapMove, snapTargets, type Box, type Guide, type Handle } from './page-geometry.ts';
    import { PAGE_NUMBER, type PageNumber } from './text.ts';
    import { MAX_ZOOM, MIN_ZOOM, ZOOM_STEP as STEP, type PreviewWidth } from './flow-view.ts';
    import FlowSheet from './FlowSheet.svelte';
    import WidgetNode from './WidgetNode.svelte';
    import ZoomButtons from './ZoomButtons.svelte';

    interface Props {
        inst:      WidgetInstance;
        /** The layout, its `components` this page's. */
        w:         LayoutInfo;
        /** Its page size; null for one that flows. */
        size:      PageSize | null;
        /** Its Document Template's instance, drawn under it. */
        template?: WidgetInstance;
        number?:   number;
        count?:    number;
        edit:      boolean;
        marked:    ReadonlySet<string>;
        /** The zoom, view state; null fits the page in the view. */
        zoom:      number | null;
        /** One that flows: the width it's previewed at (./flow-view.ts); null for the area's. */
        width?:    PreviewWidth | null;
        onzoom:    (zoom: number | null) => void;
        onselect:  (id: string | null, e: MouseEvent) => void;
        onmenu:    (e: MouseEvent, id: string) => void;
        /** Components moved or resized on the page: their new places, as one step. */
        onplace:   (boxes: Record<string, Box>, name: string) => void;
    }

    let { inst, w, size, template, number = 1, count = 1, edit, marked, zoom, width = null, onzoom, onselect, onmenu, onplace }: Props = $props();

    setContext<() => PageNumber>(PAGE_NUMBER, () => ({ number, count }));
    // Its charts follow its theme and side, not the window's alone (H70).
    setLocalLook(() => `${look} ${under}`);

    const none: ReadonlySet<string> = new Set();
    let flow = $state<FlowSheet>();

    // ── Zoom ─────────────────────────────────────────────────────────────────

    let scroller = $state<HTMLDivElement>();
    let pageEl = $state<HTMLDivElement>();
    let viewW = $state(0);
    let viewH = $state(0);
    // The stage's padding, var(--space-xl) at Resolution Scale 1, on each side.
    const MARGIN = 64;
    const fit = $derived(size && viewW && viewH ? Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, (viewW - MARGIN) / size.w, (viewH - MARGIN) / size.h)) : 1);
    const z = $derived(size ? (zoom ?? fit) : 1);

    /** Zoom to `next` (null fits), keeping what's under `at` (a point on the screen; the view's
        centre at first) where it is. */
    export async function zoomTo(next: number | null, at?: { x: number; y: number }): Promise<void> {
        if (!size) return flow?.zoomTo(next, at);
        if (!scroller) return;
        const r = scroller.getBoundingClientRect();
        const px = (at?.x ?? r.left + r.width / 2) - r.left;
        const py = (at?.y ?? r.top + r.height / 2) - r.top;
        const before = z;
        const cx = scroller.scrollLeft + px;
        const cy = scroller.scrollTop + py;
        onzoom(next === null ? null : Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, next)));
        await tick();
        const by = z / before;
        scroller.scrollLeft = cx * by - px;
        scroller.scrollTop = cy * by - py;
    }

    export const zoomIn = () => (size ? zoomTo(z * STEP) : flow?.zoomIn());
    export const zoomOut = () => (size ? zoomTo(z / STEP) : flow?.zoomOut());

    // Ctrl and the wheel zoom about the pointer; the wheel alone scrolls. Not passive, to stop
    // the browser's own zoom.
    $effect(() => {
        const el = scroller;
        if (!el) return;
        const wheel = (e: WheelEvent) => {
            if (!e.ctrlKey || !size) return;
            e.preventDefault();
            void zoomTo(z * (e.deltaY < 0 ? 1.1 : 1 / 1.1), { x: e.clientX, y: e.clientY });
        };
        el.addEventListener('wheel', wheel, { passive: false });
        return () => el.removeEventListener('wheel', wheel);
    });

    // ── Moving and resizing ──────────────────────────────────────────────────

    const roots = $derived(childrenOf(w.components, null));

    interface Drag { grab: string; handle: Handle | null; ids: string[]; x: number; y: number; from: Record<string, Box>; moved: boolean; chosen: boolean }
    let drag: Drag | null = null;
    let live = $state<Record<string, Box> | null>(null);
    let guides = $state<Guide[]>([]);
    let swallow = false;

    const boxOf = (c: LayoutComponent): Box | undefined => live?.[c.id] ?? c.box;
    const place = (b: Box) => `left: ${b.x}px; top: ${b.y}px; width: ${b.w}px; height: ${b.h}px`;

    /** The component on the page itself each selected one is, or is in. */
    function rootOf(id: string): string {
        const byId = new Map(w.components.map((c) => [c.id, c]));
        let c = byId.get(id);
        for (let n = 0; c?.parent && n < byId.size; n++) c = byId.get(c.parent);
        return c?.id ?? id;
    }

    /** Where one that flows is on the page, to give it a place as it's dragged. */
    function measured(id: string): Box | undefined {
        const el = pageEl?.querySelector(`[data-root="${CSS.escape(id)}"]`);
        if (!el || !pageEl) return undefined;
        const r = el.getBoundingClientRect();
        const p = pageEl.getBoundingClientRect();
        return { x: (r.left - p.left) / z, y: (r.top - p.top) / z, w: r.width / z, h: r.height / z };
    }

    function down(e: PointerEvent, c: LayoutComponent, handle: Handle | null = null) {
        if (!edit || !size || e.button !== 0 || e.shiftKey || e.ctrlKey || e.metaKey) return;
        if (handle) e.stopPropagation();
        const chosen = [...new Set([...marked].map(rootOf))];
        const ids = handle ? [c.id] : chosen.includes(c.id) ? chosen : [c.id];
        const from: Record<string, Box> = {};
        for (const id of ids) {
            const at = w.components.find((x) => x.id === id);
            const b = at?.box ?? measured(id);
            if (b) from[id] = b;
        }
        if (!Object.keys(from).length) return;
        drag = { grab: c.id, handle, ids: Object.keys(from), x: e.clientX, y: e.clientY, from, moved: false, chosen: chosen.includes(c.id) };
    }

    function move(e: PointerEvent) {
        if (!drag || !size) return;
        if (!drag.moved) {
            if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 3) return;
            drag.moved = true;
            if (!drag.chosen) onselect(drag.grab, e);
        }
        const dx = (e.clientX - drag.x) / z;
        const dy = (e.clientY - drag.y) / z;
        const still = drag.ids;
        const targets = snapTargets(size, roots.filter((c) => c.box && !still.includes(c.id)).map((c) => c.box!));
        const tol = e.ctrlKey || e.metaKey ? 0 : SNAP_PX / z;
        if (drag.handle) {
            const id = drag.ids[0];
            const got = resize(drag.from[id], drag.handle, dx, dy, targets, tol);
            live = { [id]: got.box };
            guides = got.guides;
            return;
        }
        const all = bounds(Object.values(drag.from));
        const s = snapMove({ ...all, x: all.x + dx, y: all.y + dy }, targets, tol);
        const [sx, sy] = [s.box.x - all.x, s.box.y - all.y];
        live = Object.fromEntries(Object.entries(drag.from).map(([id, b]) => [id, { ...b, x: b.x + sx, y: b.y + sy }]));
        guides = s.guides;
    }

    function up() {
        const was = drag;
        drag = null;
        if (was?.moved && live) {
            const n = Object.keys(live).length;
            onplace(live, was.handle ? t('Resize Component') : t(['Move {n} Component', 'Move {n} Components'], { n }));
            // The click that ends a drag isn't a click on what's under it.
            swallow = true;
            setTimeout(() => (swallow = false), 0);
        }
        live = null;
        guides = [];
    }

    function clicked(e: MouseEvent) {
        if (!swallow) return;
        swallow = false;
        e.stopPropagation();
        e.preventDefault();
    }

    const flowing = $derived(roots.filter((c) => !boxOf(c)));
    const placedRoots = $derived(roots.filter((c) => boxOf(c)));
    const sheet = $derived(size ? `width: ${size.w * z}px; height: ${size.h * z}px` : '');
    // With no theme of its own, a site's Page is in its site's, as it's published.
    const look = $derived(`${pageLook(drawnLook(inst.def))} ${widgetStyle((id) => inst.surface(id), true, size ? 'sized' : 'flows')}`);
    const pageStyle = $derived(`${look}; ${size ? `width: ${size.w}px; height: ${size.h}px; transform: scale(${z});` : ''}`);
    const under = $derived(template ? `${templateLook(template.def)} ${widgetStyle((id) => template.surface(id), true, 'sized')}` : '');
    // Its effects over its Background, its template's over the template's (#background-effects).
    const mine = $derived(pageEffects(inst));
    // A flowing page's Fixed picture, kept in the view with its effects (#background).
    const fixed = $derived(size ? null : pagePicture(inst));
    const theirs = $derived(template ? pageEffects(template) : []);
    const handleSize = $derived(8 / z);
    const hair = $derived(1 / z);

</script>

<svelte:window onpointermove={move} onpointerup={up} onpointercancel={up} />

{#snippet layer(from: WidgetInstance, list: LayoutComponent[], own: boolean)}
    {@const top = childrenOf(list, null)}
    {@const flows = own ? flowing : top.filter((c) => !c.box)}
    {#if flows.length}
        <div class="pc-flow" class:is-grow={own && !size}>
            {#each flows as c (c.id)}
                <div class="pc-item" class:is-fill={own && !size && from.prop(c, 'height') === 'fill'} style={sticky((id) => from.prop(c, id)).join('; ')} data-root={c.id} role="presentation" onpointerdown={(e) => own && down(e, c)}>
                    <WidgetNode inst={from} {c} edit={own && edit} marked={own ? marked : none} onselect={own ? onselect : undefined} onmenu={own ? onmenu : undefined} />
                </div>
            {/each}
        </div>
    {/if}
    {#each own ? placedRoots : top.filter((c) => c.box) as c (c.id)}
        {@const b = own ? boxOf(c)! : c.box!}
        <div class="pc-box" data-root={c.id} style={place(b)} role="presentation" onpointerdown={(e) => own && down(e, c)}>
            <WidgetNode inst={from} {c} edit={own && edit} marked={own ? marked : none} onselect={own ? onselect : undefined} onmenu={own ? onmenu : undefined} />
            {#if own && edit && size && marked.has(c.id)}
                {#each HANDLES as h (h)}
                    <div class="pc-handle pc-handle--{h}" style="width: {handleSize}px; height: {handleSize}px; border-width: {hair}px" role="presentation" onpointerdown={(e) => down(e, c, h)} onclick={(e) => e.stopPropagation()}></div>
                {/each}
            {/if}
        </div>
    {/each}
{/snippet}

{#snippet body()}
    {#if mine.length || fixed}<SurfaceEffects layers={mine} picture={fixed} flowing={!size} />{/if}
    {#if template?.def}
        <div class="pc-under" style={under} inert>
            {#if theirs.length}<SurfaceEffects layers={theirs} />{/if}
            {@render layer(template, template.def.components, false)}
        </div>
    {/if}
    {@render layer(inst, w.components, true)}
    {#if edit && !w.components.length}
        <div class="pc-empty">{t('Add components from the toolbar ({toolbar}) or {add}.', { toolbar: t('T', null, 'key'), add: t('Shift+A', null, 'key') })}</div>
    {/if}
    {#each guides as g, i (i)}
        <div class="pc-guide" style={g.axis === 'x' ? `left: ${g.at}px; top: ${g.from}px; width: ${hair}px; height: ${g.to - g.from}px` : `top: ${g.at}px; left: ${g.from}px; height: ${hair}px; width: ${g.to - g.from}px`}></div>
    {/each}
{/snippet}

{#if size}
    <!-- svelte-ignore a11y_click_events_have_key_events -->
    <div class="pc nowheel" bind:this={scroller} bind:clientWidth={viewW} bind:clientHeight={viewH} onclickcapture={clicked} onclick={(e) => edit && onselect(null, e)} role="presentation">
        <div class="pc-stage">
            <div class="pc-sheet" style={sheet}>
                <div class="pc-page" bind:this={pageEl} style={pageStyle} dir="ltr" role="presentation">
                    {@render body()}
                </div>
            </div>
        </div>
    </div>
    <ZoomButtons zoom={z} fit={tip('Fit the page in the view (Home)')} onin={() => void zoomIn()} onout={() => void zoomOut()} onfit={() => void zoomTo(null)} />
{:else}
    <FlowSheet bind:this={flow} {width} {zoom} {onzoom} {look} onclickcapture={clicked} onclick={(e) => edit && onselect(null, e)}>
        {@render body()}
    </FlowSheet>
{/if}

<style>

    .pc {
        position: absolute;
        inset:    0;
        overflow: auto;
    }

    .pc-stage {
        display:    flex;
        box-sizing: border-box;
        width:      max-content;
        min-width:  100%;
        min-height: 100%;
        padding:    var(--space-xl);
    }

    .pc-sheet {
        flex:       none;
        margin:     auto;
        box-shadow: var(--shadow-md);
    }

    /* physical: a page is laid out from its top left corner, as print has it. */
    .pc-page {
        position:         relative;
        box-sizing:       border-box;
        overflow:         hidden;
        transform-origin: top left;
        background:       var(--colour-bg-base);
        font-family:      var(--font-family-body);
        font-size:        var(--font-size-xs);
        color:            var(--colour-text-primary);
    }

    .pc-flow.is-grow { flex: 1 0 auto; }

    /* On a sheet that flows, a component's Height of Fill takes its free space, no less than what's in it. */
    .pc-item.is-fill { flex: 1 0 auto; }

    .pc-under {
        position:       absolute;
        isolation:      isolate;
        inset:          0;
        box-sizing:     border-box;
        font-family:    var(--font-family-body);
        color:          var(--colour-text-primary);
        pointer-events: none;
    }

    .pc-flow {
        position:       relative;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .pc-item, .pc-box {
        display:        flex;
        flex-direction: column;
    }

    .pc-box { position: absolute; }

    .pc-box > :global(.wn), .pc-item > :global(.wn) { flex: 1 1 auto; }

    /* On the box's corners and edges; the page is left to right, so its start is the left. */
    .pc-handle {
        position:     absolute;
        z-index:      var(--z-raised);
        box-sizing:   border-box;
        translate:    -50% -50%;
        border:       solid var(--colour-accent);
        background:   var(--colour-bg-surface);
    }

    .pc-handle--nw { inset-inline-start: 0;    inset-block-start: 0;    cursor: nwse-resize; }
    .pc-handle--n  { inset-inline-start: 50%;  inset-block-start: 0;    cursor: ns-resize; }
    .pc-handle--ne { inset-inline-start: 100%; inset-block-start: 0;    cursor: nesw-resize; }
    .pc-handle--e  { inset-inline-start: 100%; inset-block-start: 50%;  cursor: ew-resize; }
    .pc-handle--se { inset-inline-start: 100%; inset-block-start: 100%; cursor: nwse-resize; }
    .pc-handle--s  { inset-inline-start: 50%;  inset-block-start: 100%; cursor: ns-resize; }
    .pc-handle--sw { inset-inline-start: 0;    inset-block-start: 100%; cursor: nesw-resize; }
    .pc-handle--w  { inset-inline-start: 0;    inset-block-start: 50%;  cursor: ew-resize; }

    .pc-guide {
        position:       absolute;
        z-index:        var(--z-raised);
        background:     var(--colour-feedback-error);
        pointer-events: none;
    }

    .pc-empty {
        padding: var(--space-md);
        color:   var(--colour-text-tertiary);
    }

</style>
