<!-- A list set by hand, as Blender's UI lists are (docs/graph/model.md#sockets-and-types): its items
     in rows, one selected, with Add, Remove, Move Up and Move Down beside them acting on it, and
     the selected item's own fields under them (`detail`). The caller keeps the items: a row draws
     what `row` gives for an index, and each button calls back with one. The arrow keys move the
     selection; the rows scroll past `rows` of them, so a long list stays its height. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from './Button.svelte';

    interface Props {
        label:      string;
        /** How many items there are. */
        count:      number;
        /** A row's text for the item at an index. */
        row:        Snippet<[number]>;
        /** The selected item's fields, under the rows. */
        detail?:    Snippet<[number]>;
        /** An item added at the end, then selected. */
        onadd:      () => void;
        onremove:   (index: number) => void;
        /** An item moved by `by` places, the selection following it. */
        onmove:     (index: number, by: number) => void;
        /** What the empty list says. */
        empty?:     string;
        /** How many rows show before the list scrolls. */
        rows?:      number;
        compact?:   boolean;
    }

    let { label, count, row, detail, onadd, onremove, onmove, empty, rows = 6, compact = true }: Props = $props();

    let chosen = $state(0);
    const at = $derived(Math.max(0, Math.min(chosen, count - 1)));
    let box = $state<HTMLDivElement>();

    /** The row at `i` selected and scrolled into view; one just added is selected once it's there. */
    function select(i: number) {
        chosen = Math.max(0, i);
        requestAnimationFrame(() => box?.querySelector<HTMLElement>(`[data-row="${at}"]`)?.scrollIntoView({ block: 'nearest' }));
    }

    function add() {
        onadd();
        select(count);
    }

    function move(by: number) {
        const to = at + by;
        if (to < 0 || to >= count) return;
        onmove(at, by);
        select(to);
    }

    function keydown(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            const by = e.key === 'ArrowDown' ? 1 : -1;
            if (e.altKey) move(by);
            else select(Math.min(at + by, count - 1));
            requestAnimationFrame(() => box?.querySelector<HTMLElement>(`[data-row="${at}"]`)?.focus());
        } else if (e.key === 'Home' || e.key === 'End') {
            e.preventDefault();
            select(e.key === 'Home' ? 0 : count - 1);
        }
    }

</script>

<div class="li" class:is-compact={compact} role="group" aria-label={label}>
    <div class="li-label">{label}</div>
    <div class="li-body">
        <div class="li-rows" bind:this={box} role="listbox" tabindex={count ? undefined : -1} aria-label={label} style:--li-rows={rows} onkeydown={keydown}>
            {#each { length: count } as _, i (i)}
                <div
                    class="li-row"
                    class:is-selected={i === at}
                    role="option"
                    aria-selected={i === at}
                    tabindex={i === at ? 0 : -1}
                    data-row={i}
                    onclick={() => select(i)}
                    onkeydown={(e) => e.key === 'Enter' && select(i)}
                >{@render row(i)}</div>
            {:else}
                <div class="li-empty">{empty ?? t('No items yet')}</div>
            {/each}
        </div>
        <div class="li-buttons">
            <Button size="xs" compact variant="ghost" icon="lucide:plus" aria_label={t('Add Item')} tooltip={tip('Add an item at the end')} onclick={add} />
            <Button size="xs" compact variant="ghost" icon="lucide:minus" aria_label={t('Remove Item')} tooltip={tip('Remove the selected item')} disabled={!count} onclick={() => onremove(at)} />
            <Button size="xs" compact variant="ghost" icon="lucide:chevron-up" aria_label={t('Move Up')} tooltip={tip('Move the selected item up ({key})', { key: t('Alt+Up', null, 'key') })} disabled={at <= 0} onclick={() => move(-1)} />
            <Button size="xs" compact variant="ghost" icon="lucide:chevron-down" aria_label={t('Move Down')} tooltip={tip('Move the selected item down ({key})', { key: t('Alt+Down', null, 'key') })} disabled={at >= count - 1} onclick={() => move(1)} />
        </div>
    </div>
    {#if detail && count}
        <div class="li-detail">{@render detail(at)}</div>
    {/if}
</div>

<style>

    .li {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .li-label {
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    .is-compact .li-label {
        font-size:   var(--control-compact-font-size);
        font-weight: var(--font-weight-regular);
        color:       var(--control-compact-label);
    }

    .li-body {
        display: flex;
        gap:     var(--space-3xs);
    }

    .li-rows {
        flex:          1;
        min-width:     0;
        max-height:    calc(var(--li-rows) * 1.5rem + 2 * var(--space-3xs));
        overflow-y:    auto;
        padding:       var(--space-3xs);
        background:    var(--control-compact-bg);
        border-radius: calc(var(--control-compact-radius) * var(--field-roundness));
    }

    .li-row {
        display:       flex;
        align-items:   center;
        min-height:    1.5rem;
        padding-inline: var(--space-2xs);
        overflow:      hidden;
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        color:         var(--colour-list-item-text);
        font-size:     var(--control-compact-font-size);
        text-overflow: ellipsis;
        white-space:   nowrap;
        cursor:        default;
        user-select:   none;
    }

    .li-row:hover { background: var(--colour-state-hover); }

    .li-row.is-selected {
        background: var(--colour-list-item-inner-selected);
        color:      var(--colour-list-item-text-selected);
    }

    .li-row:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .li-empty {
        padding:   var(--space-3xs) var(--space-2xs);
        color:     var(--colour-text-tertiary);
        font-size: var(--control-compact-font-size);
    }

    .li-buttons {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .li-detail {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        padding-inline-start: var(--space-xs);
        border-inline-start: var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
