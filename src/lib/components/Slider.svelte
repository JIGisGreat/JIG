<script lang="ts">

    import type { Snippet } from 'svelte';
    import CompactLabel from './CompactLabel.svelte';

    interface Props {
        value?:      number;
        min?:        number;
        max?:        number;
        step?:       number;
        label?:      string;
        show_value?: boolean;
        unit?:       string;
        disabled?:   boolean;
        /** One dense row (`--control-compact-*`): with a label, the label on the left, the track
            and the value (`show_value`) after it; without one, a short track for a header that
            `aria_label` names. */
        compact?:    boolean;
        aria_label?: string;
        /** Compact with a label: the label's column this wide, its value's too, so sliders stacked
            one over another line their tracks up (the tray's volumes). */
        label_width?: string;
        /** Compact with a label: drawn before the label in its column (a mute button). */
        lead?:       Snippet;
        tooltip?:    string;
        /** What the value means where it isn't the number: read out, and shown by `show_value`. */
        value_text?: (value: number) => string;
        onchange?:   (value: number) => void;
    }

    let {
        value      = $bindable(50),
        min        = 0,
        max        = 100,
        step       = 1,
        label,
        show_value = false,
        unit       = '',
        disabled   = false,
        compact    = false,
        aria_label,
        label_width,
        lead,
        tooltip,
        value_text,
        onchange,
    }: Props = $props();

    const _uid = `slider-${Math.random().toString(36).slice(2, 7)}`;
    const pct  = $derived(((value - min) / (max - min)) * 100);

    function handle_input(e: Event) {
        value = Number((e.target as HTMLInputElement).value);
        onchange?.(value);
    }

</script>

