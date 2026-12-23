<!-- The file dialog's Resources (docs/graph/images/image-values.md#images-as-resources): the images
     kept as resources, searched by name, description and catalogue, for a dialog that picks a
     picture. Picking one gives the request its reference, `image:<id>`, which the engine copies as
     it would a file. Its tiles are the Resource Manager's (ResourceTile.svelte), and the arrow keys
     move across them as there (`gridMove`). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import { matches } from '#lib/utils/search.ts';
    import type { FileDialogRequest } from '#lib/editors/files/file-dialog.svelte.ts';
    import { gridMove, reveal } from '#lib/app/grid-keys.ts';
    import { imageResources, loadImages, thumbnailUrl } from './images.svelte.ts';
    import ResourceTile from './ResourceTile.svelte';

    interface Props {
        dialog: FileDialogRequest;
        /** The dialog is done, picked or cancelled. */
        ondone: () => void;
    }

    let { dialog, ondone }: Props = $props();

    let query = $state('');
    let selected = $state<string | null>(null);

    $effect(() => { if (!imageResources.loaded) void loadImages(); });

    const shown = $derived(imageResources.list
        .filter((i) => matches(query, i.name, i.description, i.catalogue))
        .sort((a, b) => a.name.localeCompare(b.name)));

    async function pick(key = selected) {
        // Closing the dialog clears the request, so it's taken first.
        const request = dialog;
        if (!key) return;
        ondone();
        await request.onpick(key);
    }

    function cancel() {
        dialog.oncancel?.();
        ondone();
    }

    function keys(e: KeyboardEvent) {
        const grid = e.currentTarget as HTMLElement;
        const to = gridMove(e.key, shown.findIndex((i) => i.key === selected), shown.length, grid);
        if (to !== null) {
            e.preventDefault();
            selected = shown[to].key;
            reveal(grid, selected);
        } else if (e.key === 'Enter' && selected) {
            e.preventDefault();
            void pick();
        }
    }

</script>

<div class="ip">
    <div class="ip-search"><SearchInput compact fill aria_label={t('Search images')} placeholder={t('Search images')} bind:value={query} /></div>
    <div class="ip-grid" style:--thumb="6rem" role="listbox" aria-label={t('Images')} tabindex="0" onkeydown={keys}>
        {#each shown as image (image.key)}
            <ResourceTile
                name={image.name}
                picture={thumbnailUrl(image.key)}
                whole
                selected={selected === image.key}
                attrs={{
                    role: 'option',
                    tabindex: -1,
                    'aria-selected': selected === image.key,
                    'data-key': image.key,
                    'data-tooltip': t('{name}, {width} × {height}', { name: image.name, width: image.width, height: image.height }),
                    onclick: () => (selected = image.key),
                    ondblclick: () => void pick(image.key)
                }}
            />
        {:else}
            <div class="ip-empty">
                {imageResources.loaded && !imageResources.list.length
                    ? t('No images are kept as resources yet: import them in the Resource Manager, or keep one from a Preview.')
                    : imageResources.loaded ? t('Nothing matches.') : t('Loading…')}
            </div>
        {/each}
    </div>
</div>
<div class="ip-bar">
    <div class="ip-bar-name">{shown.find((i) => i.key === selected)?.name ?? t('Choose an image')}</div>
    <Button size="sm" compact variant="ghost" onclick={cancel}>{t('Cancel')}</Button>
    <Button size="sm" compact icon={dialog.action_icon} disabled={!selected} onclick={() => void pick()}>{dialog.action}</Button>
</div>

<style>

    .ip {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
    }

    .ip-search { padding: var(--space-xs); }

    .ip-grid {
        flex:                  1;
        min-height:            0;
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(calc(var(--thumb) + 2 * var(--space-xs)), 1fr));
        grid-auto-rows:        min-content;
        gap:                   var(--space-xs);
        padding:               var(--space-xs);
        overflow-y:            auto;
    }

    .ip-grid:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .ip-empty {
        grid-column: 1 / -1;
        padding:     var(--space-lg);
        text-align:  center;
        color:       var(--colour-text-secondary);
    }

    .ip-bar {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     var(--space-xs);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .ip-bar-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-secondary);
    }

</style>
