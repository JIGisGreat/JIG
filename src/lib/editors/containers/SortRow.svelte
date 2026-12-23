<!-- A Containers list's headings (docs/editors/containers/editor.md): each column's, those
     the engine sorts by sorting the whole list when clicked, again the other way. It stays at the
     top of the list as it scrolls, on the grid its list's rows share (`--rows-cols`). -->
<script lang="ts">

    import SortHeading from '#lib/components/SortHeading.svelte';
    import type { Column } from './container-words.ts';
    import type { ContainersView } from './containers-view.svelte.ts';

    interface Props {
        cv:      ContainersView;
        columns: Column[];
    }

    let { cv, columns }: Props = $props();

    function sortBy(key: string) {
        const kind = cv.space.kind;
        const now = cv.space.sorts[kind] ?? { by: '', desc: false };
        // The engine's own order is by name: the first column's heading starts there.
        const by = now.by || columns[0].key;
        const sort = by === key ? { by: key, desc: !now.desc } : { by: key, desc: false };
        cv.space.sorts = { ...cv.space.sorts, [kind]: sort };
    }

    const sorted = (key: string) => {
        const now = cv.sort.by || columns[0].key;
        return now === key ? (cv.sort.desc ? 'desc' : 'asc') : null;
    };

</script>

<div class="sr" role="row">
    {#each columns as c (c.key)}
        {#if c.sorts}
            <SortHeading label={c.label} sorted={sorted(c.key)} align={c.align ?? 'left'} onclick={() => sortBy(c.key)} />
        {:else}
            <div class="sr-label" class:is-end={c.align === 'right'} role="columnheader">{c.label}</div>
        {/if}
    {/each}
</div>

<style>

    .sr {
        position:              sticky;
        top:                   0;
        z-index:               var(--z-raised);
        display:               grid;
        grid-template-columns: var(--rows-cols);
        align-items:           center;
        column-gap:            var(--space-sm);
        min-width:             var(--rows-min, 0);
        min-height:            1.6rem;
        padding:               0 var(--space-sm);
        background:            var(--colour-bg-base);
        border-bottom:         var(--border-width-sm) solid var(--colour-border-default);
        color:                 var(--colour-text-tertiary);
        font-size:             var(--font-size-xs);
    }

    .sr-label {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .sr-label.is-end { text-align: end; }

</style>
