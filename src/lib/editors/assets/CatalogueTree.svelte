<!-- One tree of the Resource Manager's catalogue list (docs/editors/resource-manager.md): a top
     row (All, or a kind), the catalogue tree under it, then Unassigned. Click to show a catalogue's
     resources (with those of the catalogues inside it). Double-click or F2 to rename; drag a
     resource onto a catalogue to file it there, or a catalogue onto another to move it inside.
     Right-click for New, Rename and Delete. -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import PopupMenu, { type PopupMenuItem } from '#lib/components/PopupMenu.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { tick } from 'svelte';
    import {
        addCatalogue, ALL, ASSET_DRAG_TYPE, CATALOGUE_DRAG_TYPE, RESOURCES_DRAG_TYPE, catalogueRows, deleteCatalogue, library,
        moveCatalogue, naming, renameCatalogue, UNASSIGNED
    } from './library.svelte.ts';

    interface Props {
        /** The top row's label and icon: All, or a kind. */
        label:     string;
        icon:      string;
        /** `all`, `unassigned` or a catalogue id while this tree holds the selection; null when it doesn't. */
        selected:  string | null;
        expanded:  string[];
        /** The resources this tree counts. */
        assets:    { key: string; catalogue?: string | null }[];
        /** Only catalogues holding something here (and their parents), for a kind's tree. */
        used_only?: boolean;
        /** The tree under the top row is shown. */
        open:      boolean;
        onopen:    () => void;
        onselect:  (id: string) => void;
        ontoggle:  (id: string) => void;
        /** Resources dropped on a catalogue (or Unassigned, null): the one dragged, or the
            selection it was in. */
        onmove:    (keys: string[], catalogue: string | null) => void;
    }

    let { label, icon, selected, expanded, assets, used_only = false, open, onopen, onselect, ontoggle, onmove }: Props = $props();
    const known = $derived(new Set(library.catalogues.map((c) => c.id)));

    /** How many assets each catalogue holds, with those in catalogues inside it. */
    const counts = $derived.by(() => {
        const out = new Map<string, number>();
        const paths = new Map(library.catalogues.map((c) => [c.id, c.path]));
        for (const a of assets) {
            const path = a.catalogue && paths.get(a.catalogue);
            if (!path) continue;
            for (const c of library.catalogues) {
                if (path === c.path || path.startsWith(`${c.path}/`)) out.set(c.id, (out.get(c.id) ?? 0) + 1);
            }
        }
        return out;
    });
    const unassigned = $derived(assets.filter((a) => !a.catalogue || !known.has(a.catalogue)).length);

    const rows = $derived(catalogueRows(expanded).filter((r) => !used_only || (counts.get(r.cat.id) ?? 0) > 0));

    // ── Renaming ─────────────────────────────────────────────────────────────

    let renaming = $state<string | null>(null);
    let tree: HTMLDivElement | undefined = $state();

    async function rename(id: string) {
        renaming = id;
        await tick();
        const input = tree?.querySelector<HTMLInputElement>('.ct-rename input');
        input?.focus();
        input?.select();
    }

    function finish(e: Event) {
        const id = renaming;
        renaming = null;
        if (id) renameCatalogue(id, (e.currentTarget as HTMLInputElement).value);
    }

    function rename_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') renaming = null;
    }

    // A catalogue made outside the tree (the header's New) is renamed in the tree that shows it.
    $effect(() => {
        const id = naming.catalogue;
        if (!id || selected !== id || !known.has(id)) return;
        naming.catalogue = null;
        void rename(id);
    });

    async function add(parent?: string | null) {
        const cat = await addCatalogue(parent);
        if (!cat) return;
        if (parent && !expanded.includes(parent)) ontoggle(parent);
        onselect(cat.id);
        void rename(cat.id);
    }

    // ── Menu ─────────────────────────────────────────────────────────────────

    let menu = $state<{ x: number; y: number; id: string | null } | null>(null);

    function menu_items(id: string | null): PopupMenuItem[] {
        if (!id) return [{ id: 'new', label: t('New Catalogue'), icon: 'lucide:folder-plus' }];
        return [
            { id: 'new', label: t('New Catalogue Inside'), icon: 'lucide:folder-plus' },
            { id: 'rename', label: t('Rename'), keys: t('F2', null, 'key'), icon: 'lucide:pencil' },
            { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', description: tip('Its assets become Unassigned'), separator: true }
        ];
    }

    function pick(item: PopupMenuItem) {
        const id = menu?.id ?? null;
        if (item.id === 'new') void add(id);
        else if (item.id === 'rename' && id) void rename(id);
        else if (item.id === 'delete' && id) remove(id);
    }

    function remove(id: string) {
        if (selected === id) onselect(ALL);
        deleteCatalogue(id);
    }

    // ── Dropping ─────────────────────────────────────────────────────────────

    let over = $state<string | null>(null);

    function accepts(e: DragEvent): boolean {
        const types = e.dataTransfer?.types ?? [];
        return types.includes(ASSET_DRAG_TYPE) || types.includes(CATALOGUE_DRAG_TYPE);
    }

    function dragover(e: DragEvent, id: string) {
        if (!accepts(e)) return;
        e.preventDefault();
        e.dataTransfer!.dropEffect = 'move';
        over = id;
    }

    /** `target`: a catalogue id, `unassigned`, or `all` (for a catalogue: the top level). */
    function drop(e: DragEvent, target: string) {
        over = null;
        const asset = e.dataTransfer?.getData(ASSET_DRAG_TYPE);
        const catalogue = e.dataTransfer?.getData(CATALOGUE_DRAG_TYPE);
        if (!asset && !catalogue) return;
        e.preventDefault();
        if (catalogue) {
            if (target !== UNASSIGNED) moveCatalogue(catalogue, target === ALL ? null : target);
            return;
        }
        if (!asset || target === ALL) return;
        const many = e.dataTransfer?.getData(RESOURCES_DRAG_TYPE).split('\n').filter(Boolean);
        onmove(many?.length ? many : [asset], target === UNASSIGNED ? null : target);
    }

    function keydown(e: KeyboardEvent, id: string) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onselect(id);
        } else if (e.key === 'F2' && known.has(id)) {
            e.preventDefault();
            void rename(id);
        } else if (e.key === 'Delete' && known.has(id)) {
            e.preventDefault();
            remove(id);
        }
    }

