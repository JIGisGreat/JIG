<!-- A sound strip's waveform (docs/editors/sequencer.md#waveforms), as Blender's Video
     Sequencer draws one: the part of the strip in view, on a canvas laid over it, from the file's
     peaks (`peaks.svelte.ts`), louder or quieter by the strip's Volume. The Video Sequencer's
     strips and the Timeline's overview draw it. -->
<script lang="ts">

    import { peaksOf } from './peaks.svelte.ts';
    import { columns, drawWave, type waveSpan } from './waveform.ts';

    interface Props {
        /** The strip's file. */
        source: string;
        /** What's in view, from `waveSpan`. */
        span:   NonNullable<ReturnType<typeof waveSpan>>;
        volume: number;
    }

    let { source, span, volume }: Props = $props();

    let canvas = $state<HTMLCanvasElement>();
    let height = $state(0);
    const peaks = $derived(peaksOf(source));

    $effect(() => {
        if (!canvas || !peaks || !height) return;
        const scale = window.devicePixelRatio || 1;
        const width = Math.max(1, Math.round(span.width * scale));
        canvas.width = width;
        canvas.height = Math.max(1, Math.round(height * scale));
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        drawWave(ctx, columns(peaks, span.from, span.per / scale, width), canvas.height, getComputedStyle(canvas).color, volume);
    });

</script>

{#if peaks}
    <canvas
        class="sw"
        bind:this={canvas}
        bind:clientHeight={height}
        style:left="{span.left}px"
        style:width="{span.width}px"
        aria-hidden="true"
    ></canvas>
{/if}


<style>

    .sw {
        position:       absolute;
        top:            0;
        bottom:         0;
        height:         100%;
        color:          var(--colour-text-primary);
        pointer-events: none;
    }

</style>
