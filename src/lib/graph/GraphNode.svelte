<!-- The node component. Every node type is drawn from its engine descriptor, in Blender's order:
     header, outputs, properties, inputs. Unlinked inputs show their widget; linked inputs show only
     their name (docs/PHILOSOPHY.md#graph-principles, principle 1). A muted node is greyed out, with
     red lines from each passed-through input to its output (docs/graph/model.md#node-display).
     Its parts: the header (GraphNodeHeader), the rows (GraphNodeRows), a muted node's lines
     (GraphNodeWires) and the output preview's fold (GraphNodePreview). Reroutes and frames have
     their own components. -->
<script lang="ts">

    import { Handle, Position, type NodeProps } from '@xyflow/svelte';
    import type { GraphNode } from './editor.svelte.ts';
    import { useEditor, useWorkflow } from './context.ts';
    import { internalLinks, nodeDef, resolveSockets, unusedByMenu } from './registry.svelte.ts';
    import type { ResolvedSocket } from './types.ts';
    import GraphNodeHeader from './GraphNodeHeader.svelte';
    import GraphNodeHint from './GraphNodeHint.svelte';
    import GraphNodePreview from './GraphNodePreview.svelte';
    import GraphNodeRows from './GraphNodeRows.svelte';
    import GraphNodeWires from './GraphNodeWires.svelte';
    import { resizeNode } from './resize.ts';
    import { issueText } from './run.svelte.ts';
    import { slotPx } from './multi-input.ts';
    import { fieldType, key as fieldKey } from './fields.ts';
    import { defaultColour } from './icons.ts';
    import { laidOut, listPanels, nodePanels } from './panels.ts';
    import { engineText } from '#lib/app/errors.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    const wf = useWorkflow();
    const editor = useEditor();
    const run = wf.run;

    let { id, data, selected }: NodeProps<GraphNode> = $props();

    const def       = $derived(nodeDef(data.type));
    const sockets   = $derived(resolveSockets(editor.pairedData(data), editor.iface, editor.groupIface, editor.widgetHints));
    const collapsed = $derived(!!data.ui.collapsed);

    // Hidden sockets (Ctrl+H, or collapsed) still draw when linked, so links stay attached.
    // Inputs the menu's value doesn't use are hidden too.
    const is_linked = (handle: string) => editor.isLinked(id, handle);
    function shown(s: ResolvedSocket): boolean {
        if (unusedByMenu(data, s, sockets.inputs, is_linked)) return false;
        if (!collapsed && !data.ui.hide_unused) return true;
        return editor.isLinked(id, s.handle);
    }

    const inputs  = $derived(sockets.inputs.filter(shown));
    // A curve's widget wants room, so its node starts wider, as Blender's curve nodes do.
    const wide    = $derived(inputs.some((s) => s.type.widget === 'curve'));
    const outputs = $derived(sockets.outputs.filter(shown));
    // Its panels (docs/graph/nodes/menus-and-panels.md#panels): the sockets in a folded one drawn
    // only when linked, on its header.
    const laid    = $derived(
        laidOut(nodePanels(def, data, editor.iface, editor.groupIface), inputs, outputs, data.ui.hide_unused || collapsed ? undefined : listPanels(def))
    );

    // Svelte Flow caches handle positions; refresh them whenever the visible sockets change.
    // A multi-input socket's pill grows with its links, which moves the sockets below it. Not
    // when the node is drawn: Svelte Flow measures new nodes itself, all at once.
    const handle_key = $derived(
        [
            collapsed,
            ...laid.panels.map((p) => `${p.panel.id}${editor.isPanelOpen(id, data, p.panel.id) ? '+' : '-'}`),
            ...inputs.map((s) => (s.input?.multi ? `${s.handle}*${editor.linksInto(id, s.handle).length}` : s.handle)),
            '|',
            ...outputs.map((s) => s.handle)
        ].join(',')
    );
    let drawn = false;
    $effect(() => {
        void handle_key;
        if (drawn) editor.refreshHandles(id);
        drawn = true;
    });

    // Group instances (docs/graph/groups.md#definitions-and-instances)
    const is_group  = $derived(def?.kind === 'group');
    const group_def = $derived(is_group && data.group ? editor.groups[data.group] : undefined);
    // Linked from another workflow (docs/graph/groups.md#linked-workflows), and its source missing.
    const missing   = $derived(!!(data.group && editor.doc.missing[data.group]));
    // Unknown type, missing group or missing link source: the header turns red.
    const broken    = $derived(!def || (is_group && !group_def) || missing);
    // Header colour: the node's own (Node › Colour), else its category's.
    const header    = $derived(
        broken ? 'var(--colour-feedback-error)'
        : data.mute ? 'var(--ne-header-muted)'
        : data.ui.colour ?? defaultColour(def)
    );

    // Muted: lines from each input passed through to the output it feeds (GraphNodeWires).
    let node_el = $state<HTMLDivElement>();
    const internal = $derived(
        data.mute ? internalLinks(sockets.inputs, sockets.outputs, (h) => editor.isLinked(id, h)) : []
    );

    // Run state for this node in the instance context we entered through.
    const path       = $derived(editor.prefix + id);
    const issues     = $derived(run.issuesFor(path, editor.groupId, id));
    const node_state = $derived(
        run.statusOf(path) ?? (issues.length ? { status: 'error' as const, message: issueText(issues[0]) } : undefined)
    );
    const is_preview = $derived(def?.kind === 'preview');
    const stream     = $derived(run.streams[path]);
    // Only an instance looks inside: every node reading every entry would cost per pass.
    const progress   = $derived(def?.kind === 'group' ? run.progressOf(path) : run.progress[path]);
    // What Run to Here gave back, until a run reaches the node again.
    const reached    = $derived(run.reached[path] ?? null);
    const reached_rows = $derived(
        reached ? sockets.outputs.filter((s) => !s.virtual && s.id in reached).map((s) => ({ s, value: reached[s.id] })) : []
    );

    // What the node shows of its output, folded (GraphNodePreview).
    const has_preview = $derived(!!stream || reached_rows.length > 0 || is_preview);

    // A multi-input socket's pill is one slot per link
    // (docs/editors/node-editor/nodes-and-links.md#multi-input-sockets).
    const slot = slotPx();
    const count = (s: ResolvedSocket) => editor.linksInto(id, s.handle).length;

    // A socket's shape, as Blender's (docs/graph/fields.md#socket-shapes): a diamond where a field
    // goes, a diamond with a dot where one could, a circle where only one value can.
    function shape(s: ResolvedSocket, side: 'in' | 'out'): string {
        if (s.virtual) return '';
        const fields = editor.fields;
        const k = fieldKey(id, s.handle);
        if (side === 'in') return fields.fed.has(k) ? 'gn-socket--field' : s.input?.field && fieldType(s.input, s.type.id) ? 'gn-socket--either' : '';
        const out = def?.outputs.find((o) => o.id === s.id);
        const gives = out?.field;
        if (!gives || !fieldType(out, s.type.id)) return '';
        return gives === 'source' || fields.outputs.has(k) ? 'gn-socket--field' : 'gn-socket--either';
    }

</script>

{#snippet socket_handle(s: ResolvedSocket, side: 'in' | 'out')}
    <Handle
        id={s.handle}
        type={side === 'in' ? 'target' : 'source'}
        position={side === 'in' ? Position.Left : Position.Right}
        class="gn-socket {s.virtual ? 'gn-socket--virtual' : ''} {s.input?.multi && !collapsed ? 'gn-socket--multi' : ''} {shape(s, side)}"
        style="--gn-socket: {s.type.colour}; {s.input?.multi && !collapsed ? `--gn-slots: ${Math.max(1, count(s))}; --gn-slot: ${slot}px` : ''}"
    />
{/snippet}

<div
    bind:this={node_el}
    class="gn"
    class:gn--selected={selected}
    class:gn--muted={data.mute}
    class:gn--collapsed={collapsed}
    class:gn--unknown={broken}
    class:gn--group={is_group}
    class:gn--wide={wide}
    class:gn--running={node_state?.status === 'running'}
    class:gn--error={node_state?.status === 'error'}
    class:gn--skipped={node_state?.status === 'skipped'}
    class:gn--held={node_state?.status === 'held'}
    class:gn--reached={!!reached}
    style="{is_group ? `--gn-header: ${header}; ` : ''}{data.ui.width ? `--gn-width: ${data.ui.width}px` : ''}"
>
    {#if !editor.readonly}
        <!-- Blender's resize: drag a side edge to widen the node. Sockets on the edge are above. -->
        <div class="gn-edge gn-edge--left nodrag" role="presentation" onpointerdown={(e) => resizeNode(editor, id, 'left', e)}></div>
        <div class="gn-edge gn-edge--right nodrag" role="presentation" onpointerdown={(e) => resizeNode(editor, id, 'right', e)}></div>
    {/if}
    <GraphNodeHeader {id} {data} {def} {group_def} {header} {missing} {broken} {collapsed} {node_state} {path}>
        {#if collapsed}
            {#each inputs as s (s.handle)}{@render socket_handle(s, 'in')}{/each}
            {#each outputs as s (s.handle)}{@render socket_handle(s, 'out')}{/each}
        {/if}
    </GraphNodeHeader>

    {#if progress?.fraction !== undefined && progress.fraction !== null}
        <div class="gn-progress" role="progressbar" aria-valuemin={0} aria-valuemax={100}
            aria-valuenow={Math.round(progress.fraction * 100)} data-tooltip={progress.message ? engineText(progress.message, progress.said, t.engine) : undefined}>
            <div class="gn-progress-bar" style="width: {Math.round(progress.fraction * 100)}%"></div>
        </div>
        <!-- A zone's passes, on its Output or the instance it's in
             (docs/graph/zones/inspecting-and-editing.md#events-and-progress). -->
        {#if progress.pass && !collapsed}
            <div class="gn-pass">{engineText(progress.message ?? '', progress.said, t.engine)}</div>
        {/if}
    {/if}

    {#if node_state?.status === 'error' && node_state.message && !collapsed}
        <div class="gn-error" role="alert">{node_state.message}</div>
    {/if}

    {#if !collapsed && def}
        <div class="gn-body">
            <GraphNodeRows {id} {data} {def} {laid} all_inputs={sockets.inputs} node={node_el} {socket_handle} />

            {#if def?.kind === 'group_input' && editor.path.length === 1 && editor.iface.inputs.length}
                <GraphNodeHint onclick={() => editor.showParameters()} />
            {/if}

            <!-- Output previews fold to one line, Blender's Shift+H
                 (docs/editors/node-editor/nodes-and-links.md#output-previews). -->
            {#if has_preview}
                <GraphNodePreview {id} {data} {path} {is_preview} {stream} {reached_rows} {node_state} />
            {/if}
        </div>
        {#if internal.length}
            <GraphNodeWires el={node_el} pairs={internal} key={handle_key} />
        {/if}
    {/if}
</div>

<style>

    /* Dimmed on the body as a whole, its lines beside it, and the header's colour set on the
       header (and a group's stack): muting 1,000 nodes restyled every element in them (QA-154). */
    .gn--muted .gn-body { opacity: 0.55; }

    /* Left out by the last run: a route a switch didn't take. */
    .gn--skipped { opacity: 0.45; }

    /* A live run's slow or side-effect node, waiting for a Run
     * (docs/graph/execution/caching-and-live-runs.md#live-runs). */
    .gn--held { border-style: dashed; border-color: var(--colour-feedback-warning); }

    .gn {
        position:      relative;
        width:         var(--gn-width, var(--ne-node-width));
        min-width:     var(--ne-node-width);
        max-width:     calc(3 * var(--ne-node-width));
        border-radius: var(--ne-node-radius);
        background:    var(--ne-node-bg);
        border:        var(--border-width-sm) solid var(--ne-node-border);
        box-shadow:    var(--shadow-md);
        font-size:     var(--ne-font-size);
        color:         var(--colour-text-primary);
    }

    /* Blender's curve nodes are 240 wide to the usual 140. */
    .gn--wide { width: var(--gn-width, calc(var(--ne-node-width) * 12 / 7)); }

    /* Group nodes carry a name, user count and edit button in the header, and look like a stack
       of nodes (as Blender's do): two layers behind, offset up and to the right. */
    .gn--group {
        width:     var(--gn-width, calc(var(--ne-node-width) + 3rem));
        min-width: calc(var(--ne-node-width) + 3rem);
        max-width: calc(3 * (var(--ne-node-width) + 3rem));
    }

    .gn-edge {
        position: absolute;
        z-index:  var(--z-raised);
        top:      0;
        bottom:   0;
        width:    var(--space-sm);
        cursor:   ew-resize;
    }

    .gn-edge--left  { inset-inline-start:  calc(var(--space-sm) / -2); }
    .gn-edge--right { inset-inline-end: calc(var(--space-sm) / -2); }

    .gn--group::before,
    .gn--group::after {
        content:        '';
        position:       absolute;
        inset:          0;
        z-index:        -1;
        border-radius:  var(--ne-node-radius);
        background:     var(--ne-node-bg);
        border:         var(--border-width-sm) solid color-mix(in srgb, var(--gn-header) 60%, var(--ne-node-border));
        pointer-events: none;
    }

    .gn--group::before { transform: translate(5px, -5px); opacity: 0.9; }
    .gn--group::after  { transform: translate(10px, -10px); opacity: 0.6; }

    .gn--group.gn--collapsed::before { transform: translate(3px, -3px); }
    .gn--group.gn--collapsed::after  { transform: translate(6px, -6px); }

    .gn--selected  { border-color: var(--ne-node-selected); box-shadow: 0 0 0 1px var(--ne-node-selected), var(--shadow-md); }
    .gn--error     { border-color: var(--colour-feedback-error); box-shadow: 0 0 0 1px var(--colour-feedback-error), var(--shadow-md); }

    .gn--running {
        border-color: var(--ne-node-active);
        animation:    gn-pulse 1s var(--ease-in-out) infinite alternate;
    }

    @keyframes gn-pulse {
        from { box-shadow: 0 0 0 1px var(--ne-node-active), var(--shadow-md); }
        to   { box-shadow: 0 0 0 4px color-mix(in srgb, var(--ne-node-active) 40%, transparent), var(--shadow-md); }
    }

    :global(:root[data-motion='reduce']) .gn--running { animation: none; box-shadow: 0 0 0 2px var(--ne-node-active); }

    .gn-error {
        padding:    var(--space-2xs) var(--space-sm);
        background: var(--colour-feedback-error-subtle);
        color:      var(--colour-feedback-error-text);
        word-break: break-word;
    }

    .gn-progress {
        height:     2px;
        background: var(--control-compact-bg);
    }

    .gn-progress-bar {
        height:     100%;
        background: var(--ne-node-active);
        transition: width 0.2s;
    }

    .gn-pass {
        padding:              var(--space-3xs) var(--space-sm) 0;
        font-size:            var(--font-size-xs);
        color:                var(--colour-text-secondary);
        font-variant-numeric: tabular-nums;
    }

    .gn-body {
        display:        flex;
        flex-direction: column;
        padding:        var(--space-2xs) 0 var(--space-xs);
    }

    /* Sockets. :global because Handle renders its own element. */
    .gn :global(.gn-socket) {
        z-index:      calc(var(--z-raised) + 1); /* above the edges that resize the node */
        width:        var(--ne-socket-size);
        height:       var(--ne-socket-size);
        min-width:    0;
        min-height:   0;
        background:   var(--gn-socket);
        border:       1px solid var(--ne-socket-outline);
    }

    .gn :global(.gn-socket--virtual) {
        background: transparent;
        border:     1px dashed var(--colour-text-secondary);
    }

    /* A field's diamond, a little larger to look the size of a circle; one that could be a field
       has a dot in it. Clipped rather than turned, as Svelte Flow places the handle by its
       transform. */
    .gn :global(.gn-socket--field),
    .gn :global(.gn-socket--either) {
        width:         calc(var(--ne-socket-size) * 1.3);
        height:        calc(var(--ne-socket-size) * 1.3);
        border-radius: 0;
        clip-path:     polygon(50% 0, 100% 50%, 50% 100%, 0 50%);
    }

    .gn :global(.gn-socket--either) {
        background: radial-gradient(circle, var(--ne-socket-outline) 0 18%, var(--gn-socket) 24%);
    }

    .gn :global(.gn-socket--multi) {
        height:        calc(var(--gn-slots) * var(--gn-slot));
        border-radius: calc(var(--ne-socket-size) / 2);
    }

    /* A wider target for links dropped on it: a little above, below and to either side of the
       pill counts as on it (the pointer over this is over the handle). */
    .gn :global(.gn-socket--multi::after) {
        content:  '';
        position: absolute;
        inset:    calc(var(--gn-slot) * -0.75) -0.75rem;
    }

    /* Collapsed nodes stack their linked sockets on the header's edges, as in Blender. */
    .gn--collapsed :global(.gn-socket) { top: 50%; }

</style>
