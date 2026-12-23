<!-- The pop-up while a voice note records (docs/editors/file-browser/previews.md#voice-notes),
     centred over the status bar's Voice note, pointing at it, and kept on the screen: its time and
     Stop, the microphone's waveform as it's heard, its last few seconds drawn as the Video
     Sequencer draws a sound strip's (`waveform.ts`), and its words as they're heard, a few seconds
     at a time, as dictation shows them. Hidden, the status bar still shows it; it goes once the
     note is saved. -->
<script lang="ts">

    import { cubicOut } from 'svelte/easing';
    import { fly } from 'svelte/transition';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { columns, drawWave } from '#lib/editors/sequencer/waveform.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { fmt_time } from '#lib/utils/fmt_time.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { heard, stopVoiceNote, voiceNote } from './voice-note.svelte.ts';

    // Seconds a pixel of the waveform: about six seconds across.
    const PER = 0.02;
    // Drawn louder than it is, as speech seldom comes near full scale.
    const GAIN = 2;

    let canvas = $state<HTMLCanvasElement>();
    let width = $state(0);
    let height = $state(0);
    let said = $state<HTMLElement>();
    let wide = $state(0);
    let screen = $state(0);
    // Where it's drawn, and where in it the point at the status bar's Voice note is.
    let left = $state(0);
    let point = $state(0);

    // Over the status bar's Voice note, which moves as what's beside it comes and goes.
    $effect(() => {
        void voiceNote.seconds;
        void voiceNote.phase;
        const button = document.querySelector('.sb-voice-note');
        if (!button || !wide || !screen) return;
        const r = button.getBoundingClientRect();
        const centre = r.left + r.width / 2;
        const edge = 8;
        left = Math.max(edge, Math.min(screen - wide - edge, centre - wide / 2));
        point = centre - left;
    });

    $effect(() => {
        const seconds = voiceNote.gathered;
        if (!canvas || !width || !height) return;
        const scale = window.devicePixelRatio || 1;
        const n = Math.max(1, Math.round(width * scale));
        canvas.width = n;
        canvas.height = Math.max(1, Math.round(height * scale));
        const ctx = canvas.getContext('2d');
        if (!ctx) return;
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        // The newest at the end, what came before scrolling away.
        const per = PER / scale;
        drawWave(ctx, columns(heard.peaks, seconds - n * per, per, n), canvas.height, getComputedStyle(canvas).color, GAIN);
    });

    // The latest words in view.
    $effect(() => {
        void voiceNote.words;
        if (said) said.scrollTop = said.scrollHeight;
    });

</script>

<svelte:window bind:innerWidth={screen} />

{#if voiceNote.phase !== 'off' && !voiceNote.hidden}
    <div class="vn win-chrome" use:portal role="region" aria-label={t('Voice note')} bind:offsetWidth={wide}
        style:left="{left}px" style:--vn-point="{point}px" transition:fly={{ y: 12, duration: 180, easing: cubicOut }}>
        <div class="vn-head">
            <div class="vn-dot" class:is-on={voiceNote.phase === 'recording'}></div>
            <div class="vn-title">
                {#if voiceNote.phase === 'recording'}{t('Voice note {time}', { time: fmt_time(voiceNote.seconds) })}{:else if voiceNote.phase === 'saving'}{t('Saving the voice note…')}{:else}{t('Starting the microphone…')}{/if}
            </div>
            <Button size="xs" compact variant="ghost" icon="lucide:minus" aria_label={t('Hide')} tooltip={tip('Hide this; the status bar still shows the voice note')} onclick={() => { voiceNote.hidden = true; }} />
        </div>
        <!-- dir: the waveform runs left to right, as time does on the Timeline. -->
        <div class="vn-wave" dir="ltr" bind:clientWidth={width} bind:clientHeight={height}>
            <canvas class="vn-canvas" bind:this={canvas} aria-hidden="true"></canvas>
        </div>
        <div class="vn-words" bind:this={said} aria-live="polite">
            {#if voiceNote.words}
                <div class="vn-said" translate="no">{voiceNote.words}</div>
            {:else if voiceNote.unheard}
                <div class="vn-dim">{t("Its words can't be heard as it records ({error}); they're heard when it's saved.", { error: voiceNote.unheard })}</div>
            {:else}
                <div class="vn-dim">{t('Its words show here as they’re heard.')}</div>
            {/if}
        </div>
        <div class="vn-foot">
            <Button size="sm" compact variant="danger" icon="lucide:square" disabled={voiceNote.phase !== 'recording'} tooltip={tip('Stop and save the voice note')} onclick={stopVoiceNote}>{t('Stop')}</Button>
            <div class="vn-dim vn-where"><Icon icon="lucide:folder" size="0.85rem" colour="currentColor" /> <span translate="no">{voiceNote.folder}</span></div>
        </div>
    </div>
{/if}


<style>

    .vn {
        position:       fixed; /* physical: left, over the status bar's button wherever the page's direction puts it */
        bottom:         calc(1.5rem + var(--space-xs));
        z-index:        var(--z-overlay);
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        width:          min(20rem, calc(100vw - 2rem));
        padding:        var(--space-sm);
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        box-shadow:     var(--shadow-lg);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
    }

    /* The point at the status bar's Voice note: a square turned, half of it showing. */
    .vn::after {
        content:       '';
        position:      absolute;
        left:          var(--vn-point); /* physical: over the button */
        bottom:        calc(-0.3rem - var(--border-width-sm));
        width:         0.6rem;
        height:        0.6rem;
        background:    var(--colour-bg-surface);
        border-right:  var(--border-width-sm) solid var(--colour-border-default); /* physical: the turned square's lower edges */
        border-bottom: var(--border-width-sm) solid var(--colour-border-default); /* physical: the turned square's lower edges */
        transform:     translateX(-50%) rotate(45deg);
    }

    .vn-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .vn-title {
        flex:                 1;
        font-weight:          var(--font-weight-semibold);
        font-variant-numeric: tabular-nums;
    }

    .vn-dot {
        width:         0.6rem;
        height:        0.6rem;
        border-radius: 50%;
        background:    var(--colour-text-secondary);
    }

    .vn-dot.is-on { background: var(--colour-feedback-error); }

    .vn-wave {
        position:      relative;
        height:        3rem;
        border-radius: var(--radius-sm);
        background:    var(--colour-bg-subtle);
        overflow:      hidden;
    }

    .vn-canvas {
        position: absolute;
        inset:    0;
        width:    100%;
        height:   100%;
        color:    var(--colour-text-primary);
    }

    .vn-words {
        max-height: 6rem;
        overflow-y: auto;
        line-height: 1.4;
    }

    .vn-said { white-space: pre-wrap; }

    .vn-dim { color: var(--colour-text-secondary); }

    .vn-foot {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
    }

    .vn-where {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

</style>
