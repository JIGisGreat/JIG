<!-- The Resource Manager's collections (docs/library/projects.md#collections), above its
     catalogues, as Blender's Outliner shows a scene's: the window's project at the top, its
     collections nested under it, one linked into two places shown in both; outside a project,
     Collections, with every project's under a row for it, then those in none. Click a collection to show what's in it and make it the window's active collection,
     which what's made here then joins; click the top row for none. Double-click or F2 renames;
     drag resources onto a collection to add them, or a collection onto another to move it inside
     (Ctrl to link it there too). Right-click for New, Rename, Link, Unlink and Delete. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import {
        addTo, collectionRows, deleteCollection, linkCollection, moveCollection, newCollection, record, renameCollection, unlinkCollection,
        type CollectionRow
    } from '#lib/app/collections.svelte.ts';
    import { isHere, place, windowProject, type ProjectInfo } from '#lib/app/project.svelte.ts';
    import { tick } from 'svelte';
    import { ASSET_DRAG_TYPE, RESOURCES_DRAG_TYPE } from './library.svelte.ts';
    import type { ResourceView } from './resource-view.svelte.ts';

    interface Props {
        rv: ResourceView;
    }

    let { rv }: Props = $props();

    const COLLECTION_DRAG_TYPE = 'application/x-jig-collection';

    const space = $derived(rv.space);
    const open = $derived(space.collections_open ?? true);
    const expanded = $derived(space.collections_expanded ?? []);
    const rows = $derived(open ? collectionRows(expanded) : []);
    const project = $derived(windowProject());

    const toggle = (path: string) => (space.collections_expanded = expanded.includes(path) ? expanded.filter((x) => x !== path) : [...expanded, path]);

    // ── Renaming ─────────────────────────────────────────────────────────────

    let renaming = $state<string | null>(null);
    let tree: HTMLDivElement | undefined = $state();

    async function rename(path: string) {
        renaming = path;
        await tick();
        const input = tree?.querySelector<HTMLInputElement>('.cl-rename input');
        input?.focus();
        input?.select();
    }

    function finish(e: Event, c: ProjectInfo) {
        renaming = null;
        void renameCollection(c, (e.currentTarget as HTMLInputElement).value);
    }

    function rename_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') renaming = null;
    }

    async function add(row: CollectionRow | null) {
        const made = await newCollection(row?.c.key ?? null);
        if (!made) return;
        space.collections_open = true;
        if (row && !expanded.includes(row.path)) toggle(row.path);
        rv.showCollection(made.key);
        await tick();
        void rename(row ? `${row.path}/${made.id}` : made.id);
    }

    function remove(c: ProjectInfo) {
        if (rv.collection?.key === c.key) rv.showCollection(null);
        void deleteCollection(c);
    }

    // ── Menu ─────────────────────────────────────────────────────────────────

    function items(row: CollectionRow | null): MenuButtonItem[] {
        if (!row) return [{ id: 'new', label: t('New Collection'), icon: 'lucide:box', onclick: () => void add(null) }];
        if (row.c.type === 'project') return [{ id: 'new', label: t('New Collection Inside'), icon: 'lucide:box', onclick: () => void add(row) }];
        const { c } = row;
        const others = place.projects.filter((p) => !c.parents?.includes(p.key));
        const parents = c.parents ?? [];
        return [
            { id: 'new', label: t('New Collection Inside'), icon: 'lucide:box', onclick: () => void add(row) },
            { id: 'rename', label: t('Rename'), keys: t('F2', null, 'key'), icon: 'lucide:pencil', onclick: () => void rename(row.path) },
            {
                id: 'link', label: t('Link to Project'), icon: 'lucide:link', separator: true, disabled: !others.length,
                description: tip('Into another project as well, with what’s in it'),
                children: others.map((p) => ({ id: p.key, label: p.name, icon: 'lucide:folder-kanban', onclick: () => void linkCollection(c, p.key) }))
            },
            {
                id: 'unlink', label: t('Unlink'), icon: 'lucide:unlink', disabled: parents.length < 2 || !row.parent,
                description: parents.length < 2 ? tip('It’s in nothing else: delete it instead') : tip('Out of “{name}”; it stays in the others', { name: record(row.parent ?? '')?.name ?? '' }),
                onclick: () => row.parent && void unlinkCollection(c, row.parent)
            },
            { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, description: tip('The collections only it holds go too; what they point to stays'), onclick: () => remove(c) }
        ];
    }

    function menu(e: MouseEvent, row: CollectionRow | null) {
        e.preventDefault();
        openContextMenu(e.clientX, e.clientY, items(row), row?.c.name ?? t('Collections'));
    }

    // ── Dragging and dropping ────────────────────────────────────────────────

    let over = $state<string | null>(null);

    const accepts = (e: DragEvent) => {
        const types = e.dataTransfer?.types ?? [];
        return types.includes(ASSET_DRAG_TYPE) || types.includes(COLLECTION_DRAG_TYPE);
    };

    function dragover(e: DragEvent, id: string) {
        if (!accepts(e)) return;
        e.preventDefault();
        e.dataTransfer!.dropEffect = e.ctrlKey && e.dataTransfer!.types.includes(COLLECTION_DRAG_TYPE) ? 'link' : e.dataTransfer!.types.includes(ASSET_DRAG_TYPE) ? 'copy' : 'move';
        over = id;
    }

    /** Onto a collection's row, or the top row (`target` null): resources join it, a collection
        moves there (linked too with Ctrl). */
    function drop(e: DragEvent, target: ProjectInfo | null, id: string) {
        over = null;
        const dt = e.dataTransfer;
        const moved = dt?.getData(COLLECTION_DRAG_TYPE);
        const asset = dt?.getData(ASSET_DRAG_TYPE);
        if (!moved && !asset) return;
        e.preventDefault();
        const into = target?.key ?? place.project;
        if (moved) {
            const { key, from } = JSON.parse(moved) as { key: string; from: string | null };
            const c = record(key);
            if (!c || c.key === target?.key) return;
            if (!into) return void (from && unlinkCollection(c, from));
            if (e.ctrlKey) void linkCollection(c, into);
            else void moveCollection(c, from, into);
            if (target && !expanded.includes(id)) toggle(id);
            return;
        }
        const many = dt?.getData(RESOURCES_DRAG_TYPE).split('\n').filter(Boolean);
        if (into && asset) void addTo(into, many?.length ? many : [asset], []);
    }

    function keydown(e: KeyboardEvent, row: CollectionRow | null) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            if (row?.c.type === 'project') toggle(row.path);
            else rv.showCollection(row?.c.key ?? null);
        } else if (row?.c.type === 'project') {
            return;
        } else if (row && e.key === 'F2') {
            e.preventDefault();
            void rename(row.path);
        } else if (row && e.key === 'Delete') {
            e.preventDefault();
            remove(row.c);
        }
    }

    const count = (c: ProjectInfo) => c.keys.length + c.paths.length;

