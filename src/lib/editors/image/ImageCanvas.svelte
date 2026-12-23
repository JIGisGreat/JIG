<!-- The Image Viewer's body (docs/editors/image-viewer.md#looking-at-an-image): the image drawn on
     WebGL2 through the area's view transform (`#lib/colour/gl-picture.ts`), at the area's zoom,
     scrolled to zoom about the pointer and middle-dragged to pan as in the Node Editor, its pixels
     drawn square past 1:1, over a checkerboard where it's transparent, by the channels Display
     Channels picks. A picture is decoded with its alpha straight, so its colour under alpha 0 is
     kept; a floating-point image (an EXR) is drawn from its half floats. Sample (a left-drag)
     shows the pixel under the pointer as stored, before the transform, along the bottom, as
     Blender's does (`#lib/colour/SampleLine.svelte`). Over the image, its
     annotation layers (`./image-annotations.svelte.ts`), drawn and erased with the Annotate tool
     or D, in the image's pixels, so they zoom and pan with it; and while it's marked for Segment,
     its marks (`./marking.svelte.ts`), drawn with Point and Box. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { drawnScale } from '#lib/utils/drawn_scale.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { GlPicture, type PictureSource } from '#lib/colour/gl-picture.ts';
    import SampleLine, { type Sampled } from '#lib/colour/SampleLine.svelte';
    import { imageUrl } from '#lib/graph/images.svelte.ts';
    import StrokesLayer from '#lib/app/annotate/StrokesLayer.svelte';
    import type { ImageAnnotations } from './image-annotations.svelte.ts';
    import MarkLayer from './MarkLayer.svelte';
    import type { MarkEditing } from './marking.svelte.ts';
    import { imageSpace, loadPixels } from './image-space.svelte.ts';
    import { NO_INSETS, type Insets } from '#lib/app/region-insets.ts';
    import { all, half, panned, pixelAt, placed, WHEEL_STEP, zoomed, type Size } from './image-view.ts';

    interface Props {
        area:      AreaLeaf;
        /** The image's reference. */
        ref:       string;
        /** Floating point (an EXR): drawn from its half floats. */
        float?:    boolean;
        /** The image's size, once it's loaded. */
        onsize?:   (size: Size | null) => void;
        onfailed?: () => void;
        oncontextmenu?: (e: MouseEvent) => void;
        annotations?: ImageAnnotations;
        /** Its marks for Segment, while it's being marked. */
        marks?:   MarkEditing | null;
        /** What the toolbar and sidebar cover of the body while they overlap it. */
        inset?:   Insets;
    }

    let { area, ref, float = false, onsize, onfailed, oncontextmenu, annotations, marks = null, inset = NO_INSETS }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = imageSpace(area);

    let box = $state<HTMLDivElement>();
    let canvas = $state<HTMLCanvasElement>();
    let picture: GlPicture | null = null;
    let unsupported = $state(false);
    let view = $state<Size>({ width: 0, height: 0 });
    let image = $state<Size | null>(null);
    /** A floating-point image's values, for Sample, and the reference they're of. */
    let values: { ref: string; width: number; bits: Uint16Array } | null = null;

    $effect(() => {
        if (!canvas) return;
        picture = GlPicture.on(canvas);
        unsupported = !picture;
        return () => {
            picture?.dispose();
            picture = null;
        };
    });

    async function source(r: string, f: boolean): Promise<PictureSource | null> {
        if (f) {
            const got = await loadPixels(r);
            if (!got) return null;
            values = { ref: r, width: got.width, bits: got.values };
            return { kind: 'half', width: got.width, height: got.height, bits: got.values };
        }
        const res = await fetch(imageUrl(r));
        if (!res.ok) return null;
        const bitmap = await createImageBitmap(await res.blob(), { premultiplyAlpha: 'none', imageOrientation: 'from-image' });
        return { kind: 'bitmap', bitmap };
    }

    // A new picture: decoded, put on the GPU, and its size learnt.
    $effect(() => {
        const r = ref;
        const f = float;
        if (!canvas) return;
        let gone = false;
        untrack(() => {
            image = null;
            values = null;
            onsize?.(null);
        });
        void source(r, f).then(async (got) => {
            if (gone || !picture) return got?.kind === 'bitmap' && got.bitmap.close();
            if (!got) return onfailed?.();
            await picture.set(got);
            if (gone) return;
            image = { width: picture.width, height: picture.height };
            onsize?.(image);
        }).catch(() => !gone && onfailed?.());
        return () => { gone = true; };
    });

    $effect(() => {
        if (!box) return;
        const ro = new ResizeObserver(([e]) => (view = { width: e.contentRect.width, height: e.contentRect.height }));
        ro.observe(box);
        return () => ro.disconnect();
    });

    /** The view as drawn: Home's while the area has no zoom of its own. */
    const shown = $derived(image && view.width ? (space.zoom === null ? all(image, view, inset) : { zoom: space.zoom, x: space.x, y: space.y }) : null);
    const rect = $derived(shown && image ? placed(shown, image, view) : null);
    const settings = $derived({ view: space.view, exposure: space.exposure, gamma: space.gamma });

    // Drawn again whenever the view, the transform or the channels change: one draw on the GPU.
    $effect(() => {
        if (!rect || !shown || !picture) return;
        picture.draw({
            rect, width: view.width, height: view.height, scale: window.devicePixelRatio * drawnScale(box),
            settings, channels: space.channels, pixelated: shown.zoom > 1
        });
    });

    // The Annotate tool's surface: the image's pixels, Y from the bottom.
    $effect(() => {
        const notes = annotations;
        if (!notes) return;
        notes.view = {
            at: pixelOf,
            scale: () => (shown?.zoom ?? 1) * drawnScale(box),
            capture: (e) => box?.setPointerCapture(e.pointerId)
        };
        return () => { notes.view = null; };
    });

    // Point and Box's surface, the same pixels.
    $effect(() => {
        const m = marks;
        if (!m) return;
        m.view = {
            at: pixelOf,
            scale: () => (shown?.zoom ?? 1) * drawnScale(box)
        };
        return () => { m.view = null; };
    });

    /** A pointer's place in the image's pixels, Y from the bottom. */
    function pixelOf(e: { clientX: number; clientY: number }) {
        const p = point(e);
        if (!rect || !shown || !image) return { x: 0, y: 0 };
        return { x: (p.x - rect.left) / shown.zoom, y: image.height - (p.y - rect.top) / shown.zoom };
    }

    function set(v: { zoom: number; x: number; y: number }) {
        space.zoom = v.zoom;
        space.x = v.x;
        space.y = v.y;
    }

    /** A point in the view from a pointer event, at a canvas window's zoom. */
    function point(e: { clientX: number; clientY: number }) {
        const r = box!.getBoundingClientRect();
        const z = drawnScale(box);
        return { x: (e.clientX - r.left) / z, y: (e.clientY - r.top) / z };
    }

    function wheel(e: WheelEvent) {
        if (!shown) return;
        e.preventDefault();
        const step = e.deltaY < 0 ? WHEEL_STEP : 1 / WHEEL_STEP;
        set(zoomed(shown, shown.zoom * step, view, point(e)));
    }

    // ── Dragging: middle pans, left samples ──────────────────────────────────

    let drag = $state<{ kind: 'pan' | 'sample'; x: number; y: number } | null>(null);
    /** The pixel sampled: eight bits a channel, or a float's values as stored. */
    let sample = $state<Sampled | null>(null);

    function read(e: PointerEvent) {
        if (!shown || !image || !picture) return;
        const p = pixelAt(shown, image, view, point(e));
        if (!p) return void (sample = null);
        const at = (p.y * (values?.width ?? 0) + p.x) * 4;
        const stored = float && values?.ref === ref ? [...values.bits.subarray(at, at + 4)].map(half) : null;
        sample = { x: p.x, y: image.height - 1 - p.y, bytes: stored ? null : picture.byteAt(p.x, p.y), values: stored };
    }

    function down(e: PointerEvent) {
        // D held, or an annotate tool, draws as ever; Point and Box take the rest.
        if (shown && !annotations?.annotating.drawing && marks?.down(e)) {
            box!.setPointerCapture(e.pointerId);
            return;
        }
        if (shown && e.button !== 1 && annotations?.annotating.down(e)) return;
        if (!shown || (e.button !== 0 && e.button !== 1)) return;
        e.preventDefault();
        box!.setPointerCapture(e.pointerId);
        const p = point(e);
        drag = { kind: e.button === 1 ? 'pan' : 'sample', x: p.x, y: p.y };
        if (drag.kind === 'sample') read(e);
    }

    function move(e: PointerEvent) {
        if (marks?.move(e)) return;
        if (annotations?.annotating.move(e)) return;
        if (!drag || !shown) return;
        if (drag.kind === 'sample') return read(e);
        const p = point(e);
        set(panned(shown, p.x - drag.x, p.y - drag.y));
        drag.x = p.x;
        drag.y = p.y;
    }

    function up(e: PointerEvent) {
        if (marks?.up()) return void box?.releasePointerCapture(e.pointerId);
        if (annotations?.annotating.up(e)) return;
        if (!drag) return;
        box?.releasePointerCapture(e.pointerId);
        drag = null;
        sample = null;
    }

