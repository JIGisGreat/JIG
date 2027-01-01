<!-- The AutoFilter's buttons (docs/editors/spreadsheet.md#sorting-and-filtering): one at the end of
     each header cell of the filter's columns in view, as Calc draws them, a filtered column's
     marked; each opens the column's `FilterPanel`. Drawn by `SheetGrid.svelte` over its cells. -->
<script lang="ts">

    import { tip } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import Popover from '#lib/components/Popover.svelte';
    import FilterPanel from './FilterPanel.svelte';
    import type { SheetView } from './sheet-view.svelte.ts';

    interface Props {
        view:    SheetView;
        /** The columns drawn, and each one's left edge (one more than columns). */
        shown:   number[];
        lefts:   Float64Array;
        /** The header row's top and height, as drawn. */
        y:       number;
        h:       number;
    }

    let { view, shown, lefts, y, h }: Props = $props();

    const filter = $derived(view.meta?.filter);
    const columns = $derived(filter ? shown.filter((c) => c >= filter.left && c <= filter.right) : []);
    /** The column whose panel is open. */
    let opened = $state<number | null>(null);
    /** The button that opened it, which has focus again once Escape closes it. */
    let button: HTMLElement | null = null;

    // The grid's keys are left alone while a panel is open.
    $effect(() => {
        view.filtering = opened !== null;
        return () => (view.filtering = false);
    });

    function close(refocus = false) {
        opened = null;
        if (refocus) button?.focus({ preventScroll: true });
    }

</script>

{#if filter && h > 0}
    {#each columns as c (c)}
        {@const on = String(c) in filter.columns}
        <div class="fb" style:inset-inline-start="{lefts[c + 1] - h}px" style:inset-block-start="{y}px" style:width="{h}px" style:height="{h}px">
            <!-- `nested`: its Condition is a picker of its own, portaled after the panel. -->
            <Popover nested width="16rem" align="end" bind:open={() => opened === c, (v) => (opened = v ? c : opened === c ? null : opened)} label={tip('Filter this column')}>
                {#snippet trigger()}
                    <button
                        type="button"
                        class="fb-button"
                        class:is-on={on}
                        aria-label={on ? tip('Filtered: change the filter') : tip('Filter this column')}
                        data-tooltip={on ? tip('Filtered: change the filter') : tip('Filter this column')}
                        onpointerdown={(e) => e.stopPropagation()}
                        onclick={(e) => (button = e.currentTarget)}
                        onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && e.stopPropagation()}
                    ><Icon icon={on ? 'lucide:filter' : 'lucide:chevron-down'} size="0.75rem" /></button>
                {/snippet}
                <FilterPanel {view} column={c} onclose={close} />
            </Popover>
        </div>
    {/each}
{/if}

<style>

    .fb {
        position:        absolute;
        display:         flex;
        align-items:     center;
        justify-content: center;
        z-index:         var(--z-raised);
    }

    .fb-button {
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           calc(100% - 0.25rem);
        height:          calc(100% - 0.25rem);
        padding:         0;
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-sm);
        background:      var(--colour-bg-subtle);
        color:           var(--colour-text-secondary);
        cursor:          pointer;
    }

    .fb-button:hover        { color: var(--colour-text-primary); }
    .fb-button.is-on        { color: var(--colour-accent); border-color: var(--colour-accent); }
    .fb-button:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

</style>