</script>

<div class="cl" role="group" aria-label={t('Collections')} bind:this={tree}>
    <div
        class="cl-row cl-row--top"
        class:cl-row--selected={!rv.collection}
        class:cl-row--over={over === ''}
        style="--cl-depth: 0"
        role="treeitem"
        aria-selected={!rv.collection}
        aria-expanded={open}
        tabindex="0"
        data-tooltip={project ? tip('The whole project, with no collection active') : tip('Every project’s collections, then those in none')}
        onclick={() => rv.showCollection(null)}
        onkeydown={(e) => keydown(e, null)}
        oncontextmenu={(e) => menu(e, null)}
        ondragover={(e) => dragover(e, '')}
        ondragleave={() => over === '' && (over = null)}
        ondrop={(e) => drop(e, null, '')}
    >
        <TreeArrow open={open} size="0.875em" box="1em" ontoggle={() => (space.collections_open = !open)} />
        <Icon icon={project ? 'lucide:folder-kanban' : 'lucide:boxes'} size="0.875em" colour="currentColor" />
        <div class="cl-label">{project?.name ?? t('Collections')}</div>
    </div>
    {#each rows as row (row.path)}
        {@const active = place.collection === row.c.key}
        {@const group = row.c.type === 'project'}
        <div
            class="cl-row"
            class:cl-row--selected={rv.collection?.key === row.c.key}
            class:cl-row--over={over === row.path}
            style="--cl-depth: {row.depth + 1}"
            role="treeitem"
            aria-selected={rv.collection?.key === row.c.key}
            aria-expanded={row.has_children ? expanded.includes(row.path) : undefined}
            tabindex="0"
            draggable={!group && renaming !== row.path}
            data-tooltip={group ? tip('A project: its collections are under it') : active ? tip('The active collection: what’s made in this window joins it') : isHere(row.c) ? tip('Click to show it and make it active') : tip('Click to show it; it’s active only in a window in its project')}
            onclick={() => (group ? toggle(row.path) : rv.showCollection(row.c.key))}
            ondblclick={() => !group && void rename(row.path)}
            onkeydown={(e) => keydown(e, row)}
            oncontextmenu={(e) => menu(e, row)}
            ondragstart={(e) => { e.dataTransfer?.setData(COLLECTION_DRAG_TYPE, JSON.stringify({ key: row.c.key, from: row.parent })); if (e.dataTransfer) e.dataTransfer.effectAllowed = 'copyMove'; }}
            ondragover={(e) => dragover(e, row.path)}
            ondragleave={() => over === row.path && (over = null)}
            ondrop={(e) => drop(e, row.c, row.path)}
        >
            <TreeArrow open={expanded.includes(row.path)} leaf={!row.has_children} size="0.875em" box="1em" ontoggle={() => toggle(row.path)} />
            <Icon icon={group ? 'lucide:folder-kanban' : 'lucide:box'} size="0.875em" colour={active ? 'var(--colour-primary)' : 'currentColor'} />
            {#if renaming === row.path}
                <div class="cl-rename">
                    <TextField compact aria_label={t('Collection name')} value={row.c.name} onblur={(e) => finish(e, row.c)} onkeydown={rename_keys} />
                </div>
            {:else}
                <div class="cl-label" class:cl-label--active={active}>{row.c.name}</div>
                {#if (row.c.parents?.length ?? 0) > 1}<Icon icon="lucide:link" size="0.75em" colour="var(--colour-text-tertiary)" />{/if}
                {#if count(row.c)}<div class="cl-count">{count(row.c)}</div>{/if}
            {/if}
        </div>
    {/each}
</div>

<style>

    .cl {
        display:        flex;
        flex-direction: column;
        gap:            1px;
    }

    .cl-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        height:        var(--control-compact-height);
        padding-block:       0;
        padding-inline:       calc(var(--space-2xs) + var(--cl-depth) * 0.875rem) var(--space-2xs);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        cursor:        pointer;
        user-select:   none;
        color:         var(--colour-text-primary);
    }

    .cl-row:hover           { background: var(--colour-state-hover); }
    .cl-row--top            { font-weight: var(--font-weight-semibold); }
    .cl-row:focus-visible   { box-shadow: var(--shadow-focus-ring); outline: none; }
    .cl-row--selected       { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .cl-row--selected:hover { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .cl-row--over           { box-shadow: inset 0 0 0 2px var(--colour-primary); }

    .cl-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .cl-label--active { font-weight: var(--font-weight-semibold); }

    .cl-count { color: var(--colour-text-tertiary); font-variant-numeric: tabular-nums; }

    .cl-rename { flex: 1; min-width: 0; }

</style>
