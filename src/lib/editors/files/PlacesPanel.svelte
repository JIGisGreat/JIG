<!-- The File Browser's Places (T): the window's project's folders and files first, as bookmarks
     (docs/library/projects.md#being-in-a-project), then Blender's System, Bookmarks and Recent
     lists. Bookmarks and recent folders are the window's, saved with the layout, so every File
     Browser shares them. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { layout } from '#lib/app/layout.svelte.ts';
    import { place, windowProject } from '#lib/app/project.svelte.ts';
    import { baseName, parent, places, toggleBookmark, type Place } from './files.svelte.ts';

    interface Props {
        current: string | null;
        onpick:  (path: string) => void;
        /** Showing JIG's trash, and showing it (docs/editors/file-browser/trash.md); none in a
            file dialog or on a wall display. */
        trash?:  boolean;
        ontrash?: () => void;
    }

    let { current, onpick, trash = false, ontrash }: Props = $props();

    let system = $state<Place[]>([]);
    void places().then((p) => (system = p.places)).catch(() => undefined);

    /** The engine's own places are named in the language shown; a drive or the user's folder is as it is. */
    const PLACE_NAMES: Record<string, () => string> = { files: () => t('Home', null, 'folder'), app: () => t('App'), root: () => t('Computer') };
    const placeName = (p: Place) => PLACE_NAMES[p.id]?.() ?? p.name;

    const marked = $derived(!!current && layout.places.bookmarks.includes(current));

</script>

{#snippet row(path: string, label: string, icon: string, remove?: () => void, to: string = path, missing = false)}
    <div class="pp-row" class:pp-row--here={!trash && to === current} class:pp-row--missing={missing} data-tooltip={missing ? tip('{path} (missing)', { path }) : path}>
        <button type="button" class="pp-pick" disabled={missing} onclick={() => onpick(to)}>
            <Icon {icon} size="0.9rem" colour="currentColor" />
            <span class="pp-label">{label}</span>
        </button>
        {#if remove}
            <button type="button" class="pp-remove" aria-label={t('Remove {name}', { name: label })} data-tooltip={tip('Remove')} onclick={remove}>
                <Icon icon="lucide:x" size="0.75rem" colour="currentColor" />
            </button>
        {/if}
    </div>
{/snippet}

<div class="pp win-chrome nowheel">
    {#if place.project}
        <div class="pp-head">{windowProject()?.name ?? t('Project')}</div>
        {#each place.files as f (f.path)}
            {@render row(f.path!, f.name, f.kind === 'folder' ? 'lucide:folder' : 'lucide:file', undefined, f.kind === 'folder' ? f.path! : (parent(f.path!) ?? f.path!), f.missing)}
        {:else}
            <div class="pp-none">{t('No files or folders in it yet.')}</div>
        {/each}
    {/if}

    <div class="pp-head">{t('System')}</div>
    {#each system as p (p.id)}
        {@render row(p.path, placeName(p), p.icon)}
    {/each}
    {#if ontrash}
        <div class="pp-row" class:pp-row--here={trash} data-tooltip={tip('What you delete in JIG, kept for a while')}>
            <button type="button" class="pp-pick" onclick={ontrash}>
                <Icon icon="lucide:trash-2" size="0.9rem" colour="currentColor" />
                <span class="pp-label">{t('Trash')}</span>
            </button>
        </div>
    {/if}

    <div class="pp-head pp-head--with">
        <div>{t('Bookmarks')}</div>
        <Button
            size="xs" compact variant="ghost"
            icon={marked ? 'lucide:bookmark-minus' : 'lucide:bookmark-plus'}
            aria_label={marked ? t('Remove this folder from the bookmarks') : t('Bookmark this folder')}
            tooltip={marked ? tip('Remove this folder from the bookmarks') : tip('Bookmark this folder')}
            disabled={!current}
            onclick={() => current && toggleBookmark(current)}
        />
    </div>
    {#each layout.places.bookmarks as path (path)}
        {@render row(path, baseName(path) || path, 'lucide:bookmark', () => toggleBookmark(path))}
    {:else}
        <div class="pp-none">{t('None yet.')}</div>
    {/each}

    <div class="pp-head">{t('Recent', null, 'items')}</div>
    {#each layout.places.recent as path (path)}
        {@render row(path, baseName(path) || path, 'lucide:history')}
    {/each}
</div>

<style>

    .pp {
        display:        flex;
        flex-direction: column;
        padding:        var(--space-2xs);
        overflow-y:     auto;
    }

    .pp-head {
        padding:     var(--space-xs) var(--space-xs) var(--space-3xs);
        color:       var(--colour-text-tertiary);
        font-weight: var(--font-weight-semibold);
    }

    .pp-head--with {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        padding-block:   var(--space-3xs) 0;
    }

    .pp-row {
        display:       flex;
        align-items:   center;
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
    }

    .pp-row:hover      { background: var(--colour-state-hover); }
    .pp-row--here,
    .pp-row--here:hover { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }

    .pp-pick {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        flex:        1;
        min-width:   0;
        padding:     var(--space-3xs) var(--space-xs);
        border:      none;
        background:  none;
        color:       var(--colour-text-primary);
        font:        inherit;
        text-align:  start;
        cursor:      pointer;
    }

    .pp-row--missing .pp-pick { color: var(--colour-text-tertiary); cursor: default; }

    .pp-pick:focus-visible,
    .pp-remove:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .pp-label {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .pp-remove {
        display:    none;
        padding:    var(--space-3xs);
        border:     none;
        background: none;
        color:      var(--colour-text-tertiary);
        cursor:     pointer;
    }

    .pp-row:hover .pp-remove,
    .pp-remove:focus-visible { display: flex; }

    .pp-none {
        padding: var(--space-3xs) var(--space-xs);
        color:   var(--colour-text-tertiary);
    }

</style>
