<!-- Each zone's region (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor): a tinted
     shape behind the pair and its body, worked out from the links (`zones.ts`), in its zone's
     colour: the rounded hull around its nodes, as Blender draws it, so a node that isn't in it but
     sits near it isn't taken for part of it. The pair sits across its edge, as in Blender, from the
     Input's middle to the Output's, so what goes into the zone and what comes out of it is outside
     it. A nested zone's is drawn over the one around it, which leaves it a margin. Inside Svelte
     Flow, behind its links and nodes. -->
<script lang="ts">

    import { ViewportPortal } from '@xyflow/svelte';
    import { useEditor } from './context.ts';
    import { hull, zoneColour } from './zones.ts';

    const editor = useEditor();

    /** Around the nodes, and as much again for each zone nested inside, in document units. */
    const PAD = 24;
    const STEP = 16;

    type Region = { zone: string; key: string; points: string; depth: number; colour: string };

    // Each zone's region by its nodes' boxes, margin, depth and colour: a node dragged makes only
    // its zones' again, and the others stay the same objects, so they aren't drawn again.
    let drawn = new Map<string, Region>();

    const regions = $derived.by(() => {
        const zones = editor.zones;
        const members = zones.members();
        if (!members.size) return [];
        const scale = editor.doc.scale;
        const byId = new Map(editor.nodes.map((n) => [n.id, n]));
        const kept = new Map<string, Region>();
        const depth = (z: string) => zones.around.get(z)?.size ?? 0;
        // How many levels of zones are inside each, for its margin.
        const below = new Map<string, number>();
        for (const [z, outer] of zones.around) {
            for (const o of outer) below.set(o, Math.max(below.get(o) ?? 0, depth(z) - depth(o)));
        }
        const out: Region[] = [];
        for (const [zone, ids] of members) {
            const input = byId.get(zones.inputs.get(zone)!);
            if (!input) continue;
            const boxes = [];
            for (const id of ids) {
                const n = byId.get(id);
                if (!n?.measured?.width) continue;
                const w = n.measured.width;
                // The zone's own pair counts by its inner half: the Input's right, the Output's left.
                const half = id === input.id || id === zone;
                const x = id === input.id ? n.position.x + w / 2 : n.position.x;
                boxes.push({ x, y: n.position.y, w: half ? w / 2 : w, h: n.measured.height ?? 0 });
            }
            const pad = (PAD + STEP * (below.get(zone) ?? 0)) * scale;
            const colour = zoneColour(input.data.type);
            const key = `${pad} ${depth(zone)} ${colour} ${boxes.map((b) => `${b.x},${b.y},${b.w},${b.h}`).join(' ')}`;
            let region = drawn.get(zone);
            if (region?.key !== key) {
                const points = hull(boxes, pad).map((p) => `${p.x},${p.y}`).join(' ');
                region = { zone, key, points, depth: depth(zone), colour };
            }
            kept.set(zone, region);
            if (region.points) out.push(region);
        }
        drawn = kept;
        return out.sort((a, b) => a.depth - b.depth);
    });

</script>

{#if regions.length}
    <ViewportPortal target="back">
        <svg class="zr-layer" aria-hidden="true">
            {#each regions as r (r.zone)}
                <polygon class="zr" data-zone={r.zone} points={r.points} style="--zr: {r.colour}" />
            {/each}
        </svg>
    </ViewportPortal>
{/if}

<style>

    .zr-layer {
        position:       absolute;
        top:            0;
        inset-inline-start:           0;
        width:          1px;
        height:         1px;
        overflow:       visible;
        pointer-events: none;
    }

    .zr {
        fill:         color-mix(in srgb, var(--zr) 16%, transparent);
        stroke:       color-mix(in srgb, var(--zr) 45%, transparent);
        stroke-width: 1;
    }

</style>
