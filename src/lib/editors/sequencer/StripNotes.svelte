<!-- A MIDI strip's notes (docs/editors/sequencer.md#midi-strips), as a piano roll: the part of
     the strip in view, on a canvas laid over it, from the file's notes (`notes.svelte.ts`) at the
     sequence's Tempo. The Video Sequencer's strips and the Timeline's overview draw it. -->
<script lang="ts">

    import { noteBoxes } from './notes.ts';
    import { notesOf } from './notes.svelte.ts';
    import type { waveSpan } from './waveform.ts';

    interface Props {
        /** The strip's file. */
        source: string;
        /** What's in view, from `waveSpan`. */
        span:   NonNullable<ReturnType<typeof waveSpan>>;
        /** The sequence's beats a minute. */
        tempo:  number;
    }

    let { source, span, tempo }: Props = $props();

    let canvas = $state<HTMLCanvasElement>();
    let height = $state(0);
    const found = $derived(notesOf(source));

    $effect(() => {
        if (!canvas || !found || !height) return;
        const scale = window.devicePixelRatio || 1;
        const width = Math.max(1, Math.round(span.width * scale));
        canvas.width = width;
        canvas.height = Math.max(1, Math.round(height * scale));
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.fillStyle = getComputedStyle(canvas).color;
        for (const b of noteBoxes(found.notes, span.from, span.per / scale, width, canvas.height, tempo)) ctx.fillRect(b.x, b.y, b.width, b.height);
    });

</script>

{#if found}
    <canvas
        class="sn"
        bind:this={canvas}
        bind:clientHeight={height}
        style:left="{span.left}px"
        style:width="{span.width}px"
        aria-hidden="true"
    ></canvas>
{/if}


<style>

    .sn {
        position:       absolute;
        top:            0;
        bottom:         0;
        height:         100%;
        color:          var(--colour-text-primary);
        opacity:        0.75;
        pointer-events: none;
    }

</style>
