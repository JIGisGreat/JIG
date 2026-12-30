<!-- The node editor's canvas and its shortcuts. Shortcuts follow Blender
     (docs/editors/node-editor/keymap.md) and go to the area under the pointer:
     Shift+A add · Alt+Q the Quick Menu, its node types placed here · X / Delete delete · A / Alt+A / Ctrl+I select all / none / invert ·
     H collapse · Ctrl+H hide unused sockets · Home frame all ·
     Ctrl+right-drag cut links · drag a link off an input to move or remove it ·
     drag on empty space to box-select · middle mouse to pan · Shift+click to extend selection.
     Ctrl+G make group · Ctrl+Alt+G ungroup · Tab enter/exit group · Ctrl+Tab exit group ·
     M mute · Shift+right-drag add reroutes · Ctrl+J frame · Alt+P remove from frame ·
     Ctrl+Shift+click view a node's output · T toolbar · N sidebar.
     Ctrl+C / Ctrl+V copy and paste · Shift+D duplicate and grab · Ctrl+X delete with reconnect ·
     G grab · F2 rename · Shift+S swap · Shift+Tab snap to the grid · right-click a node for its menu.
     Dropping a node on a link inserts it; dropping nodes on others pushes those aside; dropping
     a new link in empty space searches for a node to link it to.
     Plus Ctrl+S save · Ctrl+Enter run · Ctrl+Shift+Enter run fresh · Esc cancel.
     Blender's Annotate tool (./canvas/annotate.ts): D and drag draws over the nodes, Alt+D a line,
     Shift+Alt+D a polygon, D and right-drag erases; the tools are at the top of the toolbar.
     Inside a linked group (docs/graph/groups.md#linked-workflows) nothing can be changed: only
     selecting, viewing and entering or leaving groups work. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { Controls, MiniMap, SvelteFlow, useSvelteFlow, ViewportPortal, type OnConnectEnd, type Viewport } from '@xyflow/svelte';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { onSave } from '#lib/app/saving.svelte.ts';
    import { useEditor, useWorkflow } from './context.ts';
    import { NODE_DRAG_TYPE } from './editor.svelte.ts';
    import { MOVING_HANDLE } from './editor/layout.svelte.ts';
    import { registry } from './registry.svelte.ts';
    import GraphNode from './GraphNode.svelte';
    import RerouteNode from './RerouteNode.svelte';
    import FrameNode from './FrameNode.svelte';
    import HandleRefresh from './HandleRefresh.svelte';
    import ZoneRegions from './ZoneRegions.svelte';
    import MovingLinks from './MovingLinks.svelte';
    import NoodleLine from './NoodleLine.svelte';
    import SocketEdge from './SocketEdge.svelte';
    import AddMenu from './AddMenu.svelte';
    import { quickMenu, quickResolver } from '#lib/app/quick-menu.svelte.ts';
    import { nodeEntry } from './quick-add.ts';
    import CanvasNotes from './CanvasNotes.svelte';
    import GridBackground from './GridBackground.svelte';
    import PopupMenu from '#lib/components/PopupMenu.svelte';
    import { appearance } from '#lib/app/appearance.svelte.ts';
    import { interfacePrefs, viewFor } from '#lib/app/interface.svelte.ts';
    import { nodeSpace } from './NodeEditor.svelte';
    import { canvasActions } from './canvas/actions.ts';
    import { Dragging, type Canvas, type Point } from './canvas/placing.ts';
    import { Grab } from './canvas/grab.svelte.ts';
    import { Stroke } from './canvas/strokes.svelte.ts';
    import { Views } from './canvas/views.svelte.ts';
    import { canvasKeys, globalKeys } from './canvas/keys.ts';
    import { nodeContext, paneContext, selectionContext } from './canvas/node-menu.ts';
    import { addLinked, linkMenu, type LinkMenu } from './canvas/link-drag.ts';
    import { ariaLabels } from './canvas/aria.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { canvasZoom, counterScale } from '#lib/app/canvas/zoom.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import { sayInStatus } from '#lib/app/status-note.svelte.ts';
    import { playInteraction } from '#lib/app/sounds/player.ts';
    import StrokesLayer from '#lib/app/annotate/StrokesLayer.svelte';
    import { drawable, nodeAnnotating } from './canvas/annotate.ts';

    interface Props {
        area:  AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = nodeSpace(area);

    const wf = useWorkflow();
    const editor = useEditor();
    const flow = useSvelteFlow();

    // In a canvas window, the editor draws at the window's zoom rather than under its scale, so
    // Svelte Flow's pointer maths hold (app/canvas/zoom.svelte.ts): its zoom includes the
    // window's, and a change of that keeps the graph where it was on screen.
    const zoom = canvasZoom();
    let drawn_at = untrack(() => zoom.settled);
    $effect(() => {
        const s = zoom.settled;
        untrack(() => {
            if (s === drawn_at) return;
            const k = s / drawn_at;
            drawn_at = s;
            const vp = flow.getViewport();
            void flow.setViewport({ x: vp.x * k, y: vp.y * k, zoom: vp.zoom * k });
        });
    });

    const node_types = { jig: GraphNode, reroute: RerouteNode, frame: FrameNode };

    /** The background grid's spacing, which snapping (Shift+Tab) follows: 24 in the document,
        drawn at the Resolution Scale as the nodes are. */
    const grid = $derived(24 * interfacePrefs.ui_scale);
    const edge_types = { socket: SocketEdge };
    const aria = $derived(ariaLabels());
    // A link names itself, by its nodes' names (`SocketEdge.svelte`): Svelte Flow names none when
    // its label is null, which its type leaves out.
    const edge_defaults = { type: 'socket', ariaLabel: null as unknown as string };

    /** Svelte Flow's warnings, as it gives them while developing, but for a moving link's
        stand-in, whose socket isn't there on purpose (`editor.flowEdges`). */
    const flow_error = (id: string, message: string) => {
        if (id === '008' && message.includes(`"${MOVING_HANDLE}"`)) return;
        if (import.meta.env.DEV) console.warn(`[Svelte Flow]: ${message}`);
    };

    let root: HTMLDivElement | undefined = $state();
    let pointer: Point = { x: 0, y: 0 };
    let menu = $state<{ x: number; y: number; owner?: HTMLElement } | null>(null);

    /** What the canvas's modules (`canvas/`) act on. */
    const canvas: Canvas = {
        get area() { return area; },
        space,
        wf,
        editor,
        flow,
        root: () => root,
        pointer: () => pointer,
        scale: () => zoom.settled
    };
    const dragging = new Dragging(canvas);
    const grab = new Grab(canvas, dragging, () => grid);
    const stroke = new Stroke(canvas);
    // What its keys, its menus and the header do (`canvas/actions.ts`).
    // The header's button closes the menu it opened, as a menu button does.
    const acts = canvasActions(canvas, grab, (at, owner) => (menu = owner && menu?.owner === owner ? null : { ...at, owner }));
    const views = new Views(canvas, acts.frameAll);
    // The Quick Menu's node types, placed where its pie opened
    // (docs/editors/node-editor/editing.md#quick-menu).
    $effect(() => quickResolver(area.id, (w, at) => nodeEntry(editor, w, at, (type, p) => acts.add(type, p))));
    /** Blender's Annotate tool here; the toolbar shows its tools (`NodeEditorBody.svelte`). */
    export const annotating = nodeAnnotating(canvas);
    // A stroke being drawn ends where it is when the canvas shows another group.
    $effect(() => {
        void editor.groupId;
        untrack(() => annotating.stop());
    });

    /** A key for the Annotate tool: D held over the canvas (not Shift+D, Duplicate), or a polygon's
        Enter or Esc. */
    function annotateKey(e: KeyboardEvent): boolean {
        if (typing(e)) return false;
        return annotating.keydown(e, hovered && !editor.readonly && !(e.shiftKey && !e.altKey));
    }

    /** Shortcuts go to the area under the pointer (`canvas/keys.ts`). */
    const hovered = $derived(layout.hovered === area.id);

    // Frames fit around their nodes after every change (a no-op when they already do).
    $effect(() => {
        void editor.nodes;
        editor.fitFrames();
    });

    // ── What the header and toolbar call ─────────────────────────────────────

    export const { add, copy, paste, duplicate, deleteSelected, rename, startGrab, openSwapMenu, openAddMenu, frameAll, frameSelected, goToFrame } = acts;

    // Ctrl+S is the window's (saving.svelte.ts): here, or from an area with nothing to save.
    $effect(() => onSave(area.id, () => registry.status === 'ready' && wf.save()));

    function node_click({ node, event }: { node: { id: string }; event: MouseEvent | TouchEvent }) {
        // Clicked without a drag, a node that was one of several selected becomes the only one;
        // but not a click on one of its widgets, which only uses the widget (QA-59).
        const plain = !('button' in event) || !(event.shiftKey || event.ctrlKey || event.metaKey);
        const widget = event.target instanceof Element && event.target.closest('.nodrag, input, textarea, select, button, [contenteditable]');
        if (plain && !widget && editor.nodes.length > 1 && editor.nodes.filter((n) => n.selected).length > 1) editor.selectOnly(node.id);
        if (!('button' in event) || !event.shiftKey || !(event.ctrlKey || event.metaKey) || editor.readonly) return;
        void acts.view(node.id);
    }

    // ── Dropping nodes from the toolbar ──────────────────────────────────────

    function dragover(e: DragEvent) {
        if (e.dataTransfer?.types.includes(NODE_DRAG_TYPE)) {
            e.preventDefault();
            e.dataTransfer.dropEffect = 'copy';
        }
    }

    function drop(e: DragEvent) {
        const type = e.dataTransfer?.getData(NODE_DRAG_TYPE);
        if (!type) return;
        e.preventDefault();
        add(type, { x: e.clientX, y: e.clientY }, true);
        playInteraction('drag', 'drop');
    }

    let link_menu = $state<LinkMenu | null>(null);
    const connect_end: OnConnectEnd = (event, state) => {
        // A link let go on a socket snaps to it (docs/editors/window/tray.md#sounds).
        if (state.isValid && state.toHandle) playInteraction('snap', 'snap');
        // Let go on a socket it doesn't fit: the status bar says why (docs/editors/node-editor/nodes-and-links.md#links).
        const { fromNode, fromHandle, toNode, toHandle } = state;
        if (toHandle && !state.isValid && fromNode && fromHandle?.id && toNode && toHandle.id) {
            const out = fromHandle.type === 'source';
            const why = editor.refusal({
                source: out ? fromNode.id : toNode.id, sourceHandle: out ? fromHandle.id : toHandle.id,
                target: out ? toNode.id : fromNode.id, targetHandle: out ? toHandle.id : fromHandle.id
            });
            if (why) sayInStatus(why, true);
        }
        const found = linkMenu(canvas, event, state);
        if (found) link_menu = found;
    };
</script>

<svelte:window
    onkeydown={(e) => annotateKey(e) || canvasKeys(canvas, acts, e)}
    onkeyup={(e) => annotating.keyup(e)}
    onblur={() => annotating.blur()}
    onkeydowncapture={(e) => (grab.active ? grab.keys(e) : globalKeys(canvas, e, !!menu || !!quickMenu.open || annotating.polygon))}
    onpointermove={(e) => { pointer = { x: e.clientX, y: e.clientY }; grab.move(); }}
    onpointerdowncapture={(e) => grab.press(e)}
    onmousedowncapture={(e) => { if (grab.active) { e.preventDefault(); e.stopPropagation(); } }}
    onpointerupcapture={(e) => grab.press(e)}
    onmouseupcapture={(e) => grab.press(e)}
    onclickcapture={(e) => grab.press(e)}
    oncontextmenucapture={(e) => grab.press(e)}
/>

<div
    class="editor"
    dir="ltr"
    class:editor--draw={annotating.drawing && !editor.readonly}
    style={counterScale(zoom.settled)}
    bind:this={root}
    role="presentation"
    onpointerdowncapture={(e) => (drawable(canvas, e.target) && annotating.down(e)) || stroke.start(e)}
    onpointermove={(e) => annotating.move(e) || stroke.move(e)}
    onpointerup={(e) => annotating.up(e) || stroke.end(e)}
    oncontextmenucapture={(e) => annotating.contextmenu(e)}
    oncontextmenu={(e) => { if (e.ctrlKey || e.metaKey || e.shiftKey) e.preventDefault(); }}
    ondragover={dragover}
    ondrop={drop}
>
    <SvelteFlow
        bind:nodes={editor.nodes}
        bind:edges={() => editor.flowEdges, (v) => (editor.flowEdges = v)}
        nodeTypes={node_types}
        edgeTypes={edge_types}
        defaultEdgeOptions={edge_defaults}
        ariaLabelConfig={aria}
        connectionLineComponent={NoodleLine}
        isValidConnection={editor.isValidConnection}
        onbeforeconnect={editor.beforeConnect}
        onbeforedelete={async ({ nodes, edges }) => editor.deleting(nodes, edges)}
        onconnectend={connect_end}
        onnodeclick={node_click}
        onnodedragstart={({ nodes }) => dragging.start(nodes)}
        onnodedrag={({ nodes }) => dragging.move(nodes)}
        onnodedragstop={({ nodes }) => dragging.stop(nodes)}
        onnodecontextmenu={({ node, event }) => nodeContext(canvas, acts, node.id, event)}
        onpanecontextmenu={({ event }) => paneContext(canvas, acts, event)}
        onselectioncontextmenu={({ event }) => selectionContext(canvas, acts, event)}
        snapGrid={viewFor(area).snap ? [grid, grid] : undefined}
        connectionRadius={32}
        onmoveend={(_, viewport: Viewport) => views.save(viewport)}
        deleteKey={hovered && !editor.readonly ? ['Delete', 'x', 'X'] : []}
        nodesDraggable={!editor.readonly}
        nodesConnectable={!editor.readonly}
        selectionOnDrag
        panOnDrag={[1]}
        multiSelectionKey="Shift"
        colorMode={appearance.theme}
        minZoom={0.1 * zoom.settled}
        maxZoom={3 * zoom.settled}
        onlyRenderVisibleElements
        onflowerror={flow_error}
    >
        <HandleRefresh />
        <ZoneRegions />
        <MovingLinks />
        {#if viewFor(area).grid}<GridBackground gap={grid} />{/if}
        <Controls showLock={false} />
        {#if viewFor(area).minimap}<MiniMap pannable zoomable ariaLabel={t('Minimap')} />{/if}

        <!-- Over the nodes, as Blender draws them; above a selected node's raised z-index too. -->
        <ViewportPortal target="front" style="position: absolute; z-index: 5000;">
            <StrokesLayer strokes={editor.annotations} drawing={annotating.shown} u={interfacePrefs.ui_scale} />
        </ViewportPortal>

        <CanvasNotes {area} />
    </SvelteFlow>

    {#if grab.active}
        <!-- G's cursor over everything, the pointer's events still the window's for the move: a
             class on the canvas over every element under it restyled all of them as G began and
             ended, 1.5 s with 1,000 nodes (QA-154). The wheel still zooms the canvas under it. -->
        <div class="editor-grab" aria-hidden="true" onwheel={(e) => {
            e.preventDefault(); // Ctrl+wheel and a pinch would zoom the page, not only the canvas
            root?.querySelector('.svelte-flow__pane')?.dispatchEvent(new WheelEvent('wheel', e));
        }}></div>
    {/if}

    {#if stroke.line}
        <svg class="editor-cut" class:editor-cut--reroute={stroke.mode === 'reroute'} aria-hidden="true">
            <polyline points={stroke.line.map((p) => `${p.x},${p.y}`).join(' ')} />
        </svg>
    {/if}

    {#if link_menu}
        {@const lm = link_menu}
        <PopupMenu
            compact
            searchable
            title={lm.title}
            search_placeholder={t('Search nodes…')}
            empty_label={t('No node takes it')}
            x={lm.x}
            y={lm.y}
            items={lm.items}
            onpick={(item) => { const p = lm.picks.get(item.id); if (p) addLinked(canvas, p, lm.from, { x: lm.x, y: lm.y }); }}
            onclose={() => (link_menu = null)}
        />
    {/if}

    {#if menu}
        <AddMenu
            x={menu.x}
            y={menu.y}
            owner={menu.owner}
            onpick={(type) => add(type, menu && !menu.owner ? menu : undefined)}
            onclose={() => (menu = null)}
        />
    {/if}
</div>

<style>

    /* The canvas is pinned absolutely because percentage heights don't resolve reliably
       inside the base layout's nested flex columns. */
    .editor {
        position:   relative;
        flex:       1;
        min-width:  0;
        min-height: 0;
    }

    .editor-grab {
        position: absolute;
        inset:    0;
        z-index:  var(--z-overlay);
        cursor:   move;
    }
    .editor--draw :global(.svelte-flow__pane), .editor--draw :global(.svelte-flow__node) { cursor: crosshair; }

    /* A dragged node keeps its cursor: Svelte Flow's closed hand is inherited by everything in
       the node, so as a drag of 1,000 nodes began and ended every element in them was styled
       again, 0.7 s each time (H188). Blender's cursor doesn't change either. */
    .editor :global(.svelte-flow__node.draggable.dragging) { cursor: grab; }

    .editor > :global(.svelte-flow) {
        position: absolute;
        inset:    0;
    }

    /* Clear of a toolbar or sidebar over the canvas
       (docs/editors/window/toolbar-and-sidebar.md#overlap-and-sides). Here rather than in
       node-editor.css: Svelte Flow's own rule isn't in a layer, so it beats anything that is. */
    .editor :global(.svelte-flow__panel.left)  { left:  var(--region-inset-left, 0px); } /* physical: the canvas is left to right */
    .editor :global(.svelte-flow__panel.right) { right: var(--region-inset-right, 0px); } /* physical: the canvas is left to right */

    .editor-cut {
        position:       fixed;
        inset:          0;
        width:          100%;
        height:         100%;
        z-index:        var(--z-overlay);
        pointer-events: none;
    }

    .editor-cut polyline {
        fill:             none;
        stroke:           var(--colour-text-primary);
        stroke-width:     1.5;
        stroke-dasharray: 4 4;
    }

    .editor-cut--reroute polyline { stroke: var(--colour-primary); stroke-dasharray: 1 4; }

</style>
