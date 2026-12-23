<!-- Edit mode's Wiring view (docs/editors/dashboard/wiring.md#the-wiring-view): the shown
     dashboard's placements as nodes and its wires as links, in Svelte Flow as the node editor has
     them. A link drawn from an output to an input binds it, from an event to an action or an input
     adds what the event does; the dashboard's parameters are a node of their own, left of the rest,
     as a Group Input. Ctrl+right-drag cuts links, as Blender's knife. Each is an undo step, through
     Update Dashboard, which refuses a wire that loops. Clicking a node selects its placement, so
     the Widget tab shows it; its right-click is the grid's. Nodes moved are kept in the area's
     state, the rest laid out from what feeds what as the view opens, and all of them again by
     View › Arrange. Logic nodes are nodes too,
     wired by values only; their right-click and X remove them. -->
<script lang="ts">

    import { tick, untrack } from 'svelte';
    import { Controls, SvelteFlow, useSvelteFlow, useUpdateNodeInternals, type Connection, type Edge, type Node } from '@xyflow/svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { appearance } from '#lib/app/appearance.svelte.ts';
    import { canvasZoom, counterScale } from '#lib/app/canvas/zoom.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import NoodleLine from '#lib/graph/NoodleLine.svelte';
    import { canConvert, socketType } from '#lib/graph/registry.svelte.ts';
    import { linksCrossed } from '#lib/graph/canvas/strokes.svelte.ts';
    import type { Point } from '#lib/graph/canvas/placing.ts';
    import { placementItems } from './dashboard-menus.ts';
    import type { DashboardView } from './dashboard-view.svelte.ts';
    import { strip, updateDashboard, type DashboardInfo } from './dashboards.svelte.ts';
    import { logicSockets, socketsOf, type PlacementSockets } from './placement-sockets.ts';
    import { columns, connect, cut, PARAMS, socketOfHandle, wireLinks, type Wired } from './wire-links.ts';
    import { removeLogic } from './logic-edits.ts';
    import WireEdge from './WireEdge.svelte';
    import WiringNode from './WiringNode.svelte';

    interface Props {
        dv:        DashboardView;
        dashboard: DashboardInfo;
    }

    let { dv, dashboard }: Props = $props();

    const flow = useSvelteFlow();
    const updateInternals = useUpdateNodeInternals();
    // svelte-ignore state_referenced_locally
    const space = dv.space;

    // In a canvas window, drawn at the window's zoom, as the node editor is (app/canvas/zoom.svelte.ts).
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

    const node_types = { placement: WiringNode };
    const edge_types = { wire: WireEdge };

    const params = $derived(dashboard.parameters ?? []);
    const logic = $derived(dashboard.logic ?? []);
    const sockets = $derived.by(() => {
        const out = new Map(dashboard.placements.map((p) => [p.id, socketsOf(dashboard.id, p)]));
        for (const n of logic) out.set(n.id, logicSockets(n));
        if (params.length) {
            const outputs = params.map((q) => ({ id: q.id, name: q.name, type: q.type, description: q.description }));
            out.set(PARAMS, { inputs: [], outputs, events: [], actions: [] });
        }
        return out;
    });
    const links = $derived(wireLinks(dashboard.placements, params.map((q) => q.id), logic));
    /** The wires as Update Dashboard takes them, each list whole. */
    const wired = (): Wired => ({ placements: dashboard.placements.map(strip), logic: JSON.parse(JSON.stringify(logic)) });
    const moved = $derived(space.wiring[dashboard.id] ?? {});

    /** The first layout: a column for each step along the wires, what gives left of what takes,
        each column's nodes in the grid's order. */
    const laid = $derived.by(() => {
        const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
        const col = columns([...dashboard.placements, ...logic], links);
        const tops = new Map<number, number>();
        const at = new Map<string, Point>();
        const order = [...[...dashboard.placements].sort((a, b) => a.y - b.y || a.x - b.x), ...logic];
        for (const p of order) {
            const c = col.get(p.id) ?? 0;
            const s = sockets.get(p.id);
            const rows = s ? Math.max(1, s.inputs.length + s.outputs.length + s.events.length + s.actions.length) : 1;
            const y = tops.get(c) ?? 0;
            at.set(p.id, { x: c * 18 * rem, y });
            tops.set(c, y + (2 + rows * 1.5 + 2) * rem);
        }
        at.set(PARAMS, { x: -18 * rem, y: 0 });
        return at;
    });

    let nodes = $state.raw<Node[]>([]);
    let edges = $state.raw<Edge[]>([]);

    // A logic node whose inputs change with a menu (Compare's Data Type) has its handles measured
    // again, together, once drawn: Svelte Flow measures only a node that's new.
    let handles = new Map<string, string>();
    $effect(() => {
        const s = sockets;
        untrack(() => {
            const now = new Map(logic.map((n) => [n.id, (s.get(n.id)?.inputs ?? []).map((x) => x.id).join(' ')]));
            const changed = [...now].filter(([id, h]) => handles.has(id) && handles.get(id) !== h).map(([id]) => id);
            handles = now;
            if (changed.length) void tick().then(() => updateInternals(changed));
        });
    });

    // Made again when the placements, the selection or where they're kept change; a node already
    // drawn keeps where it is and what Svelte Flow measured, so a wire drawn moves nothing.
    $effect(() => {
        const ps = dashboard.placements;
        const ns = logic;
        const selected = space.selected;
        const where = moved;
        const first = laid;
        const s = sockets;
        untrack(() => {
            const old = new Map(nodes.map((n) => [n.id, n]));
            const at = (id: string) => where[id] ?? old.get(id)?.position ?? first.get(id) ?? { x: 0, y: 0 };
            const given = s.get(PARAMS);
            nodes = [
                ...(given ? [{ ...old.get(PARAMS), id: PARAMS, type: 'placement', position: at(PARAMS), data: { title: t('Parameters'), s: given }, deletable: false }] : []),
                ...ps.map((p) => ({
                    ...old.get(p.id),
                    id: p.id,
                    type: 'placement',
                    position: at(p.id),
                    data: { p, s: s.get(p.id) },
                    selected: selected === p.id,
                    deletable: false
                })),
                ...ns.map((n) => ({
                    ...old.get(n.id),
                    id: n.id,
                    type: 'placement',
                    position: at(n.id),
                    data: { n, s: s.get(n.id), d: dashboard },
                    selected: selected === n.id,
                    deletable: false
                }))
            ];
        });
    });

    $effect(() => {
        const ls = links;
        const s = sockets;
        untrack(() => {
            edges = ls.map((l) => {
                const out = l.kind === 'value' ? s.get(l.source)?.outputs.find((o) => `out:${o.id}` === l.sourceHandle) : undefined;
                return { ...l, type: 'wire', deletable: false, selectable: false, data: { kind: l.kind, colour: out ? socketType(out.type).colour : undefined } };
            });
        });
    });

    // ── Drawing a link ───────────────────────────────────────────────────────

    const socket = (list: PlacementSockets | undefined, kind: 'outputs' | 'inputs', handle: string | null | undefined) =>
        list?.[kind].find((x) => x.id === socketOfHandle(handle).id);

    function valid(c: Connection | Edge): boolean {
        const f = socketOfHandle(c.sourceHandle).kind;
        const to = socketOfHandle(c.targetHandle).kind;
        if (f === 'ev') return (to === 'do' || to === 'in') && dashboard.placements.some((p) => p.id === c.target);
        if (f !== 'out' || to !== 'in' || c.source === c.target) return false;
        const o = socket(sockets.get(c.source), 'outputs', c.sourceHandle);
        const i = socket(sockets.get(c.target), 'inputs', c.targetHandle);
        return !!o && !!i && canConvert(o.type, i.type);
    }

    function wire(c: Connection): null {
        const f = socketOfHandle(c.sourceHandle).kind;
        const i = socket(sockets.get(c.target), 'inputs', c.targetHandle);
        const value = i ? (i.default ?? socketType(i.type).default) : undefined;
        const next = connect(wired(), { placement: c.source, handle: c.sourceHandle ?? '' }, { placement: c.target, handle: c.targetHandle ?? '' }, value);
        if (next) void updateDashboard(dashboard, changed(next), f === 'out' ? t('Wire Input') : t('Add Action'));
        // The link is drawn from the wires once they're saved.
        return null;
    }

    /** What Update Dashboard is sent: the logic nodes only when there are any, so a dashboard
        without them is changed as before. */
    const changed = (w: Wired) => (logic.length ? { ...w } : { placements: w.placements });

    // ── Cutting ──────────────────────────────────────────────────────────────

    let root: HTMLDivElement | undefined = $state();
    let line = $state<Point[] | null>(null);

    function down(e: PointerEvent) {
        if (e.button !== 2 || !(e.ctrlKey || e.metaKey)) return;
        line = [{ x: e.clientX, y: e.clientY }];
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        e.preventDefault();
        e.stopPropagation();
    }

    function up(e: PointerEvent) {
        if (!line || !root) return;
        const drawn = line;
        line = null;
        (e.currentTarget as HTMLElement).releasePointerCapture(e.pointerId);
        if (drawn.length < 2) return;
        const hits = linksCrossed(root, drawn, (p) => flow.flowToScreenPosition(p)).map((h) => h.edge);
        if (hits.length) void updateDashboard(dashboard, changed(cut(wired(), hits)), t('Cut Wires'));
    }

    // ── Nodes ────────────────────────────────────────────────────────────────

    function keep(dragged: Node[]) {
        const here = { ...moved };
        for (const n of dragged) here[n.id] = { x: Math.round(n.position.x), y: Math.round(n.position.y) };
        space.wiring = { ...space.wiring, [dashboard.id]: here };
    }

    function menu(id: string, e: MouseEvent) {
        const p = dashboard.placements.find((x) => x.id === id);
        const remove = { id: 'remove', label: t('Remove'), icon: 'lucide:trash-2', keys: t('X', null, 'key'), onclick: () => void removeLogic(dashboard, id) };
        if (!p && !logic.some((n) => n.id === id)) return;
        e.preventDefault();
        space.selected = id;
        openContextMenu(e.clientX, e.clientY, p ? placementItems(dv, p) : [remove]);
    }

    // View › Arrange: the places kept are forgotten and every node goes where the first layout puts
    // it, as when the view opens (view state, so not an undo step).
    $effect(() => {
        dv.arrangeWiring = () => {
            const kept = { ...space.wiring };
            delete kept[dashboard.id];
            space.wiring = kept;
            nodes = nodes.map((n) => ({ ...n, position: laid.get(n.id) ?? n.position }));
            void tick().then(() => flow.fitView({ maxZoom: 1 }));
        };
        return () => (dv.arrangeWiring = null);
    });

    // Where Add puts a logic node: the middle of the view, or right of the nodes there.
    $effect(() => {
        dv.wiringCentre = () => {
            const r = root?.getBoundingClientRect();
            if (!r) return { x: 0, y: 0 };
            const at = flow.screenToFlowPosition({ x: r.left + r.width / 2, y: r.top + r.height / 3 });
            const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
            const [w, h] = [13 * rem, 8 * rem];
            const hits = (n: Node) => {
                const nw = n.measured?.width ?? w;
                const nh = n.measured?.height ?? h;
                return at.x < n.position.x + nw + rem && n.position.x < at.x + w + rem && at.y < n.position.y + nh + rem && n.position.y < at.y + h + rem;
            };
            for (let hit = nodes.find(hits); hit; hit = nodes.find(hits)) at.x = hit.position.x + (hit.measured?.width ?? w) + 2 * rem;
            return at;
        };
        return () => (dv.wiringCentre = null);
    });

