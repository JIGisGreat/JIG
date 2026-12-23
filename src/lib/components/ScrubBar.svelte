<!-- A bar to scrub along media's length, as Blender's playhead is dragged along the Timeline:
     what's loaded shaded, what's played filled, a stretch marked (`range`, a clip's In to Out)
     bracketed, the playhead at the value. A press or a drag
     anywhere on it goes there (`onseek` as it moves, `onscrub` as a drag starts and ends); with
     focus, Left and Right step by `step`, Home and End go to the ends. The Media Player's. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:       number;
        max:         number;
        /** What Left and Right step by. */
        step?:       number;
        /** Stretches loaded, as [from, to] in the value's units. */
        loaded?:     [number, number][];
        /** A stretch marked, as [from, to]: shown above the track with its ends. */
        range?:      [number, number] | null;
        aria_label?: string;
        /** The value read out: a timecode, a frame. */
        value_text?: (value: number) => string;
        disabled?:   boolean;
        onseek?:     (value: number) => void;
        /** A drag starting (true) and ending (false). */
        onscrub?:    (scrubbing: boolean) => void;
    }

    let { value, max, step = 1, loaded = [], range = null, aria_label, value_text, disabled = false, onseek, onscrub }: Props = $props();

    let bar = $state<HTMLDivElement>();
    let dragging = $state(false);

    const share = (v: number) => (max > 0 ? Math.min(100, Math.max(0, (v / max) * 100)) : 0);

    function at(e: PointerEvent): number {
        const r = bar!.getBoundingClientRect();
        const f = r.width ? (e.clientX - r.left) / r.width : 0;
        return Math.min(max, Math.max(0, f * max));
    }

    function down(e: PointerEvent) {
        if (disabled || e.button !== 0 || !bar) return;
        e.preventDefault();
        bar.setPointerCapture(e.pointerId);
        bar.focus();
        dragging = true;
        onscrub?.(true);
        onseek?.(at(e));
    }

    function move(e: PointerEvent) {
        if (dragging) onseek?.(at(e));
    }

    function up(e: PointerEvent) {
        if (!dragging) return;
        bar?.releasePointerCapture(e.pointerId);
        dragging = false;
        onscrub?.(false);
    }

    function keydown(e: KeyboardEvent) {
        if (disabled || e.ctrlKey || e.altKey || e.metaKey) return;
        const to = e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? value - step
            : e.key === 'ArrowRight' || e.key === 'ArrowUp' ? value + step
            : e.key === 'Home' ? 0
            : e.key === 'End' ? max
            : null;
        if (to === null) return;
        e.preventDefault();
        onseek?.(Math.min(max, Math.max(0, to)));
    }

</script>

<div
    class="sb"
    class:is-dragging={dragging}
    class:is-disabled={disabled}
    bind:this={bar}
    dir="ltr"
    role="slider"
    tabindex={disabled ? -1 : 0}
    aria-label={aria_label ?? t('Position')}
    aria-valuemin={0}
    aria-valuemax={max}
    aria-valuenow={value}
    aria-valuetext={value_text?.(value)}
    aria-disabled={disabled}
    onpointerdown={down}
    onpointermove={move}
    onpointerup={up}
    onpointercancel={up}
    onkeydown={keydown}
>
    <div class="sb-track">
        {#each loaded as [from, to], i (i)}
            <div class="sb-loaded" style:left="{share(from)}%" style:width="{share(to) - share(from)}%"></div>
        {/each}
        <div class="sb-played" style:width="{share(value)}%"></div>
    </div>
    {#if range}
        <div class="sb-range" style:left="{share(range[0])}%" style:width="{share(range[1]) - share(range[0])}%"></div>
    {/if}
    <div class="sb-head" style:left="{share(value)}%"></div>
</div>

<style>

    .sb {
        position:     relative;
        display:      flex;
        align-items:  center;
        height:       var(--size-md);
        cursor:       pointer;
        touch-action: none;
        outline:      none;
    }

    .sb.is-disabled {
        cursor:  default;
        opacity: 0.5;
    }

    .sb:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .sb-track {
        position:      relative;
        flex:          1;
        height:        0.25rem;
        border-radius: var(--radius-pill);
        background:    var(--colour-bg-subtle);
        overflow:      hidden;
    }

    .sb-loaded, .sb-played {
        position: absolute;
        top:      0;
        bottom:   0;
    }

    .sb-loaded {
        background: var(--colour-border-strong);
        opacity:    0.5;
    }

    .sb-played {
        left:       0; /* physical: the bar runs left to right, as time does (dir="ltr") */
        background: var(--colour-accent);
    }

    .sb-range {
        position:      absolute;
        top:           calc(50% - 0.5rem);
        height:        1rem;
        border:        var(--border-width-md) solid var(--colour-accent);
        border-block:  none;
        background:    color-mix(in srgb, var(--colour-accent) 15%, transparent);
        pointer-events: none;
    }

    .sb-head {
        position:      absolute;
        top:           50%;
        width:         0.75rem;
        height:        0.75rem;
        margin-left:   -0.375rem; /* physical: centred on its place along a left-to-right bar */
        border-radius: var(--radius-pill);
        background:    var(--colour-accent);
        box-shadow:    var(--shadow-sm);
        transform:     translateY(-50%);
        pointer-events: none;
    }

    .sb:hover .sb-head, .sb.is-dragging .sb-head { transform: translateY(-50%) scale(1.2); }

</style>
