<script lang="ts">

    import Icon      from './Icon.svelte';
    import { fmt_time } from '#lib/utils/fmt_time.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { heardAt, letGo } from '#lib/state/master-volume.ts';

    interface Props {
        src:       string;
        title?:    string;
        artist?:   string;
        autoplay?: boolean;
        loop?:     boolean;
    }

    let {
        src,
        title,
        artist,
        autoplay = false,
        loop     = false,
    }: Props = $props();

    let audio_el:  HTMLAudioElement | undefined = $state();
    let playing    = $state(false);
    let muted      = $state(false);
    let current    = $state(0);
    let duration   = $state(0);
    let volume     = $state(1);
    let loading    = $state(false);

    const pct = $derived(duration > 0 ? (current / duration) * 100 : 0);

    function toggle_play() {
        if (!audio_el) return;
        if (playing) audio_el.pause();
        else audio_el.play();
    }

    function seek(e: MouseEvent | KeyboardEvent) {
        if (!audio_el || !duration) return;
        const bar = (e.currentTarget as HTMLElement).getBoundingClientRect();
        const x   = (e as MouseEvent).clientX - bar.left;
        audio_el.currentTime = (x / bar.width) * duration;
    }

    function handle_volume(e: Event) {
        volume = Number((e.target as HTMLInputElement).value);
        muted = volume === 0;
    }

    // Its volume under the master's, followed as either changes.
    $effect(() => {
        const el = audio_el;
        if (!el) return;
        heardAt(el, volume);
        return () => letGo(el);
    });

    function toggle_mute() {
        if (!audio_el) return;
        muted = !muted;
        audio_el.muted = muted;
    }

</script>

