<!-- The Node tab's input values (NodePanel.svelte), Blender's Properties panel: each input with a
     widget through the node's own, a linked one's greyed out with a button selecting what feeds
     it, those in the node's panels under a fold each, opened and folded with the node's own, its
     toggle in its header, greyed while that's off (docs/graph/nodes/menus-and-panels.md#panels),
     and an item list in a panel under that panel's fold, after its values. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import { useEditor } from './context.ts';
    import { folderInput, hasWidget, inputValue, nodeDef, socketTip } from './registry.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { unusedByConnection } from './models.svelte.ts';
    import { suggestBy } from './suggest.svelte.ts';
    import SocketWidget from './SocketWidget.svelte';
    import type { GraphEdge, GraphNode } from './editor.svelte.ts';
    import { laidOut, listPanels, nodePanels, panelOff, userPanels } from './panels.ts';
    import type { ItemsDescriptor, ResolvedSocket } from './types.ts';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import ItemListSection from './ItemListSection.svelte';

    interface Props {
        node:    GraphNode;
        /** Its inputs with a widget, as the tab shows them. */
        valued:  ResolvedSocket[];
        /** Every input, for a path's Folder and what a connection uses. */
        inputs:  ResolvedSocket[];
        /** Where a link comes from, and selecting it. */
        from:    (e: GraphEdge) => { label: string; colour: string };
        select:  (e: GraphEdge) => void;
        /** A field list's fields not picked yet, for its + menu. */
        menu:    (list: ItemsDescriptor) => MenuButtonItem[];
    }

    let { node, valued, inputs, from, select, menu }: Props = $props();

    const editor = useEditor();

    const def = $derived(nodeDef(node.data.type));
    const laid = $derived(laidOut(nodePanels(def, node.data, editor.iface, editor.groupIface), valued, [], listPanels(def)));
    /** A group's panels are named by the user, so shown as typed, as on the node (`userPanels`). */
    const typed = $derived(userPanels(def));
    const linked = (s: ResolvedSocket) => editor.isLinked(node.id, s.handle);
    const set = (s: ResolvedSocket) => (v: unknown) => editor.setValue(node.id, s.id, v);

    /** A file path's Folder beside it, while that has a widget to fill. */
    function folder_of(s: ResolvedSocket) {
        const f = folderInput(s, inputs);
        return f && hasWidget(f) && !linked(f) ? { value: String(inputValue(node.data, f) ?? ''), onchange: set(f) } : undefined;
    }

</script>

{#each laid.inputs as s (s.handle)}{@render value(s)}{/each}

{#each laid.panels as p (p.panel.id)}
    <CollapsibleSection
        compact
        title={typed ? p.panel.name : t.node(p.panel.name)}
        as_typed={typed}
        open={editor.isPanelOpen(node.id, node.data, p.panel.id)}
        ontoggle={() => editor.togglePanel(node.id, p.panel.id)}
        actions={p.toggle ? toggle : undefined}
    >
        {@const off = panelOff(p, (s) => inputValue(node.data, s), linked)}
        {#each p.inputs as s (s.handle)}{@render value(s, off)}{/each}
        {#each (def?.items ?? []).filter((l) => l.panel === p.panel.id && !userPanels(def)) as list (list.id)}
            <div class:nv-dim={off}><ItemListSection node={node.id} {list} menu={() => menu(list)} /></div>
        {/each}
    </CollapsibleSection>
    {#snippet toggle()}
        {#if p.toggle}<div class="nv-toggle">{@render value(p.toggle)}</div>{/if}
    {/snippet}
{/each}

<!-- Greyed once, whichever reasons it has: linked, read-only, unused or in a panel that's off. -->
{#snippet value(s: ResolvedSocket, off = false)}
    {#if linked(s)}
        {@const e = editor.linksInto(node.id, s.handle)[0]}
        {@const f = from(e)}
        <div class="sb-row" data-tooltip={socketTip(s, 'in')}>
            <div class="sb-grow nv-linked" inert>
                <SocketWidget socket={s} value={inputValue(node.data, s)} onchange={() => {}} />
            </div>
            <Button
                variant="ghost"
                size="sm"
                icon="lucide:link"
                aria_label={t('{input}: linked from {source}', { input: s.label, source: f.label })}
                tooltip={tip('Linked from {source}. Click to select it.', { source: f.label })}
                onclick={() => select(e)}
            />
        </div>
    {:else}
        {@const unused = unusedByConnection(node.data, s, inputs, (h) => editor.isLinked(node.id, h))}
        <!-- The tooltip outside: an inert element is skipped under the pointer. -->
        <div class:nv-dim={unused || off || editor.readonly} data-tooltip={unused ? tip('{description}\nNot used: {why}', { description: socketTip(s, 'in'), why: unused }) : socketTip(s, 'in')}>
            <div inert={editor.readonly}>
                <SocketWidget socket={s} value={inputValue(node.data, s)} onchange={set(s)} folder={folder_of(s)} onswap={(type) => editor.swapType(node.id, type)} node={node.id}
                    by={s.input?.suggest_by ? suggestBy(node.data, s, inputs, (h) => editor.isLinked(node.id, h)) : undefined} />
            </div>
        </div>
    {/if}
{/snippet}

<style>

    /* A linked input's widget, greyed out: its value comes from the link, in a panel that's off
       too. So is a field of a read-only group whose widget has no disabled state of its own, a
       setting the model's connection doesn't send
       (docs/graph/nodes/menus-and-panels.md#inputs-a-connection-uses), and a panel's values while
       its toggle is off, greyed as on the node, still edited. */
    .nv-linked,
    .nv-dim { opacity: var(--opacity-50, 0.5); }

    /* A panel's toggle in its fold's header, beside the arrow. */
    .nv-toggle { min-width: 8rem; }

</style>
