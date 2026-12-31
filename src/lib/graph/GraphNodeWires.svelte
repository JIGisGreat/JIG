<!-- A muted node's red lines from each input passed through to the output it feeds
     (docs/graph/model.md#node-display), measured from the drawn sockets so they follow the layout.
     GraphNode draws it only while the node is muted. -->
<script lang="ts">

    import { readInFrame } from './frame-reads.ts';
    import type { ResolvedSocket } from './types.ts';

    interface Props {
        /** The node's element. */
        el:    HTMLElement | undefined;
        pairs: [ResolvedSocket, ResolvedSocket][];
        /** Changes whenever the node's drawn sockets do. */
        key:   string;
    }

    let { el, pairs, key }: Props = $props();

    let wires = $state<string[]>([]);

    $effect(() => {
        void key;
        const node = el;
        const passed = pairs;
        if (!passed.length || !node) {
            wires = [];
            return;
        }
        // Read with every other muted node's sockets, then drawn, so muting many lays the page
        // out once (H189).
        return readInFrame(
            () => {
                const box = node.getBoundingClientRect();
                const scale = box.width / node.offsetWidth || 1;
                const y = (handle: string) => {
                    const h = node.querySelector(`[data-handleid="${CSS.escape(handle)}"]`);
                    if (!h) return null;
                    const r = h.getBoundingClientRect();
                    return (r.top + r.height / 2 - box.top) / scale;
                };
                const w = node.offsetWidth;
                return passed.flatMap(([i, o]) => {
                    const a = y(i.handle);
                    const b = y(o.handle);
                    return a === null || b === null ? [] : [`M 0 ${a} C ${w / 2} ${a}, ${w / 2} ${b}, ${w} ${b}`];
                });
            },
            (drawn) => {
                if (drawn.length !== wires.length || drawn.some((d, i) => d !== wires[i])) wires = drawn;
            }
        );
    });

</script>

{#if wires.length}
    <svg class="gn-wires" aria-hidden="true">
        {#each wires as d, i (i)}<path {d} />{/each}
    </svg>
{/if}

<style>

    .gn-wires {
        position:       absolute;
        inset:          0;
        width:          100%;
        height:         100%;
        overflow:       visible;
        pointer-events: none;
    }

    .gn-wires path {
        fill:         none;
        stroke:       var(--colour-feedback-error);
        stroke-width: 2;
    }

</style>
