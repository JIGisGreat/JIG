<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        low?:        number;
        high?:       number;
        min?:        number;
        max?:        number;
        step?:       number;
        label?:      string;
        show_value?: boolean;
        unit?:       string;
        disabled?:   boolean;
        /** One dense row (`--control-compact-*`), primary as Slider's: the label on the left, the
            track and the values (`show_value`) after it. `aria_label` names it without a label. */
        compact?:    boolean;
        aria_label?: string;
        onchange?:   (low: number, high: number) => void;
    }

    let {
        low        = $bindable(20),
        high       = $bindable(80),
        min        = 0,
        max        = 100,
        step       = 1,
        label,
        show_value = false,
        unit       = '',
        disabled   = false,
        compact    = false,
        aria_label,
        onchange,
    }: Props = $props();

    const _uid = `rslider-${Math.random().toString(36).slice(2, 7)}`;

    const name = $derived(label ?? aria_label);
    const low_pct  = $derived(((low  - min) / (max - min)) * 100);
    const high_pct = $derived(((high - min) / (max - min)) * 100);

    function handle_low(e: Event) {
        const v = Number((e.target as HTMLInputElement).value);
        low = Math.min(v, high - step);
        onchange?.(low, high);
    }

    function handle_high(e: Event) {
        const v = Number((e.target as HTMLInputElement).value);
        high = Math.max(v, low + step);
        onchange?.(low, high);
    }

</script>

{#snippet values()}
    <output class="rs-value" aria-live="polite">{unit}{low} – {high}{unit}</output>
{/snippet}

<div class="rs-root" class:is-compact={compact}>
    {#if compact}
        {#if label}<CompactLabel text={label} />{/if}
    {:else if label || show_value}
        <div class="rs-header">
            {#if label}
                <span class="rs-label">{label}</span>
            {/if}
            {#if show_value}{@render values()}{/if}
        </div>
    {/if}

    <div
        class="rs-wrap"
        class:rs-disabled={disabled}
        style="--rs-lo: {low_pct}%; --rs-hi: {high_pct}%;"
    >
        <div class="rs-track">
            <div class="rs-fill"></div>
        </div>
        <input
            class="rs-input"
            type="range"
            {min}
            {max}
            {step}
            {disabled}
            value={low}
            oninput={handle_low}
            aria-label={name ? t('{name} — minimum', { name }) : t('minimum')}
            aria-valuemin={min}
            aria-valuemax={high}
            aria-valuenow={low}
        />
        <input
            class="rs-input"
            type="range"
            {min}
            {max}
            {step}
            {disabled}
            value={high}
            oninput={handle_high}
            aria-label={name ? t('{name} — maximum', { name }) : t('maximum')}
            aria-valuemin={low}
            aria-valuemax={max}
            aria-valuenow={high}
        />
    </div>
    {#if compact && show_value}{@render values()}{/if}
</div>

<style>

    .rs-root {
        --rs-colour:    var(--colour-slider-item);
        /* As Slider's: round at a roundness of 1. */
        --rs-round:     calc(0.125rem * var(--slider-roundness));
        --rs-thumb:     calc(50% * var(--slider-roundness));
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        width:          100%;
    }

    .rs-header {
        display:         flex;
        justify-content: space-between;
        align-items:     baseline;
    }

    .rs-label {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .rs-value {
        font-size:            var(--font-size-xs);
        font-weight:          var(--font-weight-semibold);
        color:                var(--colour-slider-text);
        font-variant-numeric: tabular-nums;
    }

    .rs-wrap {
        position:    relative;
        height:      1.5rem;
        display:     flex;
        align-items: center;
    }

    .rs-disabled {
        opacity:        0.45;
        pointer-events: none;
    }

    .rs-track {
        position:       absolute;
        inset-inline:   0;
        top:            50%;
        transform:      translateY(-50%);
        height:         0.25rem;
        border-radius:  var(--rs-round);
        background:     var(--colour-slider-inner);
        pointer-events: none;
    }

    .rs-fill {
        position:      absolute;
        top:           0;
        bottom:        0;
        inset-inline-start:          var(--rs-lo);
        inset-inline-end:         calc(100% - var(--rs-hi));
        background:    var(--rs-colour);
        border-radius: var(--rs-round);
    }

    .rs-input {
        -webkit-appearance: none;
        appearance:         none;
        position:           absolute;
        inset:              0;
        width:              100%;
        height:             100%;
        background:         transparent;
        pointer-events:     none;
        outline:            none;
        cursor:             pointer;
    }

    .rs-input::-webkit-slider-runnable-track {
        background: transparent;
        height:     0.25rem;
    }

    .rs-input::-webkit-slider-thumb {
        -webkit-appearance: none;
        appearance:         none;
        width:              1.125rem;
        height:             1.125rem;
        border-radius:      var(--rs-thumb);
        background:         var(--colour-bg-surface);
        border:             2px solid var(--rs-colour);
        pointer-events:     auto;
        cursor:             grab;
        transition:         transform   var(--duration-fast) var(--ease-out),
                            box-shadow  var(--duration-fast) var(--ease-out);
    }

    .rs-input::-webkit-slider-thumb:hover,
    .rs-input:focus-visible::-webkit-slider-thumb {
        transform:  scale(1.2);
        box-shadow: 0 0 0 4px color-mix(in srgb, var(--rs-colour) 20%, transparent);
    }

    .rs-input::-moz-range-track {
        background: transparent;
        height:     0.25rem;
    }

    .rs-input::-moz-range-thumb {
        width:          1.125rem;
        height:         1.125rem;
        border-radius:  var(--rs-thumb);
        background:     var(--colour-bg-surface);
        border:         2px solid var(--rs-colour);
        pointer-events: auto;
        cursor:         grab;
        transition:     transform   var(--duration-fast) var(--ease-out),
                        box-shadow  var(--duration-fast) var(--ease-out);
    }

    .rs-input::-moz-range-thumb:hover,
    .rs-input:focus-visible::-moz-range-thumb {
        transform:  scale(1.2);
        box-shadow: 0 0 0 4px color-mix(in srgb, var(--rs-colour) 20%, transparent);
    }

    /* Compact: one row, the label on the left, the track and the values after it. */
    .rs-root.is-compact {
        flex-direction: row;
        align-items:    center;
        min-width:      0;
        height:         var(--control-compact-height);
        padding:        0 var(--control-compact-padding);
        font-size:      var(--control-compact-font-size);
        background:     var(--control-compact-bg);
        border-radius:  calc(var(--control-compact-radius) * var(--slider-roundness));
        box-sizing:     border-box;
    }

    .is-compact .rs-wrap  { flex: 1; min-width: 0; height: 100%; }
    .is-compact .rs-value { font-size: inherit; font-weight: var(--font-weight-regular); white-space: nowrap; }
    .is-compact .rs-input::-webkit-slider-thumb { width: 0.75rem; height: 0.75rem; }
    .is-compact .rs-input::-moz-range-thumb     { width: 0.75rem; height: 0.75rem; }

</style>