<div class="sl-root" class:is-compact={compact} class:has-label={compact && !!label} class:is-columns={compact && !!label && !!label_width} data-tooltip={tooltip}>
    {#if !compact && (label || show_value)}
        <div class="sl-header">
            {#if label}
                <label for={_uid} class="sl-label">{label}</label>
            {/if}
            {#if show_value}
                <output for={_uid} class="sl-value" aria-live="polite">{value_text ? value_text(value) : `${value}${unit}`}</output>
            {/if}
        </div>
    {:else if compact && label && (label_width || lead)}
        <div class="sl-lead" style:width={label_width}>
            {@render lead?.()}
            <CompactLabel text={label} for={_uid} fill />
        </div>
    {:else if compact && label}
        <CompactLabel text={label} for={_uid} />
    {/if}
    <input
        id={_uid}
        class="sl-input"
        type="range"
        {min}
        {max}
        {step}
        {disabled}
        bind:value
        oninput={handle_input}
        style="--sl-pct: {pct}%;"
        aria-valuemin={min}
        aria-valuemax={max}
        aria-valuenow={value}
        aria-valuetext={value_text?.(value)}
        aria-label={aria_label}
    />
    {#if compact && label && show_value}
        <output for={_uid} class="sl-value">{value_text ? value_text(value) : `${value}${unit}`}</output>
    {/if}
</div>

<style>

    .sl-root {
        --sl-colour:    var(--colour-slider-item);
        /* Round at a roundness of 1: the track's radius half its height, the thumb's half its size. */
        --sl-round:     calc(0.125rem * var(--slider-roundness));
        --sl-thumb:     calc(50% * var(--slider-roundness));
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        width:          100%;
    }

    .sl-root.is-compact {
        flex-shrink:     0;
        justify-content: center;
        width:           5rem;
        height:          var(--control-compact-height);
    }

    .sl-root.is-compact.has-label {
        flex-direction: row;
        align-items:    center;
        flex-shrink:    1;
        width:          100%;
        min-width:      0;
        padding:        0 var(--control-compact-padding);
        font-size:      var(--control-compact-font-size);
        background:     var(--control-compact-bg);
        border-radius:  calc(var(--control-compact-radius) * var(--slider-roundness));
        box-sizing:     border-box;
    }

    .has-label .sl-input { flex: 1; min-width: 0; }

    /* The label's column, with what's before it, and the value's, each a set width. */
    .sl-lead {
        display:     flex;
        flex-shrink: 0;
        align-items: center;
        gap:         var(--space-3xs);
        min-width:   0;
    }

    .is-columns .sl-value { min-width: 4.5ch; }
    .has-label .sl-value { font-size: inherit; font-weight: var(--font-weight-regular); }

    .sl-header {
        display:         flex;
        justify-content: space-between;
        align-items:     baseline;
    }

    .sl-label {
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    .sl-value {
        margin-inline-start:          auto;
        font-family:          inherit;
        font-size:            var(--font-size-xs);
        font-weight:          var(--font-weight-semibold);
        color:                var(--colour-slider-text);
        font-variant-numeric: tabular-nums;
        min-width:            3ch;
        text-align:           end;
    }

    .sl-input {
        -webkit-appearance: none;
        appearance:         none;
        display:            block;
        width:              100%;
        height:             0.25rem;
        border-radius:      var(--sl-round);
        background:         linear-gradient(
            to right,
            var(--sl-colour)         0%,
            var(--sl-colour)         var(--sl-pct),
            var(--colour-slider-inner) var(--sl-pct),
            var(--colour-slider-inner) 100%
        );
        cursor:  pointer;
        outline: none;
    }

    /* The range input runs from the right under a language written right to left: so does its fill. */
    .sl-input:dir(rtl) {
        background: linear-gradient(
            to left,
            var(--sl-colour)         0%,
            var(--sl-colour)         var(--sl-pct),
            var(--colour-slider-inner) var(--sl-pct),
            var(--colour-slider-inner) 100%
        );
        padding: 0;
        margin:  0;
        transition: opacity var(--duration-fast) var(--ease-out);
    }

    .sl-input:disabled {
        opacity: 0.45;
        cursor:  not-allowed;
    }

    /* Webkit thumb */
    .sl-input::-webkit-slider-thumb {
        -webkit-appearance: none;
        appearance:         none;
        width:              1.125rem;
        height:             1.125rem;
        border-radius:      var(--sl-thumb);
        background:         var(--colour-bg-surface);
        border:             2px solid var(--sl-colour);
        cursor:             pointer;
        transition:         transform   var(--duration-fast) var(--ease-out),
                            box-shadow  var(--duration-fast) var(--ease-out);
    }

    .sl-input:not(:disabled):hover::-webkit-slider-thumb,
    .sl-input:not(:disabled):focus-visible::-webkit-slider-thumb {
        transform:  scale(1.2);
        box-shadow: 0 0 0 4px color-mix(in srgb, var(--sl-colour) 20%, transparent);
    }

    /* Firefox thumb */
    .sl-input::-moz-range-thumb {
        width:         1.125rem;
        height:        1.125rem;
        border-radius: var(--sl-thumb);
        background:    var(--colour-bg-surface);
        border:        2px solid var(--sl-colour);
        cursor:        pointer;
        transition:    transform   var(--duration-fast) var(--ease-out),
                       box-shadow  var(--duration-fast) var(--ease-out);
    }

    .sl-input:not(:disabled):hover::-moz-range-thumb,
    .sl-input:not(:disabled):focus-visible::-moz-range-thumb {
        transform:  scale(1.2);
        box-shadow: 0 0 0 4px color-mix(in srgb, var(--sl-colour) 20%, transparent);
    }

    .is-compact .sl-input::-webkit-slider-thumb { width: 0.75rem; height: 0.75rem; }
    .is-compact .sl-input::-moz-range-thumb     { width: 0.75rem; height: 0.75rem; }

    .sl-input::-moz-range-progress {
        height:        0.25rem;
        border-radius: var(--sl-round);
        background:    var(--sl-colour);
    }

    .sl-input::-moz-range-track {
        height:        0.25rem;
        border-radius: var(--sl-round);
        background:    var(--colour-slider-inner);
    }

</style>