<!-- Left to right in any language: a recording runs as tape does, as in every player. -->
<div class="ap-root" dir="ltr">
    <!-- Without a recording yet, the player is drawn at its size with nothing to play. -->
    {#if src}
    <!-- svelte-ignore a11y_media_has_caption -->
    <audio
        bind:this={audio_el}
        {src}
        {autoplay}
        {loop}
        onplay={() => (playing = true)}
        onpause={() => (playing = false)}
        onended={() => (playing = false)}
        ontimeupdate={() => { if (audio_el) current = audio_el.currentTime; }}
        ondurationchange={() => { if (audio_el) duration = audio_el.duration; }}
        onwaiting={() => (loading = true)}
        oncanplay={() => (loading = false)}
    ></audio>
    {/if}

    <div class="ap-meta">
        {#if title}
            <span class="ap-title">{title}</span>
        {/if}
        {#if artist}
            <span class="ap-artist">{artist}</span>
        {/if}
    </div>

    <!-- Scrubber -->
    <div
        class="ap-bar"
        role="slider"
        aria-label={t('Seek')}
        aria-valuemin={0}
        aria-valuemax={duration}
        aria-valuenow={current}
        tabindex={0}
        onclick={seek}
        onkeydown={(e) => {
            if (e.key === 'ArrowRight') { if (audio_el) audio_el.currentTime = Math.min(current + 5, duration); }
            if (e.key === 'ArrowLeft')  { if (audio_el) audio_el.currentTime = Math.max(current - 5, 0); }
        }}
        style="--ap-pct: {pct}%;"
    >
        <div class="ap-fill"></div>
        <div class="ap-thumb"></div>
    </div>

    <div class="ap-controls">
        <div class="ap-time">
            <span>{fmt_time(current)}</span>
            <span class="ap-sep">/</span>
            <span>{fmt_time(duration)}</span>
        </div>

        <div class="ap-btns">
            <button
                class="ap-btn ap-play"
                onclick={toggle_play}
                aria-label={playing ? t('Pause') : t('Play')}
                disabled={!src}
            >
                {#if loading}
                    <Icon icon="lucide:loader-2" size="1.125rem" colour="currentColor" />
                {:else}
                    <Icon icon={playing ? 'lucide:pause' : 'lucide:play'} size="1.125rem" colour="currentColor" />
                {/if}
            </button>
        </div>

        <div class="ap-volume">
            <button class="ap-btn" onclick={toggle_mute} aria-label={muted ? t('Unmute') : t('Mute')}>
                <Icon
                    icon={muted || volume === 0 ? 'lucide:volume-x' : volume < 0.5 ? 'lucide:volume-1' : 'lucide:volume-2'}
                    size="1rem"
                    colour="currentColor"
                />
            </button>
            <input
                class="ap-vol-slider"
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={muted ? 0 : volume}
                oninput={handle_volume}
                aria-label={t('Volume')}
                style="--ap-vpct: {muted ? 0 : volume * 100}%;"
            />
        </div>
    </div>
</div>

<style>

    .ap-root {
        background:    var(--colour-bg-surface);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-xl);
        padding:       var(--space-md);
        display:       flex;
        flex-direction: column;
        gap:           var(--space-sm);
        width:         100%;
        min-width:     0;
        /* Its controls fit its own width (a narrow placement's), not the window's. */
        container-type: inline-size;
    }

    .ap-meta {
        display:        flex;
        flex-direction: column;
        gap:            2px;
    }

    .ap-title {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .ap-artist {
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
    }

    /* Scrubber */
    .ap-bar {
        position:      relative;
        height:        4px;
        background:    var(--colour-border-default);
        border-radius: var(--radius-circle);
        cursor:        pointer;
        outline:       none;
    }

    .ap-bar:focus-visible {
        box-shadow: 0 0 0 3px color-mix(in srgb, var(--colour-accent) 25%, transparent);
    }

    .ap-fill {
        position:      absolute;
        inset-inline-start:          0;
        top:           0;
        bottom:        0;
        width:         var(--ap-pct);
        background:    var(--colour-accent);
        border-radius: var(--radius-circle);
        pointer-events: none;
    }

    .ap-thumb {
        position:      absolute;
        top:           50%;
        inset-inline-start:          var(--ap-pct);
        transform:     translate(-50%, -50%);
        width:         0.875rem;
        height:        0.875rem;
        border-radius: var(--radius-circle);
        background:    var(--colour-bg-surface);
        border:        2px solid var(--colour-accent);
        pointer-events: none;
        transition:    transform var(--duration-fast) var(--ease-out);
    }

    .ap-bar:hover .ap-thumb {
        transform: translate(-50%, -50%) scale(1.2);
    }

    /* Controls row */
    .ap-controls {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
    }

    .ap-time {
        display:              flex;
        gap:                  var(--space-2xs);
        font-size:            var(--font-size-xs);
        color:                var(--colour-text-secondary);
        font-variant-numeric: tabular-nums;
        min-width:            6rem;
        white-space:          nowrap;
    }

    .ap-sep {
        color: var(--colour-border-default);
    }

    .ap-btns {
        flex: 1;
        display: flex;
        justify-content: center;
    }

    .ap-btn {
        all:             unset;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           2rem;
        height:          2rem;
        border-radius:   var(--radius-circle);
        cursor:          pointer;
        color:           var(--colour-text-secondary);
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .ap-btn:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    .ap-play {
        width:      2.5rem;
        height:     2.5rem;
        background: var(--colour-accent);
        color:      var(--colour-bg-surface);
    }

    .ap-play:hover {
        background: color-mix(in srgb, var(--colour-accent) 85%, black);
        color:      var(--colour-bg-surface);
    }

    .ap-play:disabled {
        opacity: 0.45;
    }

    /* Volume */
    .ap-volume {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
        flex:        0 1 auto;
    }

    .ap-vol-slider {
        -webkit-appearance: none;
        appearance:         none;
        width:              5rem;
        min-width:          2.5rem;
        flex:               0 1 5rem;
        height:             0.1875rem;
        border-radius:      var(--radius-circle);
        background:         linear-gradient(
            to right,
            var(--colour-accent)         0%,
            var(--colour-accent)         var(--ap-vpct),
            var(--colour-border-default) var(--ap-vpct),
            var(--colour-border-default) 100%
        );
        cursor:  pointer;
        outline: none;
    }

    .ap-vol-slider::-webkit-slider-thumb {
        -webkit-appearance: none;
        width:              0.75rem;
        height:             0.75rem;
        border-radius:      var(--radius-circle);
        background:         var(--colour-bg-surface);
        border:             2px solid var(--colour-accent);
    }

    .ap-vol-slider::-moz-range-thumb {
        width:         0.75rem;
        height:        0.75rem;
        border-radius: var(--radius-circle);
        background:    var(--colour-bg-surface);
        border:        2px solid var(--colour-accent);
    }

    /* Narrow: the volume slider gives way to its Mute button, then the time shortens. */
    @container (max-width: 17rem) {
        .ap-vol-slider { display: none; }
    }

    @container (max-width: 12rem) {
        .ap-time { min-width: 0; }
        .ap-sep, .ap-time > :last-child { display: none; }
    }

</style>
