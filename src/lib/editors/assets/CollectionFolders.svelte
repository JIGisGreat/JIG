<!-- The folders in what the Resource Manager shows (docs/editors/resource-manager.md#collections):
     the collections inside the collection shown, and, outside a project with nothing chosen, the
     projects, each a folder as the File Browser's are, above the resources. Double-click one (or
     Enter) to show what's in it. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { ProjectInfo } from '#lib/app/project.svelte.ts';
    import { foldersIn } from './collection-folders.ts';
    import type { ResourceView } from './resource-view.svelte.ts';
    import ResourceTile from './ResourceTile.svelte';

    interface Props {
        rv: ResourceView;
    }

    let { rv }: Props = $props();

    const folders = $derived(foldersIn(rv));

    const tiles = $derived(rv.view.display !== 'list');
    const label = $derived(rv.collection ? t('Collections') : t('Projects'));
    const icon = (c: ProjectInfo) => (c.type === 'project' ? 'lucide:folder-kanban' : 'lucide:folder');
    const count = (c: ProjectInfo) => c.keys.length + c.paths.length;
    const open = (c: ProjectInfo) => rv.showCollection(c.key);

</script>

{#if folders.length}
    {#if tiles}
        <div class="cfo-head">{label}</div>
        <div class="cfo-grid" class:is-small={rv.small} style:--thumb="{rv.thumb / 16}rem" role="listbox" aria-label={label}>
            {#each folders as c (c.key)}
                <ResourceTile
                    name={c.name}
                    sub={t(['{n} item', '{n} items'], { n: count(c) })}
                    icon={icon(c)}
                    icon_size={rv.thumb_icon}
                    small={rv.small}
                    attrs={{ role: 'option', 'aria-selected': 'false', tabindex: 0, 'data-no-box': '', ondblclick: () => open(c), onkeydown: (e: KeyboardEvent) => e.key === 'Enter' && open(c) }}
                />
            {/each}
        </div>
    {:else}
        <div class="cfo" role="listbox" aria-label={label}>
            <div class="cfo-head">{label}</div>
            {#each folders as c (c.key)}
                <div class="cfo-row" role="option" aria-selected="false" tabindex="0" data-no-box data-tooltip={tip('Double-click to show what’s in it')} ondblclick={() => open(c)} onkeydown={(e) => e.key === 'Enter' && open(c)}>
                    <Icon icon={icon(c)} size="0.9rem" colour="currentColor" />
                    <span class="cfo-name">{c.name}</span>
                    <span class="cfo-count">{t(['{n} item', '{n} items'], { n: count(c) })}</span>
                </div>
            {/each}
        </div>
    {/if}
{/if}

<style>

    .cfo { display: flex; flex-direction: column; gap: 1px; margin-bottom: var(--space-md); }

    .cfo-head {
        padding:     var(--space-2xs);
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
    }

    .cfo-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        height:        var(--control-compact-height);
        padding:       0 var(--space-2xs);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        cursor:        default;
        user-select:   none;
    }

    .cfo-row:hover         { background: var(--colour-state-hover); }
    .cfo-row:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .cfo-name  { flex: none; }
    .cfo-count { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

    .cfo-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(max(var(--thumb) + 2 * var(--space-xs), 6rem), 1fr));
        gap:                   var(--space-xs);
        margin-bottom:         var(--space-md);
    }

    .cfo-grid.is-small {
        grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
        gap:                   0 var(--space-xs);
    }

</style>
