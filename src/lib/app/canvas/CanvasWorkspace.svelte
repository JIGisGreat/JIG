<!-- A canvas workspace (docs/editors/window/canvases.md): its windows on a plane, each a
     tiled layout, panned and zoomed as Miro's board is. The plane is one transformed element, so
     panning moves it alone; the view is written to the layout once a gesture settles. Windows are
     arranged a drag at a time (./arrange.svelte.ts) and joined at an edge (./dock.ts); an area
     dragged out onto the plane becomes one (./plane.ts), as does a widget from the Resource Manager
     (./widget-drop.ts), and the toolbar's entries land where they're let go (./add-menu.ts). Notes,
     texts and pictures share one stack with the windows, frames behind them (./notes.svelte.ts,
     ./text.svelte.ts, ./pictures.svelte.ts, ./picture-drop.ts, ./frames.svelte.ts, ./stack.ts), and
     annotations lie just under the backmost window they touch (./annotations.svelte.ts). Well
     out of view, windows and notes aren't drawn, and zoomed far out windows are outlines
     (OUTLINE_ZOOM). Its header, toolbar and sidebar: ./CanvasChrome.svelte. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import WindowsLayer from './WindowsLayer.svelte';
    import NotesLayer from './NotesLayer.svelte';
    import Guides from './Guides.svelte';
    import CanvasControls from './CanvasControls.svelte';
    import CanvasChrome from './CanvasChrome.svelte';
    import PlaneBackground from './PlaneBackground.svelte';
    import { canvasMenus, selectItems } from './header-menus.ts';
    import StrokesLayer from '../annotate/StrokesLayer.svelte';
    import { canvasAnnotating, clearAnnotations, strokeRects } from './annotations.svelte.ts';
    import { layout, type Canvas, type CanvasView, type CanvasWindow, type Workspace } from '../layout.svelte.ts';
    import { interfacePrefs, viewFor } from '../interface.svelte.ts';
    import { openContextMenu } from '../context-menu.svelte.ts';
    import { editable } from '../editable.ts';
    import { provideCanvasZoom } from './zoom.svelte.ts';
    import { canvasArea, canvasSpace, setCanvasView } from './canvas.svelte.ts';
    import { layers, stackOf } from './stack.ts';
    import { orderKey, setOrder } from './order.svelte.ts';
    import { addNote, deleteNotes } from './notes.svelte.ts';
    import { addText } from './text.svelte.ts';
    import { addFrame, goToFrameItems, removeFromFrames } from './frames.svelte.ts';
    import { planeMenu } from './menus.ts';
    import { planeKey, regionKey } from './keys.ts';
    import { Arrange } from './arrange.svelte.ts';
    import { Pan } from './pan.svelte.ts';
    import { addDrop, addMenu } from './add-menu.ts';
    import { widgetDrop } from './widget-drop.ts';
    import { pictureDrop } from './picture-drop.ts';
    import { dragLabelOf } from '#lib/utils/drag_image.ts';
    import { overlayOpen } from '#lib/utils/overlay_open.ts';
    import { providePlane } from './plane.ts';
    import { NearWindows } from './near-windows.svelte.ts';
    import { canvasWheel } from './wheel.ts';
    import { DRAWN_MARGIN, OUTLINE_ZOOM, ZOOM_STEP, fitWindows, gridGap, meets, origin, panBy, shownRect, toPlane, zoomAt, type Point } from './view.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        ws:     Workspace;
        canvas: Canvas;
    }

    let { ws, canvas }: Props = $props();

    // The canvas never changes: Window.svelte remakes this per workspace.
    // svelte-ignore state_referenced_locally
    const leaf = canvasArea(canvas);

    /** How long after the last change a zoom or pan counts as settled. */
    const SETTLE_MS = 150;

    let el = $state<HTMLDivElement>();
    let w = $state(0);
    let h = $state(0);
    // The view as it's drawn, ahead of the layout's while a gesture is under way.
    let view = $state<CanvasView>(untrack(() => ({ ...canvas.view })));
    let settled = $state(untrack(() => canvas.view.zoom));
    let written: CanvasView = untrack(() => ({ ...canvas.view }));
    let timer: ReturnType<typeof setTimeout> | undefined;

    const u = $derived(interfacePrefs.ui_scale);
    const size = $derived({ w, h });
    const at = $derived(origin(view, size, u));
    const gap = $derived(gridGap(view.zoom, u));

    // A maximized window fills the view at 100%, the others kept where they are, unseen.
    const max = $derived(canvas.maximized ? canvas.windows.find((win) => win.id === canvas.maximized) : undefined);

    provideCanvasZoom({ get settled() { return max ? 1 : settled; } });

    // One stack, back to front, its z-indexes (./stack.ts).
    const stack = $derived(stackOf(canvas));
    const z = $derived(layers(canvas, stack, strokeRects(canvas)));

    // Drawn in a steady order (./WindowsLayer.svelte), only what's in view or near it (a maximized
    // window always), what's only near a frame at a time (./near-windows.svelte.ts), and zoomed far
    // out as outlines, all at once: at once going out, so editors aren't drawn only to be taken
    // away, and once the zoom settles coming back in.
    const drawn = $derived([...canvas.windows].sort((a, b) => (a.id < b.id ? -1 : 1)));
    const shown = $derived(shownRect(view, size, u));
    const near = $derived(shownRect(view, size, u, DRAWN_MARGIN));
    const nearing = new NearWindows(() => drawn.filter((win) => win === max || meets(near, win, view.zoom)), (win) => win === max || outlined || meets(shown, win, view.zoom));
    const notes = $derived(canvas.notes ?? []);
    const shown_notes = $derived(max ? [] : notes.filter((n) => meets(near, n, view.zoom)));
    const outlined = $derived(Math.min(settled, view.zoom) < OUTLINE_ZOOM);

    const arrange = new Arrange({
        canvas: () => canvas,
        el: () => el,
        scale: () => view.zoom * u,
        origin: () => at,
        local,
        ws: () => ws
    });

    const annotating = canvasAnnotating({ ws: () => ws, canvas: () => canvas, el: () => el, scale: () => view.zoom * u, at: (e) => toPlane(view, size, u, local(e)) });

    /** The note being written in. */
    let writing = $state<string | null>(null);

    // An area's corner dragged out of a window onto the plane is let go here.
    $effect(() => {
        const node = el;
        if (!node) return;
        return providePlane({
            ws, el: node,
            scale: () => view.zoom * u,
            toPlane: (x, y) => {
                const r = node.getBoundingClientRect();
                return toPlane(view, size, u, { x: x - r.left, y: y - r.top });
            }
        });
    });

    // A view set from elsewhere (Show, an undo of the layout) is drawn.
    $effect(() => {
        const v = { ...canvas.view };
        if (v.x === written.x && v.y === written.y && v.zoom === written.zoom) return;
        untrack(() => {
            written = v;
            view = { ...v };
            settled = v.zoom;
        });
    });

    /** Draw a view now, and keep it once it settles. */
    function show(next: CanvasView) {
        view = next;
        clearTimeout(timer);
        timer = setTimeout(() => {
            settled = view.zoom;
            written = { ...view };
            setCanvasView(canvas, written);
        }, SETTLE_MS);
    }

    function local(e: { clientX: number; clientY: number }): Point {
        const r = el!.getBoundingClientRect();
        return { x: e.clientX - r.left, y: e.clientY - r.top };
    }

    const middle = (): Point => ({ x: w / 2, y: h / 2 });
    /** Over a window's editors: a title bar or an edge is the plane's. */
    const inWindow = (target: EventTarget | null) => !!(target as Element | null)?.closest?.('[data-canvas-body]');
    const onPlane = (target: EventTarget | null) => !(target as Element | null)?.closest?.('[data-canvas-window], [data-canvas-note], .win-chrome');
    /** On the plane or a note, where annotations are drawn. */
    const drawable = (target: EventTarget | null) => !(target as Element | null)?.closest?.('[data-canvas-window], .win-chrome');

    function zoomTo(zoom: number, about: Point = middle()) {
        show(zoomAt(view, size, u, about, zoom));
    }

    function zoomToFit() {
        show(fitWindows([...canvas.windows, ...notes, ...strokeRects(canvas)], size, u));
    }

    // The wheel zooms, or pans with a trackpad (./wheel.ts); over the minimap, about the view's middle.
    const onMinimap = (target: EventTarget | null) => !!(target as Element | null)?.closest?.('[data-minimap]');
    $effect(() => {
        const node = el;
        if (!node) return;
        return canvasWheel(node, { off: () => !!max, inWindow, pan: (dx, dy) => show(panBy(view, u, dx, dy)), zoom: (f, e) => zoomTo(view.zoom * f, onMinimap(e.target) ? middle() : local(e)) });
    });

    // ── Pressing: panning (./pan.svelte.ts), annotating, or a box from the empty plane ──

    const pan = new Pan({ el: () => el, inWindow, by: (dx, dy) => show(panBy(view, u, dx, dy)) });

    function down(e: PointerEvent) {
        if (max) return;
        // A press on the plane is done typing, in a note or the toolbar's search, so its keys are the
        // canvas's again (181c): the press keeps the focus where it was. A drag a note's field starts
        // keeps it, and so does what a window's editors have.
        const active = document.activeElement as HTMLElement | null;
        if (!inWindow(e.target) && editable(active) && !active!.closest('[data-canvas-body]') && !(e.target as Element).closest('.cn-field')) active!.blur();
        if (pan.down(e) || (drawable(e.target) && annotating.down(e))) return;
        if (e.button === 0 && onPlane(e.target)) arrange.startBox(e);
    }

    function move(e: PointerEvent) {
        pointer = local(e);
        if (!annotating.move(e) && !arrange.move(e)) pan.move(e);
    }

    function up(e: PointerEvent) {
        if (!annotating.up(e) && !arrange.up(e)) pan.up(e);
    }

    // ── Keys ─────────────────────────────────────────────────────────────────
    // Space is held for panning unless something is being typed. Over empty space, the canvas's
    // own (./keys.ts).

    let over_plane = $state(false);
    let pointer: Point | null = null;

    function keydown(e: KeyboardEvent) {
        if (editable(e.target) || max) return;
        if (annotating.keydown(e, over_plane)) return;
        if (e.key === 'Escape' && (arrange.cancel() || (over_plane && arrange.selected.length && !overlayOpen()))) {
            arrange.selected = [];
            return;
        }
        if (e.key === ' ' && !e.ctrlKey && !e.metaKey && !e.altKey && !e.repeat && over()) {
            pan.space = true;
            return;
        }
        if (layout.hovered === leaf.id && regionKey(e, canvasSpace(leaf))) return;
        if (!over_plane || !pointer) return;
        const how = orderKey(e);
        if (how) { e.preventDefault(); if (arrange.selected.length) setOrder(ws, arrange.selected, how); return; }
        const p = pointer;
        planeKey(e, {
            remove: () => {
                const gone = arrange.selected.filter((id) => notes.some((n) => n.id === id));
                if (gone.length) deleteNotes(ws, gone);
                arrange.selected = arrange.selected.filter((id) => !gone.includes(id));
                return gone.length > 0;
            },
            note: () => newNote(p),
            text: () => newNote(p, 'text'),
            frame: () => (arrange.selected.length ? newNote(p, 'frame') : false), unframe: () => removeFromFrames(ws, arrange.selected),
            fit: zoomToFit,
            actual: () => zoomTo(1),
            add: () => {
                const r = el!.getBoundingClientRect();
                openContextMenu(r.left + p.x, r.top + p.y, addItems(() => p), t('Add'), true);
            },
            select: (how) => arrange.select(how)
        });
    }

    function keyup(e: KeyboardEvent) {
        annotating.keyup(e);
        if (e.key === ' ') pan.space = false;
    }

    /** The pointer is over the canvas, a window or the empty plane. */
    let inside = false;
    const over = () => inside;

    function pointerover(e: PointerEvent) {
        inside = true;
        over_plane = !inWindow(e.target);
    }

    // ── Right-click on the empty plane ──────────────────────────────────────

    /** Add: a note, a text or a frame, or a window of an editor or a workspace's layout, where the pointer is. */
    const addItems = (p: () => Point) => addMenu(canvas, () => toPlane(view, size, u, p()), (win) => { arrange.selected = [win.id]; },
        (text) => newNote(p(), text ? 'text' : 'note'), () => pictures.choose(toPlane(view, size, u, p())), () => newNote(p(), 'frame'));

    /** A note, a text or a frame (round what's selected) where the pointer is, selected, to write in or name. */
    function newNote(p: Point, kind: 'note' | 'text' | 'frame' = 'note') {
        const at = toPlane(view, size, u, p);
        const note = kind === 'text' ? addText(ws, at) : kind === 'frame' ? addFrame(ws, at, arrange.selected) : addNote(ws, at);
        if (!note) return;
        arrange.selected = [note.id];
        writing = note.id;
    }

    const drops = widgetDrop({ canvas: () => canvas, onPlane, at: (e) => toPlane(view, size, u, local(e)), added: (win) => { arrange.selected = [win.id]; } });
    const adds = addDrop({ onPlane, items: (e) => { const p = local(e); return addItems(() => p); } });
    const pictures = pictureDrop({ ws: () => ws, onPlane, at: (e) => toPlane(view, size, u, local(e)), room: () => ({ w: w / (view.zoom * u), h: h / (view.zoom * u) }), placed: (ids) => { arrange.selected = ids; } });

    function paste(e: ClipboardEvent) {
        if (max || !over_plane || !pointer || editable(e.target)) return;
        pictures.paste(e, toPlane(view, size, u, pointer));
    }

    const menus = () => canvasMenus({
        area: leaf, canvas, add: () => addItems(middle), select: (how) => arrange.select(how), fit: zoomToFit, actual: () => zoomTo(1),
        zoomIn: () => zoomTo(view.zoom * ZOOM_STEP), zoomOut: () => zoomTo(view.zoom / ZOOM_STEP), frames: () => goToFrameItems(canvas, goToFrame), hidden: !!max, ws
    });

    /** Go to a frame (View › Go to Frame, the sidebar): selected alone and fitted in the view. */
    function goToFrame(id: string) {
        const f = notes.find((n) => n.id === id);
        if (!f || max) return;
        arrange.selected = [id];
        show(fitWindows([f], size, u));
    }

    function contextmenu(e: MouseEvent) {
        if (max || e.defaultPrevented || !onPlane(e.target) || e.shiftKey || e.ctrlKey || e.metaKey) return;
        e.preventDefault();
        const p = local(e);
        openContextMenu(e.clientX, e.clientY, planeMenu({
            add: addItems(() => p),
            select: selectItems((how) => arrange.select(how)),
            clear: canvas.strokes?.length ? () => clearAnnotations(ws) : undefined,
            fit: zoomToFit,
            actual: () => zoomTo(1, p),
            zoomIn: () => zoomTo(view.zoom * ZOOM_STEP, p),
            zoomOut: () => zoomTo(view.zoom / ZOOM_STEP, p)
        }), t('Canvas'));
    }

