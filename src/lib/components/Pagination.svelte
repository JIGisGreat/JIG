<script lang="ts">
    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    const DOTS       = '...' as const;
    const RANGE_SIZE = 5;

    interface Props {
        total_pages: number;
        page?:      number;
        round?:     boolean;
        /** Small buttons for editors and panels. */
        compact?:   boolean;
        onchange?:  (page: number) => void;
    }

    let {
        total_pages,
        page     = $bindable(1),
        round    = false,
        compact  = false,
        onchange,
    }: Props = $props();

    function page_range(start: number, end: number): number[] {
        return Array.from({ length: end - start + 1 }, (_, i) => i + start);
    }

    const range = $derived((() => {
        if (RANGE_SIZE >= total_pages) return page_range(1, total_pages) as (number | typeof DOTS)[];

        const left  = Math.max(page - 1, 1);
        const right = Math.min(page + 1, total_pages);
        const show_left  = left > 2;
        const show_right = right < total_pages - 2;

        if (!show_left && show_right)  return [...page_range(1, RANGE_SIZE), DOTS, total_pages] as (number | typeof DOTS)[];
        if (show_left && !show_right)  return [1, DOTS, ...page_range(total_pages - RANGE_SIZE + 1, total_pages)] as (number | typeof DOTS)[];
        if (show_left && show_right)   return [1, DOTS, ...page_range(left, right), DOTS, total_pages] as (number | typeof DOTS)[];
        return page_range(1, total_pages) as (number | typeof DOTS)[];
    })());

    function go(target: number) {
        if (target < 1 || target > total_pages || target === page) return;
        page = target;
        onchange?.(target);
    }
</script>

<nav
    class="pagination"
    class:is-round={round}
    class:is-compact={compact}
    aria-label={t('Pagination')}
>
    <!-- Page number strip -->
    <div class="pg-strip">
        {#each range as item, i (i)}
            {#if item === DOTS}
                <button class="pg-btn is-dots" type="button" disabled aria-hidden="true">
                    &hellip;
                </button>
            {:else}
                <button
                    class="pg-btn"
                    class:is-active={item === page}
                    type="button"
                    aria-label={t('Page {n}', { n: item })}
                    aria-current={item === page ? 'page' : undefined}
                    onclick={() => go(item as number)}
                >
                    {item}
                </button>
            {/if}
        {/each}
    </div>

    <!-- Navigation controls -->
    <div class="pg-nav">
        <button
            class="pg-btn pg-icon"
            type="button"
            aria-label={t('First page')}
            disabled={page === 1}
            onclick={() => go(1)}
        >
            <Icon icon="lucide:chevrons-left" size="1rem" />
        </button>
        <button
            class="pg-btn pg-icon"
            type="button"
            aria-label={t('Previous page')}
            disabled={page === 1}
            onclick={() => go(page - 1)}
        >
            <Icon icon="lucide:chevron-left" size="1rem" />
        </button>
        <button
            class="pg-btn pg-icon"
            type="button"
            aria-label={t('Next page')}
            disabled={page === total_pages}
            onclick={() => go(page + 1)}
        >
            <Icon icon="lucide:chevron-right" size="1rem" />
        </button>
        <button
            class="pg-btn pg-icon"
            type="button"
            aria-label={t('Last page')}
            disabled={page === total_pages}
            onclick={() => go(total_pages)}
        >
            <Icon icon="lucide:chevrons-right" size="1rem" />
        </button>
    </div>
</nav>

<style>

    .pagination {
        display:     flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap:   wrap;
        gap:         var(--space-xs);
        width:       100%;
    }

    .pg-strip,
    .pg-nav {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    /* ---- Button base: a Button, its kind's colours (docs/library/themes.md#controls) ---- */

    .pg-btn {
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        width:           2.25rem;
        height:          2.25rem;
        padding:         0;
        border:          var(--border-width-sm) solid var(--colour-button-outline);
        border-radius:   calc(var(--radius-md) * var(--button-roundness));
        background:      var(--colour-button-inner);
        cursor:          pointer;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        font-weight:     var(--font-weight-semibold);
        color:           var(--colour-button-text);
        transition:      background    var(--duration-fast) var(--ease-out),
                         border-color var(--duration-fast) var(--ease-out),
                         color        var(--duration-fast) var(--ease-out);
    }

    .pg-btn:hover:not(:disabled):not(.is-active):not(.is-dots) {
        background:   var(--colour-state-hover);
        border-color: var(--colour-text-secondary);
    }

    .pg-btn:disabled {
        opacity: 0.4;
        cursor:  not-allowed;
    }

    /* Active page: a button selected */

    .pg-btn.is-active {
        background:   var(--colour-button-inner-selected);
        border-color: var(--colour-button-inner-selected);
        color:        var(--colour-button-text-selected);
        cursor:       default;
    }

    /* Dots */

    .pg-btn.is-dots {
        border-color: transparent;
        background:   transparent;
        cursor:       default;
        font-size:    var(--font-size-base);
        letter-spacing: 0.05em;
    }

    /* Icon buttons */

    .pg-btn.pg-icon {
        color: var(--colour-text-tertiary);
    }

    /* Compact variant */

    .is-compact .pg-btn {
        width:     auto;
        min-width: var(--control-compact-height);
        height:    var(--control-compact-height);
        padding:   0 var(--space-2xs);
        font-size: var(--control-compact-font-size);
    }

    /* Round variant */

    .is-round .pg-btn {
        border-radius: var(--radius-pill);
    }

</style>
