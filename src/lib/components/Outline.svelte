<!-- A document's outline: its headings, or a script's scenes, each under the one it's in, as a tree
     that folds by `TreeArrow`. The entry being read is marked and kept in sight in the outline's
     own scrolling; clicking one, or Enter on it, goes there (`ongo`). Folds are the outline's own,
     or the caller's to keep (`folded` and `onfold`, by each entry's `key`). The tree is worked out
     in one pass (`outline.ts`), never by recursion, and drawn only where it's in view once it's
     long (`VirtualList`), so a text of thousands of headings costs no more than a short one. The
     entries are the document's own words, never translated. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { SvelteSet } from 'svelte/reactivity';
    import TreeArrow from './TreeArrow.svelte';
    import VirtualList from './VirtualList.svelte';
    import { outlineLevels, outlineRows, rowFor, type OutlineEntry, type OutlineRow } from './outline.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        entries:     readonly OutlineEntry[];
        /** The entry being read, an index into `entries`, or -1. */
        at?:         number;
        ongo:        (index: number) => void;
        /** Shown when there are no entries. */
        empty?:      string;
        aria_label?: string;
        /** The keys of the entries folded, kept by the caller, who changes them on `onfold`. */
        folded?:     readonly string[];
        onfold?:     (key: string) => void;
    }

    let { entries, at = -1, ongo, empty, aria_label, folded: kept, onfold }: Props = $props();

    const own = new SvelteSet<string>();
    const folded: ReadonlySet<string> = $derived(kept ? new Set(kept) : own);

    const rows = $derived(outlineRows(entries, folded));
    const under = $derived(outlineLevels(entries).under);
    /** The row standing for the entry being read: its own, or the one it's folded under. */
    const marked = $derived(rowFor(rows, under, at));

    function fold(row: OutlineRow) {
        if (onfold) onfold(row.key);
        else if (own.has(row.key)) own.delete(row.key);
        else own.add(row.key);
    }

    let list: VirtualList<OutlineRow> | undefined = $state();
    let box = $state<HTMLDivElement>();

    // The entry being read kept in sight, in the outline's own scrolling only.
    $effect(() => {
        const i = marked;
        if (i >= 0 && box) untrack(() => list?.reveal(i));
    });

    function keydown(e: KeyboardEvent, row: OutlineRow, i: number) {
        const open = row.parent && !folded.has(row.key);
        if (e.key === 'Enter' || e.key === ' ') ongo(row.index);
        else if (e.key === 'ArrowRight' && row.parent && !open) fold(row);
        else if (e.key === 'ArrowLeft' && open) fold(row);
        else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            const next = i + (e.key === 'ArrowDown' ? 1 : -1);
            if (next < 0 || next >= rows.length) return;
            list?.reveal(next);
            requestAnimationFrame(() => box?.querySelector<HTMLElement>(`[data-row="${next}"]`)?.focus());
        } else return;
        e.preventDefault();
        e.stopPropagation();
    }

</script>

{#if entries.length}
    <div class="ol" bind:this={box} role="tree" aria-label={aria_label ?? t('Outline')} translate="no">
        <VirtualList bind:this={list} items={rows} key={(r) => r.key} estimate={24}>
            {#snippet children(row, i)}
                {@const open = row.parent && !folded.has(row.key)}
                <div
                    class="ol-row"
                    class:is-at={i === marked}
                    style:padding-inline-start="calc({row.level} * 0.9rem + var(--space-3xs))"
                    role="treeitem"
                    tabindex="0"
                    aria-level={row.level + 1}
                    aria-expanded={row.parent ? open : undefined}
                    aria-selected={i === marked}
                    aria-current={i === marked ? 'location' : undefined}
                    data-row={i}
                    data-tooltip={entries[row.index].tooltip}
                    onclick={() => ongo(row.index)}
                    onkeydown={(e) => keydown(e, row, i)}
                >
                    {#if row.parent}
                        <TreeArrow {open} ontoggle={() => fold(row)} />
                    {:else}
                        <TreeArrow open={false} leaf />
                    {/if}
                    <div class="ol-label">{entries[row.index].label}</div>
                </div>
            {/snippet}
        </VirtualList>
    </div>
{:else}
    <div class="ol-empty">{empty ?? t('Nothing to outline.')}</div>
{/if}

<style>

    .ol {
        flex:       1;
        min-height: 0;
        overflow-y: auto;
        padding:    var(--space-2xs);
    }

    .ol-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-3xs);
        min-height:    1.5rem;
        padding-inline-end: var(--space-xs);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        color:         var(--colour-list-item-text);
        font-size:     var(--font-size-xs);
        cursor:        default;
        user-select:   none;
    }

    .ol-row:hover { background: var(--colour-state-hover); }

    .ol-row.is-at {
        background: var(--colour-list-item-inner-selected);
        color:      var(--colour-list-item-text-selected);
    }

    .ol-row:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .ol-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .ol-empty {
        padding:   var(--space-sm);
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
