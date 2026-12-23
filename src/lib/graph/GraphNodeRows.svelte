<!-- A node's rows (GraphNode.svelte), in Blender's order: outputs, properties, inputs, then its
     panels (docs/graph/nodes/menus-and-panels.md#panels), each a header with its toggle and its own
     outputs and inputs, greyed while its toggle is off, folded to the header with its linked
     sockets on it, then the empty sockets and the Add buttons of its item lists. An unlinked input
     shows its widget, a linked one only its name (docs/PHILOSOPHY.md#graph-principles, principle
     1). A multi-input socket's pill shows where a link dragged onto it would go, and a press on an
     input's socket picks up its link. -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import { useConnection } from '@xyflow/svelte';
    import Button from '#lib/components/Button.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { useEditor } from './context.ts';
    import { described, fieldMenu, folderInput, hasWidget, inputValue, shownOptions, socketTip, unpickedFields } from './registry.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { nodeConnection, unusedByConnection } from './models.svelte.ts';
    import { suggestBy } from './suggest.svelte.ts';
    import type { GraphNodeData, ItemsDescriptor, NodeDescriptor, ResolvedSocket } from './types.ts';
    import { panelOff, userPanels, type Laid, type PanelRows } from './panels.ts';
    import SocketWidget from './SocketWidget.svelte';
    import { usePickUp } from './pickup.ts';
    import { dropAt, pointer, slotPx, type Drop } from './multi-input.ts';

    interface Props {
        id:             string;
        data:           GraphNodeData;
        def:            NodeDescriptor | undefined;
        /** The inputs and outputs shown, laid out in its panels. */
        laid:           Laid;
        /** Every input, hidden ones too: a path's Folder can be. */
        all_inputs:     ResolvedSocket[];
        /** The node's element. */
        node:           HTMLElement | undefined;
        socket_handle:  Snippet<[ResolvedSocket, 'in' | 'out']>;
    }

    let { id, data, def, laid, all_inputs, node, socket_handle }: Props = $props();

    const editor = useEditor();

    const has_widget = (s: ResolvedSocket) => hasWidget(s) && !editor.isLinked(id, s.handle);

    // Multi-input sockets (docs/editors/node-editor/nodes-and-links.md#multi-input-sockets): a pill
    // one slot per link, and where a link being dragged onto it would go.
    const slot = slotPx();
    const count = (s: ResolvedSocket) => editor.linksInto(id, s.handle).length;
    const connection = useConnection();
    const dropping = $derived.by((): { handle: string; drop: Drop } | null => {
        const c = connection.current;
        if (!c.inProgress || c.toHandle?.nodeId !== id || !c.toHandle.id || !node) return null;
        void c.pointer; // follows the pointer
        const handle = c.toHandle.id;
        if (!editor.isMulti(id, handle)) return null;
        const el = node.querySelector(`[data-handleid="${CSS.escape(handle)}"]`);
        return el ? { handle, drop: dropAt(el.getBoundingClientRect(), count({ handle } as ResolvedSocket), pointer.x, pointer.y) } : null;
    });

    /** Where a multi-input's pill starts in its row, which can be taller than the pill. */
    function pill_top(s: ResolvedSocket): number {
        const el = node?.querySelector<HTMLElement>(`[data-handleid="${CSS.escape(s.handle)}"]`);
        const row = el?.closest<HTMLElement>('.gn-row');
        if (!el || !row) return 0;
        const r = row.getBoundingClientRect();
        // Measured on screen (the handle is centred with a transform), then back to node pixels.
        return (el.getBoundingClientRect().top - r.top) / (r.height / row.offsetHeight || 1);
    }

    const pick_up = usePickUp(() => id);

    const set = (s: ResolvedSocket) => (v: unknown) => editor.setValue(id, s.id, v);

    /** A file path's Folder beside it, while it has a widget to fill. */
    function folder_of(s: ResolvedSocket) {
        const f = folderInput(s, all_inputs);
        return f && has_widget(f) ? { value: String(inputValue(data, f) ?? ''), onchange: set(f) } : undefined;
    }
    // A field list's Add menu sits under its fields, where an item list's empty socket would be,
    // while there's a field left to pick (docs/graph/nodes/item-lists.md#field-lists); a numbered
    // list's and a menu's Add Item button under its items, as Blender's Index Switch's.
    // A list in a panel has it there, shown while the panel's open
    // (docs/graph/nodes/menus-and-panels.md#panels).
    const add_lists = $derived(
        editor.readonly || data.ui.hide_unused
            ? []
            : (def?.items ?? []).filter((l) => l.numbered || l.menu || (l.fields && unpickedFields(data, l).length))
    );
    const in_panel = (l: ItemsDescriptor) => !!l.panel && laid.panels.some((p) => p.panel.id === l.panel);

    const open = (p: PanelRows) => editor.isPanelOpen(id, data, p.panel.id);
    /** What a folded panel keeps on its header: its linked sockets, so their links meet there. */
    const kept = (list: ResolvedSocket[]) => list.filter((s) => editor.isLinked(id, s.handle));
    /** A panel's name and description: a group's, the user's, as typed; a type's translated. */
    const typed = $derived(userPanels(def));
    const panel_name = (p: PanelRows) => (typed ? p.panel.name : t.node(p.panel.name));
    const panel_tip = (p: PanelRows) => (typed ? p.panel.description || undefined : described(p.panel.description));
    /** A toggle's widget, named for its panel, as Blender draws Coat's in its header. */
    const as_toggle = (p: PanelRows, s: ResolvedSocket): ResolvedSocket => ({ ...s, label: panel_name(p) });

</script>

    {#each laid.outputs as s (s.handle)}{@render out_row(s)}{/each}

    {#each def?.properties ?? [] as p (p.id)}
        <div class="gn-row">
            <!-- A property has no label, as in Blender: its value says what it is. -->
            <div class="gn-property nodrag" inert={editor.readonly}>
                <Select
                    compact
                    aria_label={t.node(p.name, undefined, p.context)}
                    value={String(data.properties[p.id] ?? p.default)}
                    options={shownOptions(p.options)}
                    onchange={(o) => o && editor.setProperty(id, p.id, o.value)}
                />
            </div>
        </div>
    {/each}

    {#each laid.inputs as s (s.handle)}{@render in_row(s)}{/each}

    {#each laid.panels as p (p.panel.id)}
        {@const is_open = open(p)}
        <!-- The header opens and folds it, as Blender's; its toggle's widget is its own. -->
        <div
            class="gn-row gn-panel nodrag"
            role="button"
            tabindex="-1"
            aria-expanded={is_open}
            aria-label={panel_name(p)}
            data-tooltip={panel_tip(p)}
            onclick={(e) => { if (!(e.target as Element).closest('.svelte-flow__handle')) editor.togglePanel(id, p.panel.id); }}
            onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); editor.togglePanel(id, p.panel.id); } }}
        >
            <TreeArrow open={is_open} />
            {#if p.toggle}
                {@const s = p.toggle}
                <div class="gn-pickup" role="presentation" onmousedowncapture={(e) => pick_up(e, s.handle)} ontouchstartcapture={(e) => pick_up(e, s.handle)}>
                    {@render socket_handle(s, 'in')}
                </div>
                {#if has_widget(s)}
                    <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
                    <div class="gn-panel-toggle" inert={editor.readonly} onclick={(e) => e.stopPropagation()} data-tooltip={socketTip(s, 'in')}>
                        <SocketWidget socket={as_toggle(p, s)} value={inputValue(data, s)} onchange={set(s)} node={id} />
                    </div>
                {:else}
                    <span class="gn-name gn-panel-name" translate={typed ? 'no' : undefined}>{panel_name(p)}</span>
                {/if}
            {:else}
                <span class="gn-name gn-panel-name" translate={typed ? 'no' : undefined}>{panel_name(p)}</span>
            {/if}
            {#if !is_open}
                {#each kept(p.inputs) as s (s.handle)}{@render socket_handle(s, 'in')}{/each}
                {#each kept(p.outputs) as s (s.handle)}{@render socket_handle(s, 'out')}{/each}
            {/if}
        </div>
        {#if is_open}
            {@const off = panelOff(p, (s) => inputValue(data, s), (s) => editor.isLinked(id, s.handle))}
            {#each p.outputs as s (s.handle)}{@render out_row(s, off)}{/each}
            {#each p.inputs as s (s.handle)}{@render in_row(s, off)}{/each}
            {#each add_lists.filter((l) => l.panel === p.panel.id) as list (list.id)}{@render add_row(list, off)}{/each}
        {/if}
    {/each}

    {#each laid.after_outputs as s (s.handle)}{@render out_row(s)}{/each}
    {#each laid.after_inputs as s (s.handle)}{@render in_row(s)}{/each}

{#snippet out_row(s: ResolvedSocket, off = false)}
        <div class="gn-row gn-row--out" class:gn-row--off={off} data-tooltip={socketTip(s, 'out')}>
            {#if !s.name && s.hint}
                <span class="gn-name gn-hint">{s.hint}</span>
            {:else}
                <span class="gn-name">{s.label}</span>
            {/if}
            {@render socket_handle(s, 'out')}
        </div>
{/snippet}

{#snippet in_row(s: ResolvedSocket, off = false)}
        {@const unused = unusedByConnection(data, s, all_inputs, (h) => editor.isLinked(id, h))}
        <div
            class="gn-row gn-row--in"
            class:gn-row--unused={unused}
            class:gn-row--off={off}
            class:gn-row--tall={s.input?.multiline && has_widget(s)}
            class:gn-row--date={s.input?.subtype === 'date' && has_widget(s)}
            class:gn-row--vector={s.type.widget === 'vector' && has_widget(s)}
            class:gn-row--curve={s.type.widget === 'curve' && has_widget(s)}
            class:gn-row--multi={s.input?.multi}
            style={s.input?.multi ? `height: max(var(--ne-row-height), ${Math.max(1, count(s)) * slot + 4}px)` : undefined}
            data-tooltip={unused ? tip('{description}\nNot used: {why}', { description: socketTip(s, 'in'), why: unused }) : socketTip(s, 'in')}
        >
            <!-- Captures the press before the Handle, to pick up an existing link. -->
            <div
                class="gn-pickup"
                role="presentation"
                onmousedowncapture={(e) => pick_up(e, s.handle)}
                ontouchstartcapture={(e) => pick_up(e, s.handle)}
            >
                {@render socket_handle(s, 'in')}
            </div>
            {#if dropping?.handle === s.handle}
                {@const d = dropping.drop}
                <div class="gn-drop" style="top: {pill_top(s) + d.insert * slot}px" aria-hidden="true"></div>
            {/if}
            {#if has_widget(s)}
                <div class="gn-widget" inert={editor.readonly}>
                    <SocketWidget socket={s} value={inputValue(data, s)} onchange={set(s)} folder={folder_of(s)} onswap={(type) => editor.swapType(id, type)} node={id}
                        by={s.input?.suggest_by ? suggestBy(data, s, all_inputs, (h) => editor.isLinked(id, h)) : undefined} />
                </div>
            {:else if s.hint}
                <span class="gn-name gn-hint">{s.hint}</span>
            {:else}
                <span class="gn-name">{s.label}</span>
            {/if}
        </div>
{/snippet}

    {#each add_lists.filter((l) => !in_panel(l)) as list (list.id)}{@render add_row(list)}{/each}

{#snippet add_row(list: ItemsDescriptor, off = false)}
        <div class="gn-row nodrag" class:gn-row--off={off}>
            {#if list.numbered || list.menu}
                <Button
                    variant="ghost"
                    size="xs"
                    width="full"
                    icon="lucide:plus"
                    tooltip={described(list.description)}
                    onclick={() => editor.addItem(id, list.id)}
                >{t('Add {item}', { item: t.node(list.item_name) })}</Button>
            {:else}
                <MenuButton
                    size="xs"
                    width="full"
                    icon="lucide:plus"
                    label={t('Add {item}', { item: t.node(list.item_name) })}
                    tooltip={described(list.description)}
                    heading={t.node(list.name)}
                    items={() => fieldMenu(data, list, (f) => editor.pickField(id, list.id, f), nodeConnection(data, all_inputs, (h) => editor.isLinked(id, h)))}
                />
            {/if}
        </div>
{/snippet}

<style>

    .gn-row {
        position:    relative;
        display:     flex;
        align-items: center;
        min-height:  var(--ne-row-height);
        padding:     0 var(--space-sm);
    }

    .gn-row--out  { justify-content: flex-end; }

    /* A setting the model's connection doesn't send: kept, but greyed out, as Blender draws an
       input that does nothing (docs/graph/nodes/menus-and-panels.md#inputs-a-connection-uses); and
       a panel's contents while its toggle is off, as Blender greys them, still linked and edited
       (docs/graph/nodes/menus-and-panels.md#panels). What's in the row is greyed, never the row:
       its opacity would put the socket under the edges that resize the node, so a drag off it
       widened the node rather than picking up its link. */
    /* The widget has no box of its own (`display: contents`, below), which an opacity on it
       does nothing to: what it holds is greyed. */
    :is(.gn-row--unused, .gn-row--off) > :not(.gn-pickup, .gn-drop, .gn-widget),
    :is(.gn-row--unused, .gn-row--off) > :is(.gn-pickup, .gn-widget) > :global(*) { opacity: var(--opacity-50, 0.5); }
    .gn-row--tall { padding-block: var(--space-2xs); }

    /* A tall row (text area) has its name on the first line: the socket sits there. */
    .gn-row--tall :global(.gn-socket) { top: calc(var(--space-2xs) + 0.5lh); }

    /* A date's buttons are over its text, which has the name: two rows, each part centred in one,
       and the socket sits by the text. */
    .gn-row--date { --gn-date-pad: calc((var(--ne-row-height) - var(--control-compact-height)) / 2); padding-block: var(--gn-date-pad); }
    .gn-row--date :global(.dw) { gap: calc(2 * var(--gn-date-pad)); }
    .gn-row--date :global(.gn-socket) { top: calc(100% - var(--ne-row-height) / 2); }

    /* A vector's name is a line over its numbers, as Blender's: the socket sits by the name. */
    .gn-row--vector { --gn-vector-pad: calc((var(--ne-row-height) - var(--control-compact-height)) / 2); padding-block: var(--gn-vector-pad); }
    .gn-row--vector :global(.gn-socket) { top: calc(var(--ne-row-height) / 2); }

    /* A curve's widget has no name, as Blender's: the socket sits by its first row. */
    .gn-row--curve :global(.gn-socket) { top: calc(var(--space-2xs) + var(--control-compact-height) / 2); }

    .gn-property { width: 100%; min-width: 0; }

    /* A panel's header, Blender's: its arrow and name, or its toggle's widget named for it, on a
       band of its own; a folded one's linked sockets meet on its edges. */
    .gn-panel {
        gap:        var(--space-2xs);
        margin-top: var(--space-3xs);
        background: var(--control-compact-bg);
        cursor:     pointer;
        color:      var(--colour-text-secondary);
    }

    .gn-panel:hover           { background: var(--control-compact-bg-hover); }
    .gn-panel-name            { font-weight: var(--font-weight-semibold); }
    .gn-panel-toggle          { display: flex; flex: 1; min-width: 0; cursor: auto; }

    /* Widgets sit straight in the row; inside a linked group they can't be used. */
    .gn-widget          { display: contents; }
    .gn-property[inert] { opacity: 0.75; }

    .gn-name {
        white-space:   nowrap;
        overflow:      hidden;
        text-overflow: ellipsis;
    }

    /* What linking onto an item list's empty socket adds. */
    .gn-hint { color: var(--colour-text-tertiary); }

    /* Doesn't affect layout: the handle inside is positioned against the row. */
    .gn-pickup { display: contents; }

    /* A multi-input socket: a pill one slot tall per link, its name on the first slot. */
    .gn-row--multi { align-items: flex-start; }
    .gn-row--multi .gn-name { line-height: var(--ne-row-height); }

    /* Where a link being dragged onto the pill would go: a line for an insert, the slot for a
       replace. */
    .gn-drop {
        position:       absolute;
        inset-inline-start:           calc(var(--ne-socket-size) * -1);
        width:          calc(var(--ne-socket-size) * 2);
        height:         2px;
        margin-top:     -1px;
        background:     var(--colour-text-primary);
        border-radius:  1px;
        pointer-events: none;
        z-index:        calc(var(--z-raised) + 2); /* over the pill */
    }

</style>