</script>

{#snippet row(id: string, label: string, icon: string, depth: number, count: number, opts: { toggle?: boolean; open?: boolean; draggable?: boolean; top?: boolean })}
    <div
        class="ct-row"
        class:ct-row--top={opts.top}
        class:ct-row--selected={selected === id}
        class:ct-row--over={over === id}
        style="--ct-depth: {depth}"
        role="treeitem"
        aria-selected={selected === id}
        aria-expanded={opts.toggle ? opts.open : undefined}
        tabindex="0"
        draggable={opts.draggable}
        onclick={() => onselect(id)}
        ondblclick={() => known.has(id) && rename(id)}
        onkeydown={(e) => keydown(e, id)}
        oncontextmenu={(e) => { e.preventDefault(); menu = { x: e.clientX, y: e.clientY, id: known.has(id) ? id : null }; }}
        ondragstart={(e) => { e.dataTransfer?.setData(CATALOGUE_DRAG_TYPE, id); if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move'; }}
        ondragover={(e) => dragover(e, id)}
        ondragleave={() => over === id && (over = null)}
        ondrop={(e) => drop(e, id)}
    >
        <TreeArrow
            open={!!opts.open}
            leaf={!opts.toggle}
            size="0.875em"
            box="1em"
            ontoggle={() => { if (opts.top) onopen(); else ontoggle(id); }}
        />
        <Icon {icon} size="0.875em" colour="currentColor" />
        {#if renaming === id}
            <div class="ct-rename">
                <TextField compact aria_label={t('Catalogue name')} value={label} onblur={finish} onkeydown={rename_keys} />
            </div>
        {:else}
            <div class="ct-label">{label}</div>
            {#if count}<div class="ct-count">{count}</div>{/if}
        {/if}
    </div>
{/snippet}

<div class="ct" role="group" aria-label={label} bind:this={tree}>
    {@render row(ALL, label, icon, 0, assets.length, { toggle: true, open, top: true })}
    {#if open}
        {#each rows as r (r.cat.id)}
            {@render row(r.cat.id, r.name, 'lucide:folder', r.depth + 1, counts.get(r.cat.id) ?? 0, {
                toggle: r.hasChildren,
                open: expanded.includes(r.cat.id),
                draggable: renaming !== r.cat.id
            })}
        {/each}
        {#if !used_only || unassigned}
            {@render row(UNASSIGNED, t('Unassigned'), 'lucide:folder-x', 1, unassigned, {})}
        {/if}
    {/if}
</div>

{#if menu}
    <PopupMenu
        compact
        title={t('Catalogue')}
        x={menu.x}
        y={menu.y}
        items={menu_items(menu.id)}
        onpick={pick}
        onclose={() => (menu = null)}
    />
{/if}

<style>

    .ct {
        display:        flex;
        flex-direction: column;
        gap:            1px;
    }

    .ct-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        height:        var(--control-compact-height);
        padding-block:       0;
        padding-inline:       calc(var(--space-2xs) + var(--ct-depth) * 0.875rem) var(--space-2xs);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        cursor:        pointer;
        user-select:   none;
        color:         var(--colour-text-primary);
    }

    .ct-row:hover          { background: var(--colour-state-hover); }
    .ct-row--top           { font-weight: var(--font-weight-semibold); }
    .ct-row:focus-visible  { box-shadow: var(--shadow-focus-ring); outline: none; }
    .ct-row--selected      { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .ct-row--selected:hover { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .ct-row--over          { box-shadow: inset 0 0 0 2px var(--colour-primary); }


    .ct-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ct-count { color: var(--colour-text-tertiary); font-variant-numeric: tabular-nums; }

    .ct-rename { flex: 1; min-width: 0; }

</style>
