<!-- The File Browser's Thumbnails display: a card per file, an image's own picture, a PDF's first
     page or a video's frame as the engine draws it (`file-pictures.ts`; its icon when it can't: a
     PDF that needs a password), or its icon,
     at the area's thumbnail size; at 32 or less each is a row, its icon beside its name. A long
     folder's are drawn a page at a time as it's scrolled (`Paging`). -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { Paging } from '#lib/components/paging.svelte.ts';
    import TextField from '#lib/components/TextField.svelte';
    import type { Browser } from './browser.svelte.ts';
    import { dragover, dragstart, drop, finishRename, renameKey } from './file-ops.ts';
    import { filePicture } from './file-pictures.ts';
    import { fileIcon } from './files.svelte.ts';

    interface Props {
        b: Browser;
    }

    let { b }: Props = $props();

    /** A long folder's cards drawn a page at a time as it's scrolled, the one brought into view
        last (`b.reach`) always among them; drawn afresh from the first page in another folder. */
    const paging = new Paging(200, 300);
    $effect(() => {
        void b.space.path;
        paging.reset();
        untrack(() => (b.reach = -1));
    });
    const drawn = $derived(paging.slice(b.shown, b.reach));

    /** Files whose picture couldn't be drawn, shown by their icon. */
    let unseen = $state(new Set<string>());

</script>

<div class="fb-grid" class:is-small={b.thumb <= 32} style:--thumb="{b.thumb / 16}rem" role="listbox" aria-label={t('Files')} aria-multiselectable="true">
    {#each drawn as entry (entry.path)}
        {@const selected = b.picked.has(entry.path)}
        {@const picture = unseen.has(entry.path) ? undefined : filePicture(entry, b.thumb)}
        <div
            class="fb-card"
            class:fb-card--selected={selected}
            class:fb-card--drop={b.drop_target === entry.path}
            style:opacity={b.dim(entry)}
            data-path={entry.path}
            role="option"
            aria-selected={selected}
            tabindex="-1"
            draggable={b.renaming !== entry.path}
            data-tooltip={entry.path}
            onclick={(e) => b.click(e, entry)}
            ondblclick={() => b.open(entry)}
            onkeydown={() => undefined}
            oncontextmenu={(e) => b.openMenu(e, entry)}
            ondragstart={(e) => dragstart(b, e, entry)}
            ondragover={(e) => entry.kind === 'folder' && dragover(b, e, entry.path)}
            ondragleave={() => b.drop_target === entry.path && (b.drop_target = null)}
            ondrop={(e) => entry.kind === 'folder' && drop(b, e, entry.path)}
        >
            <div class="fb-thumb">
                {#if picture}
                    <img src={picture} alt="" loading="lazy" draggable="false" onerror={() => { unseen = new Set(unseen).add(entry.path); }} />
                {:else}
                    <Icon icon={fileIcon(entry)} size={b.thumb_icon} colour={entry.kind === 'folder' ? 'var(--colour-primary)' : 'currentColor'} />
                {/if}
            </div>
            {#if b.renaming === entry.path}
                <TextField compact aria_label={t('New name')} bind:value={b.new_name} onkeydown={(e) => renameKey(b, e)} onblur={() => void finishRename(b)} />
            {:else}
                <div class="fb-card-name">{entry.name}</div>
            {/if}
        </div>
    {/each}
    {#if drawn.length < b.shown.length}<div class="fb-more" {@attach paging.more}></div>{/if}
</div>

<style>

    /* Each card as wide as its thumbnail (`--thumb`), and wide enough for a name. */
    .fb-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(max(var(--thumb) + 2 * var(--space-xs), 5rem), 1fr));
        gap:                   var(--space-xs);
    }

    /* Where the next page is asked for: a whole row of the grid, at its end. */
    .fb-more { grid-column: 1 / -1; height: 1px; }

    .fb-card {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-3xs);
        padding:        var(--space-xs);
        border-radius:  calc(var(--radius-md) * var(--list-item-roundness));
        font-size:      var(--font-size-xs);
        text-align:     center;
        min-width:      0;
        user-select:    none;
    }

    .fb-card:hover { background: var(--colour-state-hover); }

    .fb-card--selected,
    .fb-card--selected:hover { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }

    .fb-card--drop { box-shadow: inset 0 0 0 var(--border-width-md) var(--colour-primary); }

    .fb-card-name {
        width:         100%;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .fb-thumb {
        display:         flex;
        flex-shrink:     0;
        align-items:     center;
        justify-content: center;
        width:           var(--thumb);
        aspect-ratio:    1;
        overflow:        hidden;
        border-radius:   var(--radius-md);
        background:      var(--colour-bg-surface);
        color:           var(--colour-text-secondary);
    }

    .fb-thumb img {
        width:      100%;
        height:     100%;
        object-fit: contain;
    }

    /* Small thumbnails: rows, the icon beside the name, in columns a name fits. */
    .fb-grid.is-small {
        grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
        gap:                   0 var(--space-xs);
    }

    .is-small .fb-card {
        flex-direction: row;
        gap:            var(--space-xs);
        padding:        var(--space-3xs) var(--space-xs);
        text-align:     start;
    }

    .is-small .fb-thumb {
        border-radius: var(--radius-sm);
        background:    none;
    }

    .is-small .fb-card-name { flex: 1; width: auto; min-width: 0; }

</style>
