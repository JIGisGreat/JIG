<!-- TimePicker's two lists, the hours and the minutes every `step`. They open with the time in
     their middle, then keep it in view as it changes: the hour, and the listed minute at or
     before it. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The time to keep in view, `HH:MM`. */
        time:      string;
        /** The time picked, if any, `HH:MM`. */
        selected?: string;
        step:      number;
        compact?:  boolean;
        onhour:    (hour: string) => void;
        onminute:  (minute: string) => void;
    }

    let { time, selected, step, compact = false, onhour, onminute }: Props = $props();

    const pad2    = (n: number) => String(n).padStart(2, '0');
    const HOURS   = Array.from({ length: 24 }, (_, h) => pad2(h));
    const minutes = $derived(Array.from({ length: Math.ceil(60 / step) }, (_, i) => pad2(i * step)));

    let hours_el: HTMLElement | undefined = $state();
    let mins_el:  HTMLElement | undefined = $state();
    let centre = true;

    function reveal(list: HTMLElement | undefined, key: string, middle: boolean) {
        const el = list?.querySelector<HTMLElement>(`[data-key="${key}"]`);
        if (!list || !el) return;
        if (middle) list.scrollTop = el.offsetTop - (list.clientHeight - el.offsetHeight) / 2;
        else el.scrollIntoView({ block: 'nearest' });
    }

    $effect(() => {
        if (!hours_el || !mins_el) return;
        reveal(hours_el, time.slice(0, 2), centre);
        reveal(mins_el, pad2(Math.floor(Number(time.slice(3)) / step) * step), centre);
        centre = false;
    });

</script>

<div class="tl" class:is-compact={compact}>
    <div bind:this={hours_el} class="tl-column" role="listbox" aria-label={t('Hours')} tabindex="-1">
        {#each HOURS as h (h)}
            <div
                class="tl-option"
                class:is-selected={h === selected?.slice(0, 2)}
                role="option"
                tabindex="-1"
                aria-selected={h === selected?.slice(0, 2)}
                data-key={h}
                onclick={() => onhour(h)}
                onkeydown={() => {}}
            >{h}</div>
        {/each}
    </div>
    <div bind:this={mins_el} class="tl-column" role="listbox" aria-label={t('Minutes')} tabindex="-1">
        {#each minutes as m (m)}
            <div
                class="tl-option"
                class:is-selected={m === selected?.slice(3)}
                role="option"
                tabindex="-1"
                aria-selected={m === selected?.slice(3)}
                data-key={m}
                onclick={() => onminute(m)}
                onkeydown={() => {}}
            >{m}</div>
        {/each}
    </div>
</div>

<style>

    .tl {
        display: flex;
        gap:     var(--space-2xs);
        padding: var(--space-2xs);
    }

    .tl-column {
        position:        relative;
        display:         flex;
        flex-direction:  column;
        max-height:      15rem;
        overflow-y:      auto;
        outline:         none;
        scrollbar-width: none;
    }

    .tl-column + .tl-column {
        padding-inline-start: var(--space-2xs);
        border-inline-start:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .tl-option {
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-lg);
        font-size:     var(--font-size-sm);
        font-variant-numeric: tabular-nums;
        text-align:    center;
        color:         var(--colour-text-primary);
        cursor:        pointer;
    }

    .tl-option:hover       { background: var(--colour-state-hover); }
    .tl-option.is-selected { background: var(--colour-state-selected); }

    /* ---- Compact ---- */

    .tl.is-compact {
        gap:     var(--space-3xs);
        padding: var(--space-3xs);
    }

    .is-compact .tl-column { max-height: 12rem; }
    .is-compact .tl-column + .tl-column { padding-inline-start: var(--space-3xs); }

    .is-compact .tl-option {
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        font-size:     var(--control-compact-font-size);
    }

</style>
