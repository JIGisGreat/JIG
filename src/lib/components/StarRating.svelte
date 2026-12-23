<script lang="ts">

    import CompactLabel from './CompactLabel.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value?:    number;
        max?:      number;
        /** A star's size: 1.5rem, or a little under the row's height when compact. */
        size?:     string;
        label?:    string;
        disabled?: boolean;
        /** One dense row (`--control-compact-*`): the label on the left, the stars on the right. */
        compact?:  boolean;
        onchange?: (value: number) => void;
    }

    let {
        value    = $bindable(0),
        max      = 5,
        size,
        label,
        disabled = false,
        compact  = false,
        onchange,
    }: Props = $props();

    const _uid  = `star-${Math.random().toString(36).slice(2, 7)}`;
    let hovered = $state(0);
    const star  = $derived(size ?? (compact ? 'calc(var(--control-compact-height) - 0.25rem)' : '1.5rem'));

    function rate(idx: number) {
        if (disabled) return;
        value = idx === value ? 0 : idx;
        onchange?.(value);
    }

</script>

<div class="sr-root" class:sr-disabled={disabled} class:is-compact={compact}>
    {#if label}
        {#if compact}
            <CompactLabel text={label} id="{_uid}-label" fill />
        {:else}
            <div class="sr-legend" id="{_uid}-label">{label}</div>
        {/if}
    {/if}
    <div class="sr-stars" role="radiogroup" aria-labelledby={label ? `${_uid}-label` : undefined} aria-label={label ? undefined : t('Star rating')} style="--sr-size: {star};">
        {#each { length: max } as _, i}
            {@const idx = i + 1}
            {@const on  = idx <= (hovered || value)}
            <button
                id="{_uid}-{idx}"
                class="sr-btn"
                class:sr-on={on}
                type="button"
                aria-label={t('{n} out of {max} stars', { n: idx, max })}
                aria-pressed={idx === value}
                {disabled}
                onclick={() => rate(idx)}
                onmouseenter={() => { if (!disabled) hovered = idx; }}
                onmouseleave={() => { hovered = 0; }}
                onfocus={() =>    { if (!disabled) hovered = idx; }}
                onblur={() =>     { hovered = 0; }}
            >
                {#if on}
                    <svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
                        <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
                    </svg>
                {:else}
                    <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                        <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
                    </svg>
                {/if}
            </button>
        {/each}
    </div>
    {#if value > 0 && !compact}
        <p class="sr-count" aria-live="polite">{t('{n} of {max}', { n: value, max })}</p>
    {/if}
</div>

<style>

    .sr-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .sr-legend {
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
        margin-bottom: var(--space-xs);
        display:       block;
    }

    .sr-stars {
        display: flex;
        gap:     2px;
    }

    .sr-btn {
        all:      unset;
        display:  flex;
        width:    var(--sr-size);
        height:   var(--sr-size);
        cursor:   pointer;
        color:    var(--colour-border-default);
        transition: color     var(--duration-fast) var(--ease-out),
                    transform var(--duration-fast) var(--ease-spring);
    }

    .sr-btn svg {
        width:  100%;
        height: 100%;
    }

    .sr-btn:not(:disabled):hover,
    .sr-btn:not(:disabled):focus-visible {
        transform: scale(1.2);
        outline:   none;
    }

    .sr-on {
        color: var(--colour-star);
    }

    .sr-count {
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
        margin:    0;
    }

    /* Compact: one row, the label on the left and the stars on the right. */
    .sr-root.is-compact {
        flex-direction: row;
        align-items:    center;
        gap:            var(--space-xs);
        width:          100%;
        min-width:      0;
        height:         var(--control-compact-height);
        font-size:      var(--control-compact-font-size);
    }

    .is-compact .sr-stars { gap: 1px; margin-inline-start: auto; }

    .sr-disabled {
        opacity:        0.45;
        pointer-events: none;
    }

</style>