</script>

<div
    class="wc"
    dir="ltr"
    style={counterScale(zoom.settled)}
    bind:this={root}
    role="presentation"
    onpointerdowncapture={down}
    onpointermove={(e) => { if (line) line = [...line, { x: e.clientX, y: e.clientY }]; }}
    onpointerup={up}
    oncontextmenu={(e) => { if (e.ctrlKey || e.metaKey) e.preventDefault(); }}
>
    <SvelteFlow
        bind:nodes
        bind:edges
        nodeTypes={node_types}
        edgeTypes={edge_types}
        connectionLineComponent={NoodleLine}
        isValidConnection={valid}
        onbeforeconnect={wire}
        onnodeclick={({ node }) => { space.selected = node.id === PARAMS ? null : node.id; }}
        onpaneclick={() => (space.selected = null)}
        onnodedragstop={({ nodes: dragged }) => keep(dragged)}
        onnodecontextmenu={({ node, event }) => menu(node.id, event)}
        deleteKey={[]}
        connectionRadius={32}
        panOnDrag={[1]}
        selectionOnDrag
        colorMode={appearance.theme}
        minZoom={0.1 * zoom.settled}
        maxZoom={3 * zoom.settled}
        fitView
        fitViewOptions={{ maxZoom: 1 }}
    >
        <Controls showLock={false} />
    </SvelteFlow>

    {#if line}
        <svg class="wc-cut" aria-hidden="true">
            <polyline points={line.map((p) => `${p.x},${p.y}`).join(' ')} />
        </svg>
    {/if}
</div>

<style>

    .wc {
        position: absolute;
        inset:    0;
    }

    .wc > :global(.svelte-flow) {
        position: absolute;
        inset:    0;
    }

    .wc-cut {
        position:       fixed;
        inset:          0;
        width:          100%;
        height:         100%;
        z-index:        var(--z-overlay);
        pointer-events: none;
    }

    .wc-cut polyline {
        fill:             none;
        stroke:           var(--colour-text-primary);
        stroke-width:     1.5;
        stroke-dasharray: 4 4;
    }

</style>
