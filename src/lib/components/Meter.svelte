<!-- A measure within a known range (a disk's use, a GPU's temperature), coloured only by how
     near it is to its limit, as the native <meter> is: given `optimum` below `low`, success up to
     `low`, warning up to `high`, error past it; with `optimum` and no `low` or `high`, success
     throughout. A header shows `label` and, at its end, the value or `value_text`. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:       number;
        min?:        number;
        max?:        number;
        low?:        number;
        high?:       number;
        optimum?:    number;
        label?:      string;
        show_value?: boolean;
        unit?:       string;
        /** The value as words, shown at the header's end in place of `value` and `unit`
            ("9.0 GB of 24.0 GB"). */
        value_text?: string;
    }

    let {
        value,
        min        = 0,
        max        = 100,
        low,
        high,
        optimum,
        label,
        show_value = false,
        unit,
        value_text,
    }: Props = $props();

    const _uid = `mt-${Math.floor(Math.random() * 1e8)}`;
    const pct  = $derived(Math.round(((value - min) / (max - min)) * 100));

</script>

<div class="mt-root">
    {#if label || show_value || value_text}
        <div class="mt-header">
            {#if label}
                <label class="mt-label" for={_uid}>{label}</label>
            {/if}
            {#if value_text}
                <span class="mt-value">{value_text}</span>
            {:else if show_value}
                <span class="mt-value">{value}{unit ?? ''}</span>
            {/if}
        </div>
    {/if}
    <meter
        id={_uid}
        class="mt-el"
        {value}
        {min}
        {max}
        {low}
        {high}
        {optimum}
        aria-label={label ? (value_text ? t('{label}: {value}', { label, value: value_text }) : label) : (value_text ?? `${pct}%`)}
    ></meter>
</div>

<style>

    .mt-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    .mt-header {
        display:         flex;
        justify-content: space-between;
        align-items:     baseline;
    }

    .mt-label {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-progress-text);
    }

    .mt-value {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-progress-text);
    }

    .mt-el {
        display:             block;
        width:               100%;
        height:              0.5rem;
        appearance:          none;
        -webkit-appearance:  none;
        border:              none;
        border-radius:       var(--mt-round);
        overflow:            hidden;
        background:          var(--colour-progress-inner);
        /* Round at a roundness of 1: half its height. */
        --mt-round:          calc(0.25rem * var(--progress-roundness));
    }

    /* Chromium */
    .mt-el::-webkit-meter-bar            { background: var(--colour-progress-inner); border: none; border-radius: var(--mt-round); }
    .mt-el::-webkit-meter-optimum-value      { background: var(--colour-feedback-success); border-radius: var(--mt-round); }
    .mt-el::-webkit-meter-suboptimum-value   { background: var(--colour-feedback-warning); border-radius: var(--mt-round); }
    .mt-el::-webkit-meter-even-less-good-value { background: var(--colour-feedback-error); border-radius: var(--mt-round); }

    /* Firefox */
    .mt-el::-moz-meter-bar { border-radius: var(--mt-round); }
    .mt-el:-moz-meter-optimum::-moz-meter-bar          { background: var(--colour-feedback-success); }
    .mt-el:-moz-meter-sub-optimum::-moz-meter-bar      { background: var(--colour-feedback-warning); }
    .mt-el:-moz-meter-sub-sub-optimum::-moz-meter-bar  { background: var(--colour-feedback-error); }

</style>
