<script lang="ts">

    import Icon      from './Icon.svelte';
    import { fmt_time } from '#lib/utils/fmt_time.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { heardAt, letGo } from '#lib/state/master-volume.ts';

    interface Props {
        src:       string;
        poster?:   string;
        title?:    string;
        autoplay?: boolean;
        loop?:     boolean;
        /** Its shape: one of these, or width over height (a video's own). */
        ratio?:    '16:9' | '4:3' | '1:1' | '21:9' | number;
    }

    let {
        src,
        poster,
        title,
        autoplay = false,
        loop     = false,
        ratio    = '16:9',
    }: Props = $props();

    const ratio_map: Record<string, string> = {
        '16:9': '16 / 9',
        '4:3':  '4 / 3',
        '1:1':  '1 / 1',
        '21:9': '21 / 9',
    };

    let video_el:   HTMLVideoElement | undefined = $state();
    let wrapper_el: HTMLElement | undefined = $state();
    let playing     = $state(false);
    let muted       = $state(false);
    let current     = $state(0);
    let duration    = $state(0);
    let volume      = $state(1);
    let loading     = $state(false);
    let fullscreen  = $state(false);
    let show_ctrls  = $state(true);
    let ctrl_timer: ReturnType<typeof setTimeout>;

    const pct = $derived(duration > 0 ? (current / duration) * 100 : 0);

    function toggle_play() {
        if (!video_el) return;
        if (playing) video_el.pause();
        else video_el.play();
    }

    function seek(e: MouseEvent) {
        if (!video_el || !duration) return;
        const bar = (e.currentTarget as HTMLElement).getBoundingClientRect();
        video_el.currentTime = ((e.clientX - bar.left) / bar.width) * duration;
    }

    function handle_volume(e: Event) {
        volume = Number((e.target as HTMLInputElement).value);
        muted = volume === 0;
    }

    // Its volume under the master's, followed as either changes.
    $effect(() => {
        const el = video_el;
        if (!el) return;
        heardAt(el, volume);
        return () => letGo(el);
    });

    function toggle_mute() {
        if (!video_el) return;
        muted = !muted;
        video_el.muted = muted;
    }

    async function toggle_fullscreen() {
        if (!wrapper_el) return;
        if (!document.fullscreenElement) {
            await wrapper_el.requestFullscreen();
            fullscreen = true;
        } else {
            await document.exitFullscreen();
            fullscreen = false;
        }
    }

    function show_controls() {
        show_ctrls = true;
        clearTimeout(ctrl_timer);
        if (playing) {
            ctrl_timer = setTimeout(() => (show_ctrls = false), 2500);
        }
    }

</script>

<!-- Left to right in any language: a recording runs as tape does, as in every player. -->
<div
    class="vp-root"
    dir="ltr"
    bind:this={wrapper_el}
    style="aspect-ratio: {typeof ratio === 'number' ? ratio : ratio_map[ratio]};"
    role="group"
    aria-label={t('Video player')}
    onmousemove={show_controls}
    onmouseleave={() => { if (playing) show_ctrls = false; }}
