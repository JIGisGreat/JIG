<!-- The Media Player's Scopes tab (docs/editors/video-player.md#scopes), Blender's Sequencer
     Preview's scopes in a sidebar, and the Video Sequencer's: Histogram, Waveform and Vectorscope
     of the frame shown, as the view transform shows it (`#lib/colour/scopes.ts`). The frame is
     read from the `<video>`, or the Preview's canvas, at a small size, a few times a second at
     most while it plays, and once when it stops or moves. Scopes are drawn on black, in the
     channels' own colours, as Blender's are, whatever the theme: they're measurements, like the
     picture. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import { countScopes, type Scopes } from '#lib/colour/scopes.ts';
    import type { ViewSettings } from '#lib/colour/view-transform.ts';

    interface Props {
        /** The video, or the canvas, to read the frame shown from. */
        source:   () => HTMLVideoElement | HTMLCanvasElement | null;
        /** Changes with each frame drawn. */
        drawn:    number;
        settings: ViewSettings;
        /** What's said while there's no frame to read. */
        empty?:   string;
    }

    let { source, drawn, settings, empty }: Props = $props();

    /** The width the frame is read at, its height in shape. */
    const READ_WIDTH = 256;
    /** The least time between readings while it plays, in milliseconds. */
    const EVERY = 150;

    let scopes = $state.raw<Scopes | null>(null);
    let reader: OffscreenCanvasRenderingContext2D | null = null;
    let last = 0;
    let timer: ReturnType<typeof setTimeout> | null = null;

    function read() {
        timer = null;
        last = performance.now();
        const v = source();
        const [width, height] = v instanceof HTMLVideoElement ? (v.readyState < 2 ? [0, 0] : [v.videoWidth, v.videoHeight]) : [v?.width ?? 0, v?.height ?? 0];
        if (!v) scopes = null;
        if (!v || !width || !height) return;
        const w = Math.min(READ_WIDTH, width);
        const h = Math.max(1, Math.round((w * height) / width));
        if (!reader || reader.canvas.width !== w || reader.canvas.height !== h) reader = new OffscreenCanvas(w, h).getContext('2d', { willReadFrequently: true });
        if (!reader) return;
        reader.drawImage(v, 0, 0, w, h);
        scopes = countScopes(reader.getImageData(0, 0, w, h).data, w, settings);
    }

    $effect(() => {
        void drawn;
        void source();
        void settings.view;
        void settings.exposure;
        void settings.gamma;
        if (timer) return;
        timer = setTimeout(read, Math.max(0, EVERY - (performance.now() - last)));
    });

    $effect(() => () => {
        if (timer) clearTimeout(timer);
    });

    // ── Drawing ──────────────────────────────────────────────────────────────

    let histogram = $state<HTMLCanvasElement>();
    let waveform = $state<HTMLCanvasElement>();
    let vectorscope = $state<HTMLCanvasElement>();

    /** Counts as a picture of light on black, brighter where there are more (log). */
    function counts(c: HTMLCanvasElement | undefined, data: Uint32Array, cols: number, rows: number, rgb: [number, number, number]) {
        const ctx = c?.getContext('2d');
        if (!c || !ctx) return;
        c.width = cols;
        c.height = rows;
        const img = ctx.createImageData(cols, rows);
        let max = 1;
        for (const n of data) if (n > max) max = n;
        const scale = 1 / Math.log1p(max);
        for (let i = 0; i < data.length; i++) {
            const a = data[i] ? 0.25 + 0.75 * Math.log1p(data[i]) * scale : 0;
            img.data[i * 4] = rgb[0] * a;
            img.data[i * 4 + 1] = rgb[1] * a;
            img.data[i * 4 + 2] = rgb[2] * a;
            img.data[i * 4 + 3] = 255;
        }
        ctx.putImageData(img, 0, 0);
    }

    function drawHistogram(s: Scopes) {
        const c = histogram;
        const ctx = c?.getContext('2d');
        if (!c || !ctx) return;
        c.width = 256;
        c.height = 128;
        ctx.fillStyle = '#000';
        ctx.fillRect(0, 0, 256, 128);
        const { r, g, b } = s.histogram;
        let max = 1;
        // The ends left out of the scale, as a clipped picture's would flatten the rest.
        for (const bins of [r, g, b]) for (let i = 1; i < 255; i++) if (bins[i] > max) max = bins[i];
        ctx.globalCompositeOperation = 'lighter';
        for (const [bins, colour] of [[r, '#c03030'], [g, '#30c030'], [b, '#3050e0']] as const) {
            ctx.fillStyle = colour;
            ctx.beginPath();
            ctx.moveTo(0, 128);
            for (let i = 0; i < 256; i++) ctx.lineTo(i, 128 - Math.min(1, bins[i] / max) * 124);
            ctx.lineTo(256, 128);
            ctx.closePath();
            ctx.fill();
        }
        ctx.globalCompositeOperation = 'source-over';
    }

    function drawVectorscope(s: Scopes) {
        counts(vectorscope, s.vectorscope, s.size, s.size, [140, 255, 140]);
        const ctx = vectorscope?.getContext('2d');
        if (!ctx) return;
        const half = s.size / 2;
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.35)';
        ctx.lineWidth = 0.5;
        ctx.beginPath();
        ctx.arc(half, half, half - 1, 0, Math.PI * 2);
        ctx.moveTo(0, half);
        ctx.lineTo(s.size, half);
        ctx.moveTo(half, 0);
        ctx.lineTo(half, s.size);
        ctx.stroke();
        // The skin tone line, at 123° as Blender's has it.
        const a = (123 * Math.PI) / 180;
        ctx.strokeStyle = 'rgba(255, 200, 150, 0.5)';
        ctx.beginPath();
        ctx.moveTo(half, half);
        ctx.lineTo(half + Math.cos(a) * half, half - Math.sin(a) * half);
        ctx.stroke();
    }

    $effect(() => {
        const s = scopes;
        if (!s) return;
        drawHistogram(s);
        counts(waveform, s.waveform, s.cols, s.rows, [235, 235, 235]);
        drawVectorscope(s);
    });

</script>

{#if !scopes}
    <div class="esb-empty">{empty ?? t('Scopes show the frame of a video being shown.')}</div>
{:else}
    <CollapsibleSection compact title={t('Histogram')} open>
        <div role="img" aria-label={t('Histogram of the frame shown')}><canvas class="sp sp-wide" bind:this={histogram}></canvas></div>
    </CollapsibleSection>
    <CollapsibleSection compact title={t('Waveform')} open>
        <div role="img" aria-label={t('Waveform: each column’s luma, from the bottom')}><canvas class="sp sp-wide" bind:this={waveform}></canvas></div>
    </CollapsibleSection>
    <CollapsibleSection compact title={t('Vectorscope')} open>
        <div role="img" aria-label={t('Vectorscope: the frame’s colours by hue and saturation')}><canvas class="sp sp-square" bind:this={vectorscope}></canvas></div>
    </CollapsibleSection>
{/if}

<style>

    .sp {
        display:       block;
        width:         100%;
        border-radius: var(--radius-sm);
        background:    #000;
    }

    .sp-wide { aspect-ratio: 2; }

    .sp-square {
        aspect-ratio: 1;
        max-width:    14rem;
        margin-inline: auto;
    }

</style>