</script>

<div
    class="ic"
    class:is-panning={!!drag && drag.kind === 'pan'}
    bind:this={box}
    dir="ltr"
    role="presentation"
    onwheel={wheel}
    onpointerdown={down}
    onpointermove={move}
    onpointerup={up}
    onpointercancel={up}
    oncontextmenu={(e) => { if (!annotations?.annotating.contextmenu(e)) oncontextmenu?.(e); }}
>
    {#if rect && space.channels === 'colour_alpha'}
        <div class="ic-checker" style:left="{rect.left}px" style:top="{rect.top}px" style:width="{rect.width}px" style:height="{rect.height}px"></div>
    {/if}
    <canvas class="ic-canvas" bind:this={canvas} data-ref={ref}></canvas>
    {#if annotations && rect && shown && image}
        {@const live = annotations.annotating.shown}
        <div class="ic-notes" style:left="{rect.left}px" style:top="{rect.top}px">
            {#each annotations.layers as layer (layer.name)}
                {#if !layer.hidden}
                    <StrokesLayer strokes={layer.strokes} drawing={null} u={shown.zoom} height={image.height} colour={layer.colour} thickness={layer.thickness} opacity={layer.opacity} />
                {/if}
            {/each}
            {#if live}
                <StrokesLayer strokes={[]} drawing={live} u={shown.zoom} height={image.height} />
            {/if}
        </div>
    {/if}
    {#if marks?.marks && rect && shown && image}
        <div class="ic-notes" style:left="{rect.left}px" style:top="{rect.top}px">
            <MarkLayer marks={marks.marks} dragging={marks.dragging} u={shown.zoom} width={image.width} height={image.height} />
        </div>
        <div class="ic-marking">{t('Click to include what’s under the pointer, Ctrl+click to leave it out, or drag a box round it. Right-click a mark to delete it.')}</div>
    {/if}
    {#if unsupported}
        <div class="ic-note">{t('This browser can’t draw images: it has no WebGL2.')}</div>
    {/if}

    {#if sample}
        <SampleLine {sample} {settings} />
    {/if}
</div>


<style>

    .ic {
        position:     absolute;
        inset:        0;
        overflow:     hidden;
        cursor:       crosshair;
        touch-action: none;
        user-select:  none;
    }

    .ic.is-panning { cursor: grabbing; }

    /* The events are the area's, so what's under the canvas (the checkerboard) is what's hit. */
    .ic-canvas {
        position:       absolute;
        inset:          0;
        width:          100%;
        height:         100%;
        pointer-events: none;
    }

    /* Transparency over a checkerboard, as Blender's, behind the canvas. */
    .ic-checker {
        position:         absolute;
        background-color: var(--colour-bg-surface-raised);
        background-image:
            linear-gradient(45deg, var(--colour-bg-subtle) 25%, transparent 25%, transparent 75%, var(--colour-bg-subtle) 75%),
            linear-gradient(45deg, var(--colour-bg-subtle) 25%, transparent 25%, transparent 75%, var(--colour-bg-subtle) 75%);
        background-position: 0 0, 0.5rem 0.5rem;
        background-size:     1rem 1rem;
    }

    .ic-notes {
        position:       absolute;
        pointer-events: none;
    }

    .ic-marking {
        position:          absolute;
        inset-block-start: var(--space-xs);
        inset-inline:      var(--space-xs);
        padding:           var(--space-3xs) var(--space-sm);
        border-radius:     var(--radius-sm);
        background:        var(--colour-bg-surface-raised);
        color:             var(--colour-text-secondary);
        font-size:         var(--font-size-xs);
        text-align:        center;
        pointer-events:    none;
    }

    .ic-note {
        position:   absolute;
        inset:      0;
        display:    grid;
        place-items: center;
        color:      var(--colour-text-secondary);
        font-size:  var(--font-size-sm);
    }

</style>