>
    <!-- svelte-ignore a11y_media_has_caption -->
    <video
        class="vp-video"
        bind:this={video_el}
        {src}
        {poster}
        {autoplay}
        {loop}
        onplay={() => (playing = true)}
        onpause={() => { playing = false; show_ctrls = true; }}
        onended={() => { playing = false; show_ctrls = true; }}
        ontimeupdate={() => { if (video_el) current = video_el.currentTime; }}
        ondurationchange={() => { if (video_el) duration = video_el.duration; }}
        onwaiting={() => (loading = true)}
        oncanplay={() => (loading = false)}
        onclick={toggle_play}
    ></video>

    <!-- Big play overlay (shown when paused and no controls displayed) -->
    {#if !playing}
        <button class="vp-big-play" onclick={toggle_play} aria-label={t('Play')}>
            <Icon icon="lucide:play" size="2rem" colour="currentColor" />
        </button>
    {/if}

    {#if loading}
        <div class="vp-loading">
            <Icon icon="lucide:loader-2" size="2rem" colour="currentColor" />
        </div>
    {/if}

    <!-- Controls bar -->
    <div class="vp-controls" class:vp-controls-hidden={playing && !show_ctrls}>
        <!-- Scrubber -->
        <div
            class="vp-bar"
            role="slider"
            aria-label={t('Seek')}
            aria-valuemin={0}
            aria-valuemax={duration}
            aria-valuenow={current}
            tabindex={0}
            onclick={seek}
            onkeydown={(e) => {
                if (e.key === 'ArrowRight') { if (video_el) video_el.currentTime = Math.min(current + 5, duration); }
                if (e.key === 'ArrowLeft')  { if (video_el) video_el.currentTime = Math.max(current - 5, 0); }
            }}
            style="--vp-pct: {pct}%;"
        >
            <div class="vp-fill"></div>
            <div class="vp-thumb"></div>
        </div>

        <div class="vp-btns">
            <button class="vp-btn" onclick={toggle_play} aria-label={playing ? t('Pause') : t('Play')}>
                <Icon icon={playing ? 'lucide:pause' : 'lucide:play'} size="1rem" colour="currentColor" />
            </button>

            <div class="vp-volume">
                <button class="vp-btn" onclick={toggle_mute} aria-label={muted ? t('Unmute') : t('Mute')}>
                    <Icon
                        icon={muted || volume === 0 ? 'lucide:volume-x' : volume < 0.5 ? 'lucide:volume-1' : 'lucide:volume-2'}
                        size="1rem"
                        colour="currentColor"
                    />
                </button>
                <input
                    class="vp-vol-slider"
                    type="range"
                    min={0}
                    max={1}
                    step={0.05}
                    value={muted ? 0 : volume}
                    oninput={handle_volume}
                    aria-label={t('Volume')}
                    style="--vp-vpct: {muted ? 0 : volume * 100}%;"
                />
            </div>

            <div class="vp-time">
                <span>{fmt_time(current)}</span>
                <span>/</span>
                <span>{fmt_time(duration)}</span>
            </div>

            <div class="vp-spacer"></div>

            {#if title}
                <span class="vp-title">{title}</span>
            {/if}

            <button class="vp-btn" onclick={toggle_fullscreen} aria-label={fullscreen ? t('Exit fullscreen') : t('Fullscreen')}>
                <Icon icon={fullscreen ? 'lucide:minimize' : 'lucide:maximize'} size="1rem" colour="currentColor" />
            </button>
        </div>
    </div>
</div>

<style>

    .vp-root {
        position:      relative;
        background:    #000;
        border-radius: var(--radius-xl);
        overflow:      hidden;
        width:         100%;
        display:       block;
    }

    .vp-video {
        width:    100%;
        height:   100%;
        display:  block;
        cursor:   pointer;
        object-fit: contain;
    }

    .vp-big-play {
        all:             unset;
        position:        absolute;
        inset:           0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        cursor:          pointer;
        color:           rgba(255,255,255,0.85);
        background:      transparent;
    }

    .vp-big-play:hover {
        color: #fff;
    }

    .vp-loading {
        position:        absolute;
        inset:           0;
        display:         flex;
        align-items:     center;
        justify-content: center;
        color:           rgba(255,255,255,0.8);
        pointer-events:  none;
        animation:       vp-spin 1s linear infinite;
    }

    @keyframes vp-spin {
        to { transform: rotate(360deg); }
    }

    /* Controls bar */
    .vp-controls {
        position:   absolute;
        bottom:     0;
        inset-inline-start:       0;
        inset-inline-end:      0;
        background: linear-gradient(to top, rgba(0,0,0,0.75) 0%, transparent 100%);
        padding:    var(--space-lg) var(--space-sm) var(--space-sm);
        display:    flex;
        flex-direction: column;
        gap:        var(--space-xs);
        transition: opacity var(--duration-normal) var(--ease-out);
    }

    .vp-controls-hidden {
        opacity: 0;
        pointer-events: none;
    }

    .vp-bar {
        position:      relative;
        height:        3px;
        background:    rgba(255,255,255,0.3);
        border-radius: var(--radius-circle);
        cursor:        pointer;
        transition:    height var(--duration-fast) var(--ease-out);
    }

    .vp-bar:hover { height: 5px; }

    .vp-fill {
        position:      absolute;
        inset-inline-start:          0;
        top:           0;
        bottom:        0;
        width:         var(--vp-pct);
        background:    var(--colour-accent);
        border-radius: var(--radius-circle);
        pointer-events: none;
    }

    .vp-thumb {
        position:      absolute;
        top:           50%;
        inset-inline-start:          var(--vp-pct);
        transform:     translate(-50%, -50%);
        width:         0.75rem;
        height:        0.75rem;
        border-radius: var(--radius-circle);
        background:    #fff;
        opacity:       0;
        pointer-events: none;
        transition:    opacity var(--duration-fast) var(--ease-out);
    }

    .vp-bar:hover .vp-thumb { opacity: 1; }

    .vp-btns {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .vp-btn {
        all:             unset;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           2rem;
        height:          2rem;
        cursor:          pointer;
        color:           rgba(255,255,255,0.8);
        border-radius:   var(--radius-md);
        transition:      color var(--duration-fast) var(--ease-out);
    }

    .vp-btn:hover { color: #fff; }

    .vp-volume {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .vp-vol-slider {
        -webkit-appearance: none;
        appearance:         none;
        width:              4rem;
        height:             3px;
        border-radius:      var(--radius-circle);
        background:         linear-gradient(
            to right,
            #fff 0%, #fff var(--vp-vpct),
            rgba(255,255,255,0.3) var(--vp-vpct),
            rgba(255,255,255,0.3) 100%
        );
        cursor:  pointer;
        outline: none;
    }

    .vp-vol-slider::-webkit-slider-thumb {
        -webkit-appearance: none;
        width:  0.625rem;
        height: 0.625rem;
        border-radius: var(--radius-circle);
        background: #fff;
    }

    .vp-vol-slider::-moz-range-thumb {
        width:         0.625rem;
        height:        0.625rem;
        border-radius: var(--radius-circle);
        background:    #fff;
        border:        none;
    }

    .vp-time {
        display:              flex;
        gap:                  var(--space-2xs);
        font-size:            var(--font-size-xs);
        color:                rgba(255,255,255,0.8);
        font-variant-numeric: tabular-nums;
        white-space:          nowrap;
    }

    .vp-spacer { flex: 1; }

    .vp-title {
        font-size:   var(--font-size-xs);
        color:       rgba(255,255,255,0.7);
        white-space: nowrap;
        overflow:    hidden;
        text-overflow: ellipsis;
        max-width:   12rem;
    }

</style>
