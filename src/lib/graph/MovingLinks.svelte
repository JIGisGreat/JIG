<!-- The links of the nodes a drag or G is moving (`editor.moving`), drawn here rather than by
     Svelte Flow while the move lasts: Svelte Flow makes each link it draws again at every step,
     with some 30 values set on it, and the link's two paths take the page's style again, which
     for 1,800 links was most of each step (H188). Here every link that looks the same is one path
     of many pieces, made again at each step from its nodes' places and where its sockets sit on
     them, which a move doesn't change; one that blends two colours has a path and a gradient of
     its own. They look as `SocketEdge.svelte` draws them (`link-look.ts`), in the layers Svelte
     Flow would put them in: a selected node's links over the nodes that aren't. -->
<script module lang="ts">

    let made = 0;

</script>

<script lang="ts">

    import { useSvelteFlow, ViewportPortal, type InternalNode, type Position } from '@xyflow/svelte';
    import { ConnectionMode, getEdgePosition } from '@xyflow/system';
    import { useEditor, useWorkflow } from './context.ts';
    import type { GraphEdge } from './convert.svelte.ts';
    import { linkBlend, linkColour, linkInvalid, linkSkipped, slotOffset } from './link-look.ts';
    import { noodlePath } from './noodle.ts';

    const editor = useEditor();
    const run = useWorkflow().run;
    const flow = useSvelteFlow();
    const prefix = `ml-${made++}-`;

    /** Svelte Flow's raise of a selected node and a selected link (`SELECTED_NODE_Z`). */
    const RAISED = 1000;

    /** Where a link's ends sit on its nodes, from their top left corners. */
    type Ends = { sx: number; sy: number; tx: number; ty: number; sp: Position; tp: Position };

    /** A node where it is when the move started, for its sockets' places on it. */
    const atOrigin = (n: InternalNode): InternalNode => ({ ...n, internals: { ...n.internals, positionAbsolute: { x: 0, y: 0 } } });

    function endsOf(e: GraphEdge): Ends | null {
        const s = flow.getInternalNode(e.source);
        const t = flow.getInternalNode(e.target);
        if (!s || !t) return null;
        const p = getEdgePosition({
            id: e.id, sourceNode: atOrigin(s), targetNode: atOrigin(t),
            sourceHandle: e.sourceHandle ?? null, targetHandle: e.targetHandle ?? null,
            connectionMode: ConnectionMode.Strict
        });
        return p && { sx: p.sourceX, sy: p.sourceY, tx: p.targetX, ty: p.targetY, sp: p.sourcePosition, tp: p.targetPosition };
    }

    // The moving links and how each looks, made once a move starts: none of it depends on where
    // the nodes are.
    const links = $derived(
        editor.moving
            ? editor.edges.filter((e) => editor.movesWith(e)).flatMap((e) => {
                const ends = endsOf(e);
                if (!ends) return [];
                const from = editor.nodeData(e.source);
                const to = editor.nodeData(e.target);
                const out = editor.socketOf(from && { id: e.source, data: from }, e.sourceHandle);
                const into = editor.socketOf(to && { id: e.target, data: to }, e.targetHandle);
                const cls = [
                    e.selected && 'se--selected',
                    linkSkipped(run, editor.prefix, e.source, e.target, e.sourceHandle) && 'se--skipped',
                    linkInvalid(editor, e.id, e.source, e.target) && 'se--invalid'
                ].filter(Boolean).join(' ');
                return [{
                    e, ends, cls,
                    slot: slotOffset(editor, e.id, e.target, e.targetHandle, to, into),
                    colour: linkColour(out?.type),
                    blend: linkBlend(out?.type, into?.type)
                }];
            })
            : []
    );

    type Blended = { id: string; d: string; cls: string; colour: string; blend: string; x1: number; y1: number; x2: number; y2: number };
    type Layer = { z: number; groups: { key: string; d: string; cls: string; colour: string; selected: boolean }[]; blended: Blended[] };

    // At each step: each link's path from its nodes' places, gathered by layer and look.
    const layers = $derived.by(() => {
        const by = new Map<number, { groups: Map<string, { d: string[]; cls: string; colour: string; selected: boolean }>; blended: Blended[] }>();
        for (const { e, ends, cls, slot, colour, blend } of links) {
            const s = editor.node(e.source);
            const t = editor.node(e.target);
            if (!s || !t) continue;
            const raise = (n: typeof s) => (n.selected ? (n.zIndex ?? 0) + RAISED : 0);
            const z = (e.selected ? RAISED : 0) + (e.zIndex ?? 0) + Math.max(raise(s), raise(t));
            const x1 = s.position.x + ends.sx;
            const y1 = s.position.y + ends.sy;
            const x2 = t.position.x + ends.tx;
            const y2 = t.position.y + ends.ty + slot;
            const d = noodlePath({ sourceX: x1, sourceY: y1, sourcePosition: ends.sp, targetX: x2, targetY: y2, targetPosition: ends.tp });
            let layer = by.get(z);
            if (!layer) by.set(z, (layer = { groups: new Map(), blended: [] }));
            if (blend) {
                layer.blended.push({ id: e.id, d, cls, colour, blend, x1, y1, x2, y2 });
                continue;
            }
            const key = `${colour} ${cls}`;
            const group = layer.groups.get(key);
            if (group) group.d.push(d);
            else layer.groups.set(key, { d: [d], cls, colour, selected: !!e.selected });
        }
        return [...by].map(([z, l]): Layer => ({
            z,
            groups: [...l.groups].map(([key, g]) => ({ key, d: g.d.join(' '), cls: g.cls, colour: g.colour, selected: g.selected })),
            blended: l.blended
        }));
    });

</script>

{#if layers.length}
    <ViewportPortal target="back">
        {#each layers as layer (layer.z)}
            <svg class="ml" style:z-index={layer.z}>
                {#each layer.groups as g (g.key)}
                    <g class="svelte-flow__edge ml__links" class:selected={g.selected}>
                        <path d={g.d} class="svelte-flow__edge-path se {g.cls}" fill="none" style="--se-colour: {g.colour}" />
                    </g>
                {/each}
                {#each layer.blended as b (b.id)}
                    <defs>
                        <linearGradient id="{prefix}{b.id}" gradientUnits="userSpaceOnUse" x1={b.x1} y1={b.y1} x2={b.x2} y2={b.y2}>
                            <stop offset="0" stop-color={b.colour} />
                            <stop offset="1" stop-color={b.blend} />
                        </linearGradient>
                    </defs>
                    <g class="svelte-flow__edge ml__links" class:selected={b.cls.includes('se--selected')}>
                        <path d={b.d} class="svelte-flow__edge-path se {b.cls}" fill="none" style="--se-colour: url(#{prefix}{b.id})" />
                    </g>
                {/each}
            </svg>
        {/each}
    </ViewportPortal>
{/if}

<style>

    /* As Svelte Flow's links' own: at the canvas's origin, drawn past their box, never pressed. */
    .ml {
        position:       absolute;
        overflow:       visible;
        pointer-events: none;
    }

    .ml__links { pointer-events: none; }

</style>
