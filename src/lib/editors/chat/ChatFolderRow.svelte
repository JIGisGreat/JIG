<!-- A folder in the Chats list's Folders: a click opens or closes it, chats and folders dropped on
     it are filed there, and it's renamed in place. -->
<script lang="ts" module>

    /** Focus and select the text field inside, for renaming in place. */
    function focusInput(node: HTMLElement) {
        const input = node.querySelector('input');
        input?.focus();
        input?.select();
    }

</script>

<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { folderItems } from './chat-list-menus.ts';
    import { FOLDER_DRAG, type ChatListView } from './chat-list.svelte.ts';
    import type { ChatFolder } from './chats.svelte.ts';

    interface Props {
        cl:     ChatListView;
        folder: ChatFolder;
        depth:  number;
        /** The chats filed in it. */
        count:  number;
        /** It holds chats or folders. */
        has:    boolean;
    }

    let { cl, folder: f, depth, count, has }: Props = $props();

    const id = $derived(`folder:${f.id}`);
    const open = $derived(cl.space.open.includes(f.id));

</script>

<div
    class="cl-folder"
    class:is-selected={cl.space.selected === id}
    class:is-over={cl.over === id}
    style="--cl-depth: {depth}"
    role="treeitem"
    aria-selected={cl.space.selected === id}
    aria-expanded={open}
    tabindex="0"
    draggable={cl.renaming !== id}
    onclick={() => { cl.space.selected = id; cl.toggleFolder(f.id); }}
    ondblclick={() => (cl.renaming = id)}
    onkeydown={(e) => { if (e.key === 'Enter') cl.toggleFolder(f.id); }}
    oncontextmenu={(e) => { e.preventDefault(); e.stopPropagation(); cl.space.selected = id; openContextMenu(e.clientX, e.clientY, folderItems(cl, f), f.name); }}
    ondragstart={(e) => { e.dataTransfer?.setData(FOLDER_DRAG, f.id); if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move'; }}
    ondragover={(e) => cl.dragover(e, id)}
    ondragleave={() => cl.over === id && (cl.over = null)}
    ondrop={(e) => cl.drop(e, id)}
>
    <TreeArrow {open} leaf={!has && 'dot'} />
    <Icon icon={open && has ? 'lucide:folder-open' : 'lucide:folder'} size="0.9rem" colour="currentColor" />
    {#if cl.renaming === id}
        <div class="cl-rename" use:focusInput>
            <TextField compact aria_label={t('Folder name')} value={f.name}
                onblur={(e) => cl.renamedFolder(f, (e.currentTarget as HTMLInputElement).value)}
                onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); if (e.key === 'Escape') cl.renaming = null; }} />
        </div>
    {:else}
        <div class="cl-folder-name">{f.name}</div>
        {#if count}<div class="cl-count">{count}</div>{/if}
    {/if}
</div>

<style>

    .cl-folder {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        min-height:    1.75rem;
        padding:       0 var(--space-xs);
        padding-inline-start:  calc(var(--space-xs) + var(--cl-depth) * var(--space-md));
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-xs);
        cursor:        default;
        user-select:   none;
    }

    .cl-folder:hover         { background: var(--colour-state-hover); }
    .cl-folder.is-selected   { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .cl-folder:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }
    .cl-folder.is-over       { background: color-mix(in srgb, var(--colour-primary) 16%, transparent); box-shadow: inset 0 0 0 1px var(--colour-primary); }

    .cl-folder-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .cl-rename { flex: 1; min-width: 0; }

    .cl-count {
        color:                var(--colour-text-tertiary);
        font-size:            var(--font-size-xs);
        font-weight:          var(--font-weight-normal);
        font-variant-numeric: tabular-nums;
    }

</style>
