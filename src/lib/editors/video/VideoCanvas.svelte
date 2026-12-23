<!-- The Media Player's body (docs/editors/video-player.md#looking-at-it): a `<video>` played out of
     sight, each frame it shows put on the GPU and drawn through the area's view transform and
     Display Channels by `#lib/colour/gl-picture.ts`, at the area's zoom, as the Image Viewer
     draws a picture (`../image/image-view.ts`): the wheel zooms about the pointer, Alt+wheel
     steps frames as Blender's does, a middle-drag pans and a left-drag samples the frame shown.
     Sound alone is played the same way, with nothing to draw. The video's volume, speed and loop
     are the area's, the loop the player's own while In or Out is set. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { drawnScale } from '#lib/utils/drawn_scale.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { GlPicture } from '#lib/colour/gl-picture.ts';
    import SampleLine, { type Sampled } from '#lib/colour/SampleLine.svelte';
    import { all, panned, pixelAt, placed, WHEEL_STEP, zoomed, type Size } from '../image/image-view.ts';
    import type { Player } from './player.svelte.ts';
    import { videoSpace } from './video-space.svelte.ts';
    import { heardAt, letGo } from '#lib/state/master-volume.ts';

    interface Props {
        area:      AreaLeaf;
        src:       string;
        player:    Player;
        /** Whether there's a picture: sound alone has none. */
        video:     boolean;
        /** Where to start, in seconds: where the area was. */
        start?:    number;
        onsize?:   (size: Size | null) => void;
        onfailed?: (why: string) => void;
        oncontextmenu?: (e: MouseEvent) => void;
        /** Each frame drawn, for the scopes. */
        onframe?:  () => void;
    }

    let { area, src, player, video: has_video, start = 0, onsize, onfailed, oncontextmenu, onframe }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = videoSpace(area);

    let box = $state<HTMLDivElement>();
    let canvas = $state<HTMLCanvasElement>();
    let element = $state<HTMLVideoElement>();
    let picture: GlPicture | null = null;
    let unsupported = $state(false);
    let view = $state<Size>({ width: 0, height: 0 });
    let image = $state<Size | null>(null);

    $effect(() => {
        if (!canvas) return;
        picture = GlPicture.on(canvas);
        unsupported = !picture;
        return () => {
            picture?.dispose();
            picture = null;
        };
    });

    $effect(() => {
        const v = element;
        if (!v) return;
        return player.attach(v);
    });

    // The media: loaded, its first frame put on the GPU, its size learnt, played from `start`.
    $effect(() => {
        const v = element;
        const s = src;
        if (!v) return;
        const from = untrack(() => start);
        image = null;
        untrack(() => onsize?.(null));
        const loaded = () => {
            if (from > 0 && from < v.duration) v.currentTime = from;
            if (!v.videoWidth || !picture) return;
            void picture.set({ kind: 'video', video: v }).then(() => {
                image = { width: v.videoWidth, height: v.videoHeight };
                onsize?.(image);
                picture?.frame();
            });
        };
        const failed = () => onfailed?.(v.error?.message || t('The browser couldn’t play it.'));
        v.addEventListener('loadeddata', loaded, { once: true });
        v.addEventListener('error', failed);
        v.src = s;
        v.load();
        return () => {
            v.removeEventListener('loadeddata', loaded);
            v.removeEventListener('error', failed);
            v.pause();
            v.removeAttribute('src');
            v.load();
        };
    });

    // Each frame shown: put on the GPU and drawn, its time the frame shown. Where the browser
    // can't say when a frame is shown, each animation frame while it plays.
    $effect(() => {
        const v = element;
        if (!v) return;
        let gone = false;
        let id = 0;
        const drew = (time: number) => {
            picture?.frame();
            player.shown(time);
            onframe?.();
        };
        const frames = 'requestVideoFrameCallback' in HTMLVideoElement.prototype;
        if (frames) {
            const tick = (_: number, meta: VideoFrameCallbackMetadata) => {
                if (gone) return;
                // Some browsers count a loop played again on past the end: the element's time then.
                drew(Math.abs(meta.mediaTime - v.currentTime) > 2 / player.rate ? v.currentTime : meta.mediaTime);
                id = v.requestVideoFrameCallback(tick);
            };
            id = v.requestVideoFrameCallback(tick);
        } else {
            const tick = () => {
                if (gone) return;
                if (!v.paused) drew(v.currentTime);
                id = requestAnimationFrame(tick);
            };
            id = requestAnimationFrame(tick);
        }
        const seeked = () => drew(v.currentTime);
        v.addEventListener('seeked', seeked);
        return () => {
            gone = true;
            v.removeEventListener('seeked', seeked);
            if (frames) v.cancelVideoFrameCallback(id);
            else cancelAnimationFrame(id);
        };
    });

    // How it sounds and plays: the area's.
    $effect(() => {
        const v = element;
        if (!v) return;
        v.muted = space.muted;
        v.playbackRate = space.speed;
        // In or Out set, the player loops between them itself.
        v.loop = space.loop && !player.range;
    });

    // Its volume under the master's, followed as either changes
    // (docs/editors/window/tray.md#sounds).
    $effect(() => {
        const v = element;
        if (!v) return;
        heardAt(v, space.volume);
        return () => letGo(v);
    });

    $effect(() => {
        if (!box) return;
        const ro = new ResizeObserver(([e]) => (view = { width: e.contentRect.width, height: e.contentRect.height }));
        ro.observe(box);
        return () => ro.disconnect();
    });

    /** The view as drawn: Home's while the area has no zoom of its own. */
    const shown = $derived(image && view.width ? (space.zoom === null ? all(image, view) : { zoom: space.zoom, x: space.x, y: space.y }) : null);
    const rect = $derived(shown && image ? placed(shown, image, view) : null);
    const settings = $derived({ view: space.view, exposure: space.exposure, gamma: space.gamma });

    $effect(() => {
        if (!rect || !shown || !picture) return;
        picture.draw({
            rect, width: view.width, height: view.height, scale: window.devicePixelRatio * drawnScale(box),
            settings, channels: space.channels, pixelated: shown.zoom > 1
        });
    });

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
        e.preventDefault();
        if (e.altKey) return player.step(e.deltaY < 0 ? 1 : -1);
        if (!shown) return;
        const step = e.deltaY < 0 ? WHEEL_STEP : 1 / WHEEL_STEP;
        set(zoomed(shown, shown.zoom * step, view, point(e)));
    }

    // ── Dragging: middle pans, left samples ──────────────────────────────────

    let drag = $state<{ kind: 'pan' | 'sample'; x: number; y: number } | null>(null);
    let sample = $state<Sampled | null>(null);

    function read(e: PointerEvent) {
        if (!shown || !image || !picture) return;
        const p = pixelAt(shown, image, view, point(e));
        sample = p ? { x: p.x, y: image.height - 1 - p.y, bytes: picture.byteAt(p.x, p.y), values: null } : null;
    }

    function down(e: PointerEvent) {
        if (!shown || (e.button !== 0 && e.button !== 1)) return;
        e.preventDefault();
        box!.setPointerCapture(e.pointerId);
        const p = point(e);
        drag = { kind: e.button === 1 ? 'pan' : 'sample', x: p.x, y: p.y };
        if (drag.kind === 'sample') read(e);
    }

    function move(e: PointerEvent) {
        if (!drag || !shown) return;
        if (drag.kind === 'sample') return read(e);
        const p = point(e);
        set(panned(shown, p.x - drag.x, p.y - drag.y));
        drag.x = p.x;
        drag.y = p.y;
    }

    function up(e: PointerEvent) {
        if (!drag) return;
        box?.releasePointerCapture(e.pointerId);
        drag = null;
        sample = null;
    }

