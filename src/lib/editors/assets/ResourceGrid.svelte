<!-- The Resource Manager's Thumbnails display: a tile per resource (ResourceTile.svelte), an
     image, an asset's preview, an agent's picture or its kind's icon, with its marks (an asset, unsaved changes); at
     32 or less each is a row, its marks after its name. The arrow keys move the selection across
     it (`ResourceView.step`). -->
<script lang="ts">

    import { oneTabStop } from '#lib/utils/one_tab_stop.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { pictureUrl } from '#lib/editors/chat/agents.svelte.ts';
    import { previewUrl } from '#lib/app/picture-urls.ts';
    import { thumbnailUrl } from './images.svelte.ts';
    import type { ResourceView } from './resource-view.svelte.ts';
    import ResourceTile from './ResourceTile.svelte';

    interface Props {
        rv: ResourceView;
    }

    let { rv }: Props = $props();

    // Tiles out of view skip their contents (`content-visibility: auto`, ResourceTile.svelte), and
    // the browser keeps each one's size from when it was last drawn, which a change of tile size
    // makes wrong: the scrollbar would jump and the last tile move as they're drawn again. So a
    // drawn tile that leaves the view is hidden for a frame, which drops what it kept, and it
    // takes its size from the tile's own, right at any size (H187). Its contents aren't touched.
    const watch = (grid: HTMLElement) => {
        const drawn = new WeakSet<Element>();
        const changed = (e: Event) => {
            const tile = e.target as HTMLElement;
            if (!(e as ContentVisibilityAutoStateChangeEvent).skipped) return void drawn.add(tile);
            if (!drawn.delete(tile)) return;
            tile.style.contentVisibility = 'hidden';
            requestAnimationFrame(() => requestAnimationFrame(() => (tile.style.contentVisibility = '')));
        };
        grid.addEventListener('contentvisibilityautostatechange', changed, true);
        return () => grid.removeEventListener('contentvisibilityautostatechange', changed, true);
    };

</script>

<div class="rm-grid" class:is-small={rv.small} style:--thumb="{rv.thumb / 16}rem" role="listbox" aria-label={t('Resources')} aria-multiselectable="true" bind:this={rv.grid}
    {@attach watch} {@attach oneTabStop(() => ({ items: '.rt[tabindex="0"]', chosen: '.rt.is-selected[tabindex="0"]', arrows: 'grid' }))}>
    {#each rv.shown as r (r.key)}
        {#snippet marks()}
            {#if r.asset && r.kind !== 'skill' && r.kind !== 'prompt'}
                <div class="rm-asset" role="img" aria-label={t('An asset: offered for reuse')} data-tooltip={tip('An asset: offered for reuse')}><Icon icon="lucide:bookmark" size="0.875rem" colour="currentColor" /></div>
            {/if}
            {#if r.unsaved}
                <div class="rm-dot" data-tooltip={r.workflow?.saved ? tip('Unsaved changes') : tip('Not saved yet')}>●</div>
            {/if}
        {/snippet}
        <ResourceTile
            name={r.name}
            sub={rv.thumb > 16 ? r.sub : undefined}
            picture={r.preview ? previewUrl(r.preview, r.library?.id) : r.agent?.avatar ? pictureUrl(r.agent, 'avatar') : r.image ? thumbnailUrl(r.image.key) : undefined}
            whole={!!r.preview || (!r.agent?.avatar && !!r.image)}
            icon={r.icon}
            icon_size={rv.thumb_icon}
            selected={rv.picked.has(r.key)}
            small={rv.small}
            {marks}
            attrs={rv.item(r)}
        />
    {/each}
</div>

<style>

    /* Each card as wide as its thumbnail (`--thumb`), and wide enough for a name. */
    .rm-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(max(var(--thumb) + 2 * var(--space-xs), 6rem), 1fr));
        gap:                   var(--space-xs);
    }

    .rm-asset {
        position: absolute;
        top:      var(--space-3xs);
        inset-inline-start:     var(--space-2xs);
        display:  flex;
        color:    var(--colour-primary);
    }

    .rm-dot {
        position:  absolute;
        top:       var(--space-3xs);
        inset-inline-end:     var(--space-2xs);
        color:     var(--colour-feedback-warning);
        font-size: var(--font-size-xs);
    }

    /* Small thumbnails: rows, in columns a name fits. */
    .rm-grid.is-small {
        grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
        gap:                   0 var(--space-xs);
    }

    .is-small .rm-asset,
    .is-small .rm-dot { position: static; }

</style>