</script>

<svelte:window onkeydown={keydown} onkeyup={keyup} onpaste={paste} onblur={() => { pan.space = false; annotating.blur(); }} />

<CanvasChrome area={leaf} {canvas} {menus} {annotating} add={() => addItems(middle)} maximized={!!max} ongoto={goToFrame} selected={arrange.selected}>
    <div
        class="cw"
        class:cw--space={pan.space}
        class:cw--panning={pan.panning}
        class:cw--draw={annotating.drawing}
        dir="ltr"
        role="application"
        aria-label={t('Canvas')}
        bind:this={el}
        bind:clientWidth={w}
        bind:clientHeight={h}
        onpointerdowncapture={down}
        onpointermove={move}
        onpointerup={up}
        onpointercancel={up}
        onpointerover={pointerover}
        onpointerleave={() => { inside = false; over_plane = false; }}
        oncontextmenucapture={(e) => drawable(e.target) && annotating.contextmenu(e)}
        oncontextmenu={contextmenu}
        ondragstartcapture={(e) => !max && dragLabelOf(e)}
        ondragover={(e) => { drops.over(e); adds.over(e); pictures.over(e); }}
        ondrop={(e) => { drops.drop(e); adds.drop(e); pictures.drop(e); }}
    >
        <PlaneBackground area={leaf} {gap} {at} />
        <div class="cw-plane" class:is-max={!!max} style:--k={1 / view.zoom} style:transform={max ? null : `translate(${at.x}px, ${at.y}px) scale(${view.zoom})`}>
            <NotesLayer {ws} {canvas} {arrange} shown={shown_notes} z={z.z} {u} bind:writing />
            {#if !max}
                <StrokesLayer strokes={canvas.strokes ?? []} drawing={annotating.shown} {u} z={z.strokes} />
            {/if}
            <WindowsLayer {ws} {canvas} {arrange} shown={nearing.shown} z={z.z} {max} zoom={view.zoom} {u} {outlined} />
            <Guides guides={arrange.guides} dock={arrange.docked} {u} z={z.top} />
        </div>

        {#if arrange.box}
            <div class="select-box" style:inset-inline-start="{arrange.box.x0}px" style:inset-block-start="{arrange.box.y0}px" style:width="{arrange.box.x1 - arrange.box.x0}px" style:height="{arrange.box.y1 - arrange.box.y0}px"></div>
        {/if}

        <CanvasControls
            {canvas}
            zoom={view.zoom}
            {shown}
            selected={arrange.selected}
            minimap={!!viewFor(leaf).minimap}
            hidden={!!max}
            onzoom={(z) => zoomTo(z)}
            onfit={zoomToFit}
            onpan={(p) => show({ ...view, x: p.x, y: p.y })}
        />
    </div>
</CanvasChrome>

<style>

    /* The editors' colour, as every other area's (ea6f). */
    .cw {
        position:         relative;
        flex:             1;
        min-width:        0;
        min-height:       0;
        overflow:         hidden;
        background-color: var(--colour-bg-base);
        touch-action:     none;
    }

    .cw--space         { cursor: grab; }
    .cw--draw          { cursor: crosshair; }
    .cw--draw :global([data-canvas-note]) { cursor: inherit; }
    .cw--draw :global([data-canvas-window]) { cursor: auto; }
    .cw--panning       { cursor: grabbing; }
    .cw--space .cw-plane,
    .cw--panning .cw-plane { pointer-events: none; }

    .cw-plane {
        position:         absolute;
        inset-block-start: 0;
        inset-inline-start: 0;
        transform-origin: 0 0;
        will-change:      transform;
    }

    .cw-plane.is-max { inset: 0; }

    /* The title bar's height, at any zoom: `BAR` in ./view.ts, in rem so it follows the
       Resolution Scale. */
    .cw { --cw-bar: 1.75rem; }

</style>
