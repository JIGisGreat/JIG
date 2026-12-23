<!-- The Resource Manager's toolbar (T): the New menu as buttons, the collections of the window's
     project (CollectionTree.svelte), then All and each kind, each with the catalogues that hold
     it. Drag resources onto a catalogue to file them there, or onto a collection to add them. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import CatalogueTree from './CatalogueTree.svelte';
    import CollectionTree from './CollectionTree.svelte';
    import { ALL, UNASSIGNED } from './library.svelte.ts';
    import { newItems } from './resource-menus.ts';
    import type { ResourceView } from './resource-view.svelte.ts';
    import { KINDS } from './resources.svelte.ts';

    interface Props {
        rv: ResourceView;
    }

    let { rv }: Props = $props();

    const space = $derived(rv.space);

    /** The catalogue chosen in a tree, or none while another tree's is. */
    const chosen_in = (tree: string) =>
        rv.collection ? null : rv.kind === tree ? (rv.known.has(space.catalogue) || space.catalogue === UNASSIGNED ? space.catalogue : ALL) : null;

    const toggle = (id: string) => (space.expanded = space.expanded.includes(id) ? space.expanded.filter((x) => x !== id) : [...space.expanded, id]);
    const move = (keys: string[], catalogue: string | null) => rv.move(keys, catalogue);

</script>

<div class="rm-panel nowheel">
    <!-- The header's New menu as buttons, its separators as gaps. -->
    <div class="rm-actions" role="group" aria-label={t('New')}>
        {#each newItems(rv) as item (item.id)}
            <span class="rm-new" class:is-apart={item.separator}>
                <Button size="xs" compact variant="ghost" icon={item.icon} aria_label={item.label} tooltip={item.id === 'catalogue' ? tip('New Catalogue (inside the one shown)') : item.id === 'collection' ? tip('New Collection (inside the one shown, or in the project)') : tip('{action} (in the catalogue shown)', { action: item.label ?? '' })} onclick={item.onclick} />
            </span>
        {/each}
    </div>
    <div class="rm-trees" role="tree" aria-label={t('Catalogues')}>
        <CollectionTree {rv} />
        <CatalogueTree
            label={t('All')}
            icon="lucide:library"
            selected={chosen_in('all')}
            expanded={space.expanded}
            assets={rv.filtered}
            open={rv.trees.includes('all')}
            onopen={() => rv.toggleTree('all')}
            onselect={(id) => rv.choose('all', id)}
            ontoggle={toggle}
            onmove={move}
        />
        {#each KINDS as k (k.kind)}
            <CatalogueTree
                label={k.label}
                icon={k.icon}
                used_only
                selected={chosen_in(k.kind)}
                expanded={space.expanded}
                assets={rv.filtered.filter((r) => r.kind === k.kind)}
                open={rv.trees.includes(k.kind)}
                onopen={() => rv.toggleTree(k.kind)}
                onselect={(id) => rv.choose(k.kind, id)}
                ontoggle={toggle}
                onmove={move}
            />
        {/each}
    </div>
</div>

<style>

    .rm-panel {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        min-height:     0;
        padding:        var(--space-2xs);
    }

    .rm-actions {
        display:         flex;
        flex-wrap:       wrap;
        justify-content: center;
        row-gap:         var(--space-3xs);
    }

    .rm-new { display: contents; }
    .rm-new.is-apart > :global(.btn) { margin-inline-start: var(--space-xs); }

    .rm-trees {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        overflow-y:     auto;
    }

</style>
