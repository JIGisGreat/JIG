<!-- A list with folders (docs/library/assets.md#folders): the Agents, Prompts and Skills toolbars.
     Folders are catalogues, drawn as the Chats list draws its folders: each opens on a click, with
     its folders and then its items inside, and the items in no folder after them (`folderRows`).
     Drag an item onto a folder, or onto an item in it, to file it there, or onto the space
     around them to take it out; drag a folder onto another to move it inside, or onto that
     space for the top. Double-click or F2 renames a folder, X deletes it (folders inside it go
     too; what they held stays, in no folder), right-click for the rest. Items are selected as the
     File Browser's are, through the editor's `Picking` (`app/picking.svelte.ts`), the one shown
     among them (a click on empty space leaves it alone): the editor's actions take every one
     (`picking.chosen`), and a drag takes them all. Selecting an item unselects the folder. The
     editor draws each item (`item`) and keeps the keys. -->
<script lang="ts" module>

    /** Focus and select the text field inside, for renaming in place. */
    function focusInput(node: HTMLElement) {
        const input = node.querySelector('input');
        input?.focus();
        input?.select();
    }

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import type { Picking } from '#lib/app/picking.svelte.ts';
    import { boxSelect } from '#lib/app/select-many.ts';
    import { listSpace, type ListType } from '#lib/editors/agents/show.ts';
    import { dragLabel } from '#lib/utils/drag_image.ts';
    import { newName, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { place } from '#lib/app/project.svelte.ts';
    import { FOLDER_WORDS, selectedFolder, type FolderRow } from './folders.ts';
    import { fileResource } from './resources.svelte.ts';
    import { canFile, moveResources, resourcesOf } from './several.ts';
    import {
        addCatalogue, ASSET_DRAG_TYPE, CATALOGUE_DRAG_TYPE, catalogueAndChildren, cataloguePath, deleteCatalogue, library, moveCatalogue,
        RESOURCES_DRAG_TYPE, renameCatalogue
    } from './library.svelte.ts';

    interface Props {
        /** The area, whose state for `type` holds the open and selected folders. */
        area:          AreaLeaf;
        type:          ListType;
        rows:          FolderRow[];
        /** The key of the item shown, kept in view. */
        selected:      string | undefined;
        /** The editor's selection: what's selected shows so while no folder is. */
        picking:       Picking;
        /** The list's name, for screen readers: "Prompts". */
        label:         string;
        /** Shown when there are no rows. */
        empty:         string;
        item:          Snippet<[string]>;
        /** An item's name, for its drag image. */
        name:          (key: string) => string;
        /** Double-clicked, or Enter. */
        onopen?:       (key: string) => void;
        oncontextmenu: (key: string, e: MouseEvent) => void;
    }

    let { area, type, rows, selected, picking, label, empty, item, name, onopen, oncontextmenu }: Props = $props();

    const words = $derived(FOLDER_WORDS[type]);

    // svelte-ignore state_referenced_locally
    const space = listSpace(area, type);

    let list: HTMLDivElement | undefined = $state();

    // ── Selecting ────────────────────────────────────────────────────────────

    const none = new Set<string>();
    const marked = $derived(space.folder ? none : picking.marked);

    /** Select `keys`, showing `key` if it's one of them; the folder is unselected. */
    function choose(keys: string[], key?: string) {
        space.folder = null;
        picking.choose(keys, key);
    }

    function click(e: MouseEvent | KeyboardEvent, key: string) {
        space.folder = null;
        picking.click(e, key);
    }

    const box = boxSelect('data-key', () => picking.chosen, (keys) => choose(keys), () => {
        space.folder = null;
        picking.selectAll(false);
    });

    // The selected item stays in view as Up and Down move it.
    $effect(() => {
        void selected;
        void space.folder;
        list?.querySelector('.is-selected')?.scrollIntoView({ block: 'nearest' });
    });

    // ── Folders ──────────────────────────────────────────────────────────────

    let renaming = $state<string | null>(null);

    /** Rename a folder in place. */
    export function rename(id: string) {
        renaming = id;
    }

    function renamed(id: string, text: string) {
        renaming = null;
        renameCatalogue(id, text);
    }

    /** A new folder, inside the selected one, named in place. */
    export async function addFolder(parent: string | null = selectedFolder(space)) {
        const made = await addCatalogue(parent, newName('New Folder'));
        if (!made) return;
        if (parent && !space.open.includes(parent)) space.open = [...space.open, parent];
        space.folder = made.id;
        renaming = made.id;
    }

    /** Delete a folder (the catalogue), and the folders inside it; what they held stays, in no
        folder. An undo step. */
    export function removeFolder(id: string) {
        if (space.folder && catalogueAndChildren(id).has(space.folder)) space.folder = null;
        deleteCatalogue(id);
    }

    function toggle(id: string) {
        space.open = space.open.includes(id) ? space.open.filter((x) => x !== id) : [...space.open, id];
    }

    function folderItems(id: string): MenuButtonItem[] {
        return [
            { id: 'new', label: t('New Folder Inside'), icon: 'lucide:folder-plus', onclick: () => void addFolder(id) },
            { id: 'rename', label: t('Rename'), icon: 'lucide:pencil', keys: t('F2', null, 'key'), onclick: () => rename(id) },
            { id: 'delete', label: t('Delete Folder'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), separator: true, description: words.stay(), onclick: () => removeFolder(id) }
        ];
    }

    function listItems(): MenuButtonItem[] {
        return [
            { id: 'new', label: t('New Folder'), icon: 'lucide:folder-plus', onclick: () => void addFolder(null) },
            { id: 'all', label: t('Show All Folders'), checked: space.all_folders, separator: true, description: words.others(), onclick: () => (space.all_folders = !space.all_folders) },
            ...(place.project ? [{ id: 'projects', label: t('All Projects'), checked: !!space.all_projects, description: tip("What's outside this window's project too"), onclick: () => (space.all_projects = !space.all_projects) }] : [])
        ];
    }

    // ── Dragging ─────────────────────────────────────────────────────────────

    /** Where a drop would go: a folder's id, or `top`. */
    let over = $state<string | null>(null);

    function dragover(e: DragEvent, target: string | null) {
        const types = e.dataTransfer?.types ?? [];
        if (!types.includes(ASSET_DRAG_TYPE) && !types.includes(CATALOGUE_DRAG_TYPE)) return;
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer!.dropEffect = 'move';
        over = target ?? 'top';
    }

    /** Into the folder `target`, or out of any (null). */
    function drop(e: DragEvent, target: string | null) {
        over = null;
        const key = e.dataTransfer?.getData(ASSET_DRAG_TYPE);
        const folder = e.dataTransfer?.getData(CATALOGUE_DRAG_TYPE);
        if (!key && !folder) return;
        e.preventDefault();
        e.stopPropagation();
        const many = e.dataTransfer?.getData(RESOURCES_DRAG_TYPE).split('\n').filter(Boolean);
        if (key && many?.length) {
            void moveResources(resourcesOf(many).filter(canFile), target);
            if (target && !space.open.includes(target)) space.open = [...space.open, target];
        } else if (key) {
            fileResource(key, target);
            if (target && !space.open.includes(target)) space.open = [...space.open, target];
        } else if (folder) {
            if (target && catalogueAndChildren(folder).has(target)) return;
            const path = cataloguePath(folder) ?? '';
            const parent = library.catalogues.find((c) => c.path === path.split('/').slice(0, -1).join('/'))?.id ?? null;
            if (parent !== target) moveCatalogue(folder, target);
        }
    }

    /** One selected takes the selection with it. */
    function dragItem(e: DragEvent, key: string) {
        if (!marked.has(key)) choose([key], key);
        const all = picking.chosen;
        e.dataTransfer?.setData(ASSET_DRAG_TYPE, key);
        if (all.length > 1) e.dataTransfer?.setData(RESOURCES_DRAG_TYPE, all.join('\n'));
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
        dragLabel(e, all.length > 1 ? words.count(all.length) : name(key));
    }

    function dragFolder(e: DragEvent, id: string, label: string) {
        e.dataTransfer?.setData(CATALOGUE_DRAG_TYPE, id);
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
        dragLabel(e, label);
    }

</script>

<div
    bind:this={list}
    class="ft"
    class:is-over={over === 'top'}
    role="tree"
    aria-label={label}
    aria-multiselectable="true"
    tabindex="-1"
    {@attach box}
    ondragover={(e) => dragover(e, null)}
    ondragleave={(e) => { if (!(e.currentTarget as HTMLElement).contains(e.relatedTarget as Node)) over = null; }}
    ondrop={(e) => drop(e, null)}
    oncontextmenu={(e) => { e.preventDefault(); openContextMenu(e.clientX, e.clientY, listItems()); }}
>
    {#each rows as r (r.kind === 'folder' ? `f:${r.cat.id}` : r.key)}
        {#if r.kind === 'folder'}
            {@const id = r.cat.id}
            {@const open = space.open.includes(id)}
            <div
                class="ft-folder"
                class:is-selected={space.folder === id}
                class:is-over={over === id}
                style="--ft-depth: {r.depth}"
                role="treeitem"
                aria-level={r.depth + 1}
                aria-selected={space.folder === id}
                aria-expanded={open}
                tabindex="0"
                draggable={renaming !== id}
                onclick={() => { space.folder = id; toggle(id); }}
                ondblclick={() => rename(id)}
                onkeydown={(e) => { if (e.key === 'Enter' && renaming !== id) toggle(id); }}
                oncontextmenu={(e) => { e.preventDefault(); e.stopPropagation(); space.folder = id; openContextMenu(e.clientX, e.clientY, folderItems(id), r.name); }}
                ondragstart={(e) => dragFolder(e, id, r.name)}
                ondragover={(e) => dragover(e, id)}
                ondrop={(e) => drop(e, id)}
            >
                <TreeArrow {open} leaf={!r.has && 'dot'} />
                <Icon icon={open && r.has ? 'lucide:folder-open' : 'lucide:folder'} size="0.9rem" colour="currentColor" />
                {#if renaming === id}
                    <div class="ft-rename" use:focusInput>
                        <TextField compact aria_label={t('Folder name')} value={r.name}
                            onblur={(e) => renamed(id, (e.currentTarget as HTMLInputElement).value)}
                            onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); if (e.key === 'Escape') renaming = null; }} />
                    </div>
                {:else}
                    <div class="ft-name">{r.name}</div>
                    {#if r.count}<div class="ft-count">{r.count}</div>{/if}
                {/if}
            </div>
        {:else}
            {@const key = r.key}
            {@const is = marked.has(key)}
            <div
                class="ft-item"
                class:is-selected={is}
                style="--ft-depth: {r.depth}"
                role="treeitem"
                aria-level={r.depth + 1}
                aria-selected={is}
                tabindex="0"
                draggable="true"
                data-key={key}
                onclick={(e) => click(e, key)}
                ondblclick={() => onopen?.(key)}
                onkeydown={(e) => { if (e.key === 'Enter') { choose([key], key); onopen?.(key); } else if (e.key === ' ') { e.preventDefault(); click(e, key); } }}
                oncontextmenu={(e) => { e.preventDefault(); e.stopPropagation(); if (!is) choose([key], key); oncontextmenu(key, e); }}
                ondragstart={(e) => dragItem(e, key)}
                ondragover={(e) => dragover(e, r.folder)}
                ondrop={(e) => drop(e, r.folder)}
            >
                {@render item(key)}
            </div>
        {/if}
    {:else}
        <div class="ft-none">{empty}</div>
    {/each}
</div>

<style>

    .ft {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        flex:           1;
        min-height:     0;
        overflow-y:     auto;
        padding:        0 var(--space-xs) var(--space-xs);
        border-radius:  var(--radius-md);
    }

    .ft.is-over { box-shadow: inset 0 0 0 1px var(--colour-primary); }
    .ft:focus-visible { outline: none; }

    .ft-folder,
    .ft-item {
        display:       flex;
        align-items:   center;
        flex-shrink:   0;
        padding-inline-start:  calc(var(--space-xs) + var(--ft-depth) * var(--space-md));
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-xs);
        cursor:        default;
        user-select:   none;
    }

    .ft-folder {
        gap:        var(--space-2xs);
        min-height: 1.75rem;
        padding-inline-end: var(--space-xs);
    }

    .ft-item {
        gap:     var(--space-xs);
        padding-block: var(--space-2xs);
        padding-inline-end: var(--space-xs);
        cursor:  pointer;
    }

    .ft-folder:hover,
    .ft-item:hover         { background: var(--colour-state-hover); }
    .ft-folder.is-selected,
    .ft-item.is-selected   { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .ft-folder:focus-visible,
    .ft-item:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }
    .ft-folder.is-over     { background: color-mix(in srgb, var(--colour-primary) 16%, transparent); box-shadow: inset 0 0 0 1px var(--colour-primary); }

    .ft-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .ft-rename { flex: 1; min-width: 0; }

    .ft-count {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    .ft-none {
        padding:   var(--space-sm);
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
