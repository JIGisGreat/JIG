<!-- The files and folders in the collection the Resource Manager shows, under its resources
     (docs/library/projects.md#collections), as its List or Thumbnails show them: a row each, or a
     tile with the file's picture as the File Browser draws it (`file-pictures.ts`). Double-click
     opens one as the File Browser would (`openFile`): a folder listed in a File Browser, a picture
     in an Image Viewer, a video in a Media Player, a text in a Text Editor. Dragged as the File
     Browser's are: onto a Video Sequencer as a strip, onto a node editor as a node that loads it.
     A press on one drags it rather than starting the Resource Manager's box (`data-no-box`).
     Right-click to open, show or remove it; one moved outside JIG shows as missing. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { engineCall } from '#lib/app/engine.svelte.ts';
    import { openFile } from '#lib/app/openers.ts';
    import { NODE_DRAG_TYPE } from '#lib/graph/editor.svelte.ts';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { removeFrom } from '#lib/app/collections.svelte.ts';
    import type { ProjectItem } from '#lib/app/project.svelte.ts';
    import { filePicture } from '#lib/editors/files/file-pictures.ts';
    import { FILE_DRAG_TYPE, fileIcon, showInFileBrowser } from '#lib/editors/files/files.svelte.ts';
    import type { ResourceView } from './resource-view.svelte.ts';
    import ResourceTile from './ResourceTile.svelte';

    interface Props {
        rv: ResourceView;
    }

    let { rv }: Props = $props();

    // Read again whenever the collection shown, or what it points to, changes.
    $effect(() => {
        const c = rv.collection;
        const paths = c?.paths.join('\n');
        if (!c || !paths) {
            rv.files = [];
            return;
        }
        void engineCall<{ items: ProjectItem[] }>('GET', `/api/projects/${c.id}/items?kind=files`, undefined, { quiet: true }).then((got) => {
            if (rv.collection?.key === c.key) rv.files = (got?.items ?? []).filter((i) => i.path);
        });
    });

    const extension = (name: string) => (name.includes('.') ? name.split('.').pop()! : '');
    /** A file as the File Browser lists it, for its icon and picture. */
    const entry = (f: ProjectItem) => ({
        path: f.path ?? '', name: f.name, kind: f.kind === 'folder' ? ('folder' as const) : ('file' as const), extension: extension(f.name),
        mime: f.mime ?? '', size: f.size ?? null, modified: f.modified ?? '', link: false
    });
    const tiles = $derived(rv.view.display !== 'list');

    function open(f: ProjectItem) {
        if (f.missing || !f.path) return;
        if (f.kind === 'folder') void showInFileBrowser(f.path, true);
        else void openFile({ kind: 'file', key: f.path, id: f.path, name: f.name, extension: extension(f.name).toLowerCase(), mime: f.mime ?? '' });
    }

    function dragstart(e: DragEvent, f: ProjectItem) {
        const d = e.dataTransfer;
        if (!d || !f.path) return;
        d.setData(FILE_DRAG_TYPE, JSON.stringify([f.path]));
        d.setData(NODE_DRAG_TYPE, `${f.kind === 'folder' ? 'folder' : 'file'}:${f.path}`);
        d.setData('text/plain', f.path);
        d.effectAllowed = 'copy';
        dragLabel(e, f.name);
    }

    function items(f: ProjectItem): MenuButtonItem[] {
        const c = rv.collection;
        return [
            { id: 'open', label: f.kind === 'folder' ? t('Open Folder') : t('Open'), icon: f.kind === 'folder' ? 'lucide:folder-open' : 'lucide:external-link', disabled: f.missing, onclick: () => open(f) },
            ...(f.kind !== 'folder' ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', disabled: f.missing, onclick: () => f.path && void showInFileBrowser(f.path, f.kind === 'folder') }] : []),
            { id: 'remove', label: t('Remove from Collection'), icon: 'lucide:box', separator: true, description: tip('It stays in the project, and on disk'), onclick: () => c && f.path && void removeFrom(c.key, [], [f.path]) }
        ];
    }

    function menu(e: MouseEvent, f: ProjectItem) {
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, items(f), f.name);
    }

</script>

{#snippet tile(f: ProjectItem)}
    <ResourceTile
        name={f.name}
        picture={f.missing ? undefined : filePicture(entry(f), rv.thumb)}
        whole
        icon={fileIcon(entry(f))}
        icon_size={rv.thumb_icon}
        small={rv.small}
        attrs={{
            role: 'option', 'aria-selected': 'false', tabindex: 0, 'data-missing': f.missing ? '' : undefined,
            'data-no-box': '', draggable: !f.missing, ondragstart: (e: DragEvent) => dragstart(e, f),
            'data-tooltip': f.missing ? tip('{path} (missing)', { path: f.path ?? '' }) : f.path,
            ondblclick: () => open(f), onkeydown: (e: KeyboardEvent) => e.key === 'Enter' && open(f), oncontextmenu: (e: MouseEvent) => menu(e, f)
        }}
    />
{/snippet}

{#if rv.files.length && tiles}
    <div class="cf-head cf-head--tiles">{t('Files')}</div>
    <div class="cf-grid" class:is-small={rv.small} style:--thumb="{rv.thumb / 16}rem" role="listbox" aria-label={t('Files')}>
        {#each rv.files as f (f.path)}{@render tile(f)}{/each}
    </div>
{:else if rv.files.length}
    <div class="cf" role="listbox" aria-label={t('Files')}>
        <div class="cf-head">{t('Files')}</div>
        {#each rv.files as f (f.path)}
            <div
                class="cf-row"
                class:cf-row--missing={f.missing}
                role="option"
                aria-selected="false"
                tabindex="0"
                data-no-box
                draggable={!f.missing}
                ondragstart={(e) => dragstart(e, f)}
                data-tooltip={f.missing ? tip('{path} (missing)', { path: f.path ?? '' }) : f.path}
                ondblclick={() => open(f)}
                onkeydown={(e) => e.key === 'Enter' && open(f)}
                oncontextmenu={(e) => menu(e, f)}
            >
                <Icon icon={fileIcon(entry(f))} size="0.9rem" colour="currentColor" />
                <span class="cf-name">{f.name}</span>
                <span class="cf-path">{f.path}</span>
            </div>
        {/each}
    </div>
{/if}

<style>

    .cf {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        margin-top:     var(--space-md);
    }

    .cf-head {
        padding:     var(--space-2xs) var(--space-2xs);
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
    }

    .cf-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        height:        var(--control-compact-height);
        padding:       0 var(--space-2xs);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        cursor:        default;
        user-select:   none;
    }

    .cf-row:hover         { background: var(--colour-state-hover); }
    .cf-row:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }
    .cf-row--missing      { color: var(--colour-text-tertiary); text-decoration: line-through; }

    .cf-name { flex: none; }

    .cf-head--tiles { margin-top: var(--space-md); }

    /* As the resources' tiles (ResourceGrid.svelte). */
    .cf-grid {
        display:               grid;
        grid-template-columns: repeat(auto-fill, minmax(max(var(--thumb) + 2 * var(--space-xs), 6rem), 1fr));
        gap:                   var(--space-xs);
    }

    .cf-grid.is-small {
        grid-template-columns: repeat(auto-fill, minmax(12rem, 1fr));
        gap:                   0 var(--space-xs);
    }

    .cf-grid :global([data-missing]) {
        color:           var(--colour-text-tertiary);
        text-decoration: line-through;
    }

    .cf-path {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        color:         var(--colour-text-tertiary);
        font-size:     var(--font-size-xs);
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

</style>
