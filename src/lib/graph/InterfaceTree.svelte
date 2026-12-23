<!-- The Group tab's interface as one tree (docs/graph/groups.md#the-interface): the sockets
     outside any panel, outputs above inputs, then each panel, folded by its arrow, with its own.
     One item is selected, its settings below (./InterfaceSettings.svelte). + adds an Input, an
     Output or a Panel where the selected item is, − removes it; drag one onto another's top or
     bottom to put it before or after, onto a panel's middle to put it inside; right-click for
     Duplicate and Delete; double-click a name to rename it. -->
<script lang="ts">

    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { dropZone, type DropZone } from '#lib/utils/drop_zone.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { useEditor } from './context.ts';
    import { dropPlacement, type IfaceItem, type IfaceRow, neighbour } from './interface-tree.ts';
    import { socketType } from './registry.svelte.ts';

    const DRAG_TYPE = 'application/x-jig-interface-item';

    interface Props {
        /** The tree's rows (`interfaceRows`). */
        rows:   IfaceRow[];
        /** The selected one (`activeRow`). */
        active: IfaceRow | null;
    }

    let { rows, active }: Props = $props();

    const editor = useEditor();

    const folded = $derived(editor.interfaceFolded);

    const fixed = (r: IfaceRow) => r.item.kind === 'socket' && editor.isFixed(r.item.side, r.item.id);

    function select(r: IfaceRow) {
        editor.interfaceActive = r.item;
    }

    function remove(r: IfaceRow | null) {
        if (!r || fixed(r)) return;
        editor.removeInterfaceItem(r.item, neighbour(rows, r.key));
    }

    const addItems = () => [
        { id: 'input', label: t('Input'), icon: 'lucide:log-in', onclick: () => void editor.addInterfaceSocketAt('inputs') },
        { id: 'output', label: t('Output'), icon: 'lucide:log-out', onclick: () => void editor.addInterfaceSocketAt('outputs') },
        { id: 'panel', label: t('Panel'), icon: 'lucide:panel-top', onclick: () => void editor.addInterfacePanelAt() }
    ];

    function menu(e: MouseEvent, r: IfaceRow) {
        e.preventDefault();
        select(r);
        if (editor.readonly) return;
        openContextMenu(e.clientX, e.clientY, [
            { id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', disabled: fixed(r), onclick: () => editor.duplicateInterfaceItem(r.item) },
            { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', disabled: fixed(r), onclick: () => remove(r) }
        ]);
    }

    function keydown(e: KeyboardEvent, r: IfaceRow) {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            select(r);
        } else if (e.key === 'Delete') {
            e.preventDefault();
            e.stopPropagation();
            remove(r);
        } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            e.stopPropagation();
            const next = rows[rows.findIndex((x) => x.key === r.key) + (e.key === 'ArrowDown' ? 1 : -1)];
            if (next) {
                select(next);
                document.querySelector<HTMLElement>(`[data-iface-row="${CSS.escape(next.key)}"]`)?.focus();
            }
        } else if (e.key === 'F2') {
            e.preventDefault();
            renaming = r.key;
        }
    }

    // ── Renaming in place ────────────────────────────────────────────────────

    let renaming = $state<string | null>(null);

    function rename(r: IfaceRow, name: string) {
        renaming = null;
        const text = name.trim();
        if (!text) return;
        if (r.item.kind === 'panel') editor.updateInterfacePanel(r.item.id, { name: text });
        else editor.updateInterfaceSocket(r.item.side, r.item.id, { name: text });
    }

    const focusField = (el: HTMLElement) => {
        const input = el.querySelector('input');
        input?.focus();
        input?.select();
    };

    // ── Dragging ─────────────────────────────────────────────────────────────

    let drop = $state<{ key: string | null; zone: DropZone } | null>(null);
    let dragging: IfaceItem | null = null;

    function dragstart(e: DragEvent, r: IfaceRow) {
        if (editor.readonly || fixed(r)) {
            e.preventDefault();
            return;
        }
        dragging = r.item;
        select(r);
        e.dataTransfer?.setData(DRAG_TYPE, r.key);
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
    }

    function dragover(e: DragEvent, r: IfaceRow) {
        if (!dragging || !e.dataTransfer?.types.includes(DRAG_TYPE)) return;
        e.preventDefault();
        e.stopPropagation();
        e.dataTransfer.dropEffect = 'move';
        // A panel holds sockets; panels don't go inside one another.
        drop = { key: r.key, zone: dropZone(e, r.item.kind === 'panel' && dragging.kind === 'socket') };
    }

    function dragover_end(e: DragEvent) {
        if (e.target !== e.currentTarget || !dragging || !e.dataTransfer?.types.includes(DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        drop = { key: null, zone: 'after' };
    }

    function dropped(e: DragEvent) {
        const at = drop;
        const item = dragging;
        drop = null;
        if (!at || !item) return;
        e.preventDefault();
        e.stopPropagation();
        const target = at.key === null ? null : (rows.find((r) => r.key === at.key) ?? null);
        const place = dropPlacement(editor.iface, item, target, at.zone);
        if (!place) return;
        if (place.kind === 'panel') editor.placeInterfacePanel(item.id, place.index);
        else if (item.kind === 'socket') editor.placeInterfaceSocket(item.side, item.id, place);
        editor.interfaceActive = item;
    }

    function dragend() {
        dragging = null;
        drop = null;
    }

</script>

<div class="it">
    <div class="it-tools">
        <MenuButton size="xs" compact icon="lucide:plus" aria_label={t('Add')} tooltip={tip('Add an input, an output or a panel')} heading={t('Add')} items={addItems} />
        <Button size="xs" compact variant="ghost" icon="lucide:minus" aria_label={t('Remove')} tooltip={tip('Remove the selected item')} disabled={!active || fixed(active)} onclick={() => remove(active)} />
    </div>
    <div
        class="it-list"
        class:drop-end={drop?.key === null}
        role="tree"
        aria-label={t('Interface')}
        tabindex="-1"
        ondragover={dragover_end}
        ondragleave={(e) => { if (e.target === e.currentTarget && drop?.key === null) drop = null; }}
        ondrop={dropped}
    >
        {#each rows as r (r.key)}
            {@const name = r.sock?.name ?? r.panel?.name ?? ''}
            {@const is_fixed = fixed(r)}
            {@const output = r.item.kind === 'socket' && r.item.side === 'outputs'}
            <!-- A div, not a button: a drag can't start on a button in Firefox. -->
            <div
                class="it-row"
                class:is-selected={active?.key === r.key}
                class:drop-before={drop?.key === r.key && drop.zone === 'before'}
                class:drop-after={drop?.key === r.key && drop.zone === 'after'}
                class:drop-inside={drop?.key === r.key && drop.zone === 'inside'}
                role="treeitem"
                aria-selected={active?.key === r.key}
                aria-level={r.depth + 1}
                aria-expanded={r.panel ? !folded.has(r.panel.id) : undefined}
                aria-label={name}
                data-iface-row={r.key}
                tabindex={active?.key === r.key ? 0 : -1}
                draggable={!is_fixed && renaming !== r.key}
                style="padding-inline-start: calc({r.depth} * 0.9rem + var(--space-2xs));"
                onclick={() => select(r)}
                ondblclick={() => { if (!is_fixed) renaming = r.key; }}
                oncontextmenu={(e) => menu(e, r)}
                onkeydown={(e) => keydown(e, r)}
                ondragstart={(e) => dragstart(e, r)}
                ondragover={(e) => dragover(e, r)}
                ondragleave={() => (drop = drop?.key === r.key ? null : drop)}
                ondrop={dropped}
                ondragend={dragend}
            >
                {#if r.panel}
                    <TreeArrow open={!folded.has(r.panel.id)} ontoggle={() => editor.foldInterfacePanel(r.panel!.id)} tooltip={folded.has(r.panel.id) ? tip('Show its sockets') : tip('Fold its sockets')} />
                {:else if !output}
                    <span class="sb-dot" style="--sb-dot: {socketType(r.sock!.type).colour}"></span>
                {/if}
                {#if renaming === r.key}
                    <div class="it-name" {@attach focusField}>
                        <TextField
                            compact
                            aria_label={r.panel ? t('Panel name') : t('Socket name')}
                            value={name}
                            onchange={(e) => rename(r, (e.currentTarget as HTMLInputElement).value)}
                            onblur={() => (renaming = null)}
                            onkeydown={(e) => {
                                e.stopPropagation();
                                if (e.key === 'Escape') renaming = null;
                                else if (e.key === 'Enter') rename(r, (e.currentTarget as HTMLInputElement).value);
                            }}
                        />
                    </div>
                {:else}
                    <div class="it-name" class:it-output={output} translate={is_fixed ? undefined : 'no'}>{is_fixed ? t.node(name) : name}</div>
                {/if}
                {#if r.panel?.toggle}
                    <div class="it-mark" role="img" aria-label={t('Has a toggle')} data-tooltip={tip('Has a toggle')}><Icon icon="lucide:toggle-right" size="0.75rem" colour="currentColor" /></div>
                {/if}
                {#if is_fixed}
                    <div class="it-mark" role="img" aria-label={t('Fixed')} data-tooltip={tip("A behaviour's own socket: only its default can change")}><Icon icon="lucide:lock" size="0.75rem" colour="currentColor" /></div>
                {/if}
                {#if output}
                    <span class="sb-dot" style="--sb-dot: {socketType(r.sock!.type).colour}"></span>
                {/if}
            </div>
        {:else}
            <div class="sb-muted">{editor.path.length === 1
                ? t('None. Use + or link into an empty socket of the Input or Output node.')
                : t('None. Use + or link into an empty socket of the Group Input or Group Output node.')}</div>
        {/each}
    </div>
</div>

<style>

    .it {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .it-tools {
        display:     flex;
        align-items: center;
        gap:         1px;
    }

    .it-list {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        min-height:     4rem;
        max-height:     20rem;
        overflow-y:     auto;
        padding:        var(--space-2xs);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-sm);
    }

    .it-row {
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        gap:           var(--space-2xs);
        min-width:     0;
        min-height:    var(--control-compact-height, 1.5rem);
        padding:       var(--space-3xs) var(--space-2xs);
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        cursor:        default;
        user-select:   none;
    }

    .it-row:hover { background: var(--colour-state-hover); }
    .it-row:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }

    .it-row.drop-before { box-shadow: inset 0 2px 0 var(--colour-primary); }
    .it-row.drop-after  { box-shadow: inset 0 -2px 0 var(--colour-primary); }
    .it-row.drop-inside { box-shadow: inset 0 0 0 1px var(--colour-primary); }
    .it-list.drop-end   { box-shadow: inset 0 -2px 0 var(--colour-primary); }

    .it-row.is-selected {
        background: var(--colour-list-item-inner-selected);
        color:      var(--colour-list-item-text-selected);
    }

    .it-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    /* An output's name sits by its socket, at the line's end, as on a node. */
    .it-output { text-align: end; }

    .it-mark {
        display: flex;
        flex:    none;
        color:   var(--colour-text-tertiary);
    }

</style>
