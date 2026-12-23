<!-- The Sequencer's Preview (docs/editors/sequencer.md#the-preview): the frame played to, drawn
     on a canvas the sequence's size, from what `sequence-media.svelte.ts` holds: the video
     channels over black from V1 up, a cross-dissolve's strips both, a proxy's progress while one
     near the playhead is made. It's looked at as the Media Player's frame is (`preview-view.svelte.ts`):
     the wheel zooms about the pointer, Alt+wheel steps frames, a middle-drag pans. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import { drawnScale } from '#lib/utils/drawn_scale.ts';
    import { WHEEL_STEP } from '../image/image-view.ts';
    import type { PreviewView } from './preview-view.svelte.ts';
    import type { SequenceMedia } from './sequence-media.svelte.ts';
    import type { Sequencer } from './sequencer.svelte.ts';

    interface Props {
        sq:      Sequencer;
        media:   SequenceMedia;
        look:    PreviewView;
        /** The canvas drawn on, for the scopes. */
        canvas?: HTMLCanvasElement;
        /** Each frame drawn, for the scopes. */
        ondrawn?: () => void;
        oncontextmenu?: (e: MouseEvent) => void;
    }

    let { sq, media, look, canvas = $bindable(), ondrawn, oncontextmenu }: Props = $props();

    let box = $state<HTMLDivElement>();

    const size = $derived.by(() => {
        void media.changed;
        return sq.info ? media.frameSize(sq.info) : { width: 1920, height: 1080 };
    });

    $effect(() => {
        const info = sq.info;
        const frame = sq.player.frame;
        void media.changed;
        const ctx = canvas?.getContext('2d');
        if (!ctx || !info) return;
        if (ctx.canvas.width !== size.width) ctx.canvas.width = size.width;
        if (ctx.canvas.height !== size.height) ctx.canvas.height = size.height;
        media.draw(ctx, info, frame);
        untrack(() => ondrawn?.());
    });

    $effect(() => {
        if (!box) return;
        // Written a frame later, and only when the size changed: a write inside the callback
        // that moves what's observed is "ResizeObserver loop completed with undelivered notifications".
        let frame = 0;
        const ro = new ResizeObserver(([e]) => {
            const { width, height } = e.contentRect;
            cancelAnimationFrame(frame);
            frame = requestAnimationFrame(() => {
                if (look.box.width !== width || look.box.height !== height) look.box = { width, height };
            });
        });
        ro.observe(box);
        return () => {
            cancelAnimationFrame(frame);
            ro.disconnect();
        };
    });

    /** A point in the Preview from a pointer event, at a canvas window's zoom. */
    function point(e: { clientX: number; clientY: number }) {
        const r = box!.getBoundingClientRect();
        const z = drawnScale(box);
        return { x: (e.clientX - r.left) / z, y: (e.clientY - r.top) / z };
    }

    function wheel(e: WheelEvent) {
        e.preventDefault();
        if (e.altKey) return sq.player.step(e.deltaY < 0 ? 1 : -1);
        look.zoomBy(e.deltaY < 0 ? WHEEL_STEP : 1 / WHEEL_STEP, point(e));
    }

    let pan = $state<{ x: number; y: number } | null>(null);

    function down(e: PointerEvent) {
        if (e.button !== 1) return;
        e.preventDefault();
        box!.setPointerCapture(e.pointerId);
        pan = point(e);
    }

    function move(e: PointerEvent) {
        if (!pan) return;
        const p = point(e);
        look.pan(p.x - pan.x, p.y - pan.y);
        pan = p;
    }

    function up(e: PointerEvent) {
        if (!pan) return;
        box?.releasePointerCapture(e.pointerId);
        pan = null;
    }

</script>

<div
    class="sp"
    class:is-panning={!!pan}
    bind:this={box}
    dir="ltr"
    role="presentation"
    onwheel={wheel}
    onpointerdown={down}
    onpointermove={move}
    onpointerup={up}
    onpointercancel={up}
    onpointerenter={() => (look.hovered = true)}
    onpointerleave={() => (look.hovered = false)}
    {oncontextmenu}
>
    <canvas
        class="sp-canvas"
        class:is-pixelated={(look.shown?.zoom ?? 0) > 1}
        bind:this={canvas}
        style:left="{look.rect?.left ?? 0}px"
        style:top="{look.rect?.top ?? 0}px"
        style:width="{look.rect?.width ?? 0}px"
        style:height="{look.rect?.height ?? 0}px"
        aria-label={t('Preview')}
    ></canvas>
    {#if media.making !== null}
        <div class="sp-note">
            <ProgressBar value={Math.round(media.making * 100)} show_value label={t('Making a proxy to play…')} />
        </div>
    {:else if media.failed}
        <div class="sp-note sp-failed" translate="no">{media.failed}</div>
    {/if}
</div>


<style>

    .sp {
        position:     relative;
        flex:         1;
        min-width:    0;
        min-height:   0;
        overflow:     hidden;
        touch-action: none;
        user-select:  none;
        /* None of its own: the area's background shows round the frame. */
    }

    .sp.is-panning { cursor: grabbing; }

    .sp-canvas {
        position:       absolute;
        background:     #000;
        pointer-events: none;
    }

    .sp-canvas.is-pixelated { image-rendering: pixelated; }

    .sp-note {
        position:      absolute;
        inset-inline:  var(--space-md);
        bottom:        var(--space-md);
        max-width:     20rem;
        margin-inline: auto;
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-md);
        background:    var(--colour-bg-surface);
        font-size:     var(--font-size-xs);
    }

    .sp-failed { color: var(--colour-feedback-error-text); }

</style>
