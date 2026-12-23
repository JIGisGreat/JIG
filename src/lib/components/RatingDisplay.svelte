<script lang="ts">

    import { locale, t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        value:       number;
        max?:        number;
        size?:       string;
        label?:      string;
        show_count?: boolean;
        count?:      number;
    }

    let {
        value,
        max        = 5,
        size       = '1rem',
        label,
        show_count = false,
        count,
    }: Props = $props();

    const score = $derived(value.toLocaleString(locale(), { minimumFractionDigits: 1, maximumFractionDigits: 1 }));
    const pct   = $derived(Math.min(Math.max(value / max, 0), 1) * 100);
    const label_text = $derived(
        label ?? t('{n} out of {max} stars', { n: score, max })
    );

</script>

<div class="rd-root" style="--rd-size: {size};">
    <div
        class="rd-stars"
        role="img"
        aria-label={label_text}
    >
        <!-- empty layer -->
        <div class="rd-layer rd-empty">
            {#each { length: max } as _}
                <svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
                </svg>
            {/each}
        </div>
        <!-- filled layer clipped to value percentage -->
        <div class="rd-layer rd-filled" style="width: {pct}%;">
            {#each { length: max } as _}
                <svg viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
                    <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z"/>
                </svg>
            {/each}
        </div>
    </div>

    {#if show_count}
        <span class="rd-meta">
            <span class="rd-score">{score}</span>
            {#if count !== undefined}
                <span class="rd-count">({count.toLocaleString(locale())})</span>
            {/if}
        </span>
    {/if}
</div>

<style>

    .rd-root {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .rd-stars {
        position: relative;
        display:  inline-flex;
        height:   var(--rd-size);
    }

    .rd-layer {
        display: flex;
        gap:     1px;
    }

    .rd-layer svg {
        width:      var(--rd-size);
        height:     var(--rd-size);
        flex-shrink: 0;
    }

    .rd-empty {
        color: var(--colour-border-default);
    }

    .rd-filled {
        position:   absolute;
        top:        0;
        inset-inline-start:       0;
        overflow:   hidden;
        color:      var(--colour-star);
        white-space: nowrap;
    }

    .rd-meta {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .rd-score {
        font-size:            var(--font-size-sm);
        font-weight:          var(--font-weight-semibold);
        color:                var(--colour-text-primary);
        font-variant-numeric: tabular-nums;
    }

    .rd-count {
        font-size: var(--font-size-xs);
        color:     var(--colour-text-secondary);
    }

</style>