</script>

<div
    class="vc"
    class:is-panning={!!drag && drag.kind === 'pan'}
    bind:this={box}
    dir="ltr"
    role="presentation"
    onwheel={wheel}
    onpointerdown={down}
    onpointermove={move}
    onpointerup={up}
    onpointercancel={up}
    oncontextmenu={(e) => oncontextmenu?.(e)}
>
    <!-- svelte-ignore a11y_media_has_caption -->
    <video class="vc-video" bind:this={element} preload="auto" playsinline data-src={src}></video>
    <canvas class="vc-canvas" bind:this={canvas}></canvas>
    {#if !has_video}
        <div class="vc-note">
            <Icon icon="lucide:audio-lines" size="var(--size-2xl)" />
            <span>{t('Sound only')}</span>
        </div>
    {:else if unsupported}
        <div class="vc-note">{t('This browser can’t draw video: it has no WebGL2.')}</div>
    {/if}
    {#if sample}
        <SampleLine {sample} {settings} />
    {/if}
</div>


<style>

    .vc {
        position:     absolute;
        inset:        0;
        overflow:     hidden;
        cursor:       crosshair;
        touch-action: none;
        user-select:  none;
    }

    .vc.is-panning { cursor: grabbing; }

    /* Played out of sight: the canvas draws its frames. */
    .vc-video {
        position:       absolute;
        inset:          0;
        width:          100%;
        height:         100%;
        opacity:        0;
        pointer-events: none;
    }

    .vc-canvas {
        position:       absolute;
        inset:          0;
        width:          100%;
        height:         100%;
        pointer-events: none;
    }

    .vc-note {
        position:        absolute;
        inset:           0;
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        color:           var(--colour-text-tertiary);
        font-size:       var(--font-size-sm);
        pointer-events:  none;
    }

</style>
