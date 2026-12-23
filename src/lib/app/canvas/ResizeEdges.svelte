<!-- The edges and corners a window or a note on a canvas is resized by
     (docs/editors/window/canvases.md): just outside it, so a window's areas keep their
     corners, and the same size on screen at any zoom (the parent's `--k`, one over the zoom). -->
<script lang="ts" module>

    /** The edges and corners, as the compass has them. */
    export type Edge = 'n' | 's' | 'e' | 'w' | 'ne' | 'nw' | 'se' | 'sw';

    export const EDGES: Edge[] = ['n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw'];

</script>

<script lang="ts">

    interface Props {
        onedge: (e: PointerEvent, edge: Edge) => void;
        /** Which are offered: every one unless given (a text's height is its words'). */
        edges?: Edge[];
    }

    let { onedge, edges = EDGES }: Props = $props();

</script>

{#each edges as edge (edge)}
    <div class="re re--{edge}" data-canvas-chrome role="presentation" onpointerdown={(e) => onedge(e, edge)}></div>
{/each}

<style>

    .re {
        --edge:   calc(0.375rem * var(--k));
        --corner: calc(0.75rem * var(--k));
        position: absolute;
    }

    .re--n, .re--s { inset-inline: 0; block-size: var(--edge); cursor: ns-resize; }
    .re--e, .re--w { inset-block: 0; inline-size: var(--edge); cursor: ew-resize; }
    .re--n  { inset-block-start: calc(-1 * var(--edge)); }
    .re--s  { inset-block-end: calc(-1 * var(--edge)); }
    .re--e  { inset-inline-end: calc(-1 * var(--edge)); }
    .re--w  { inset-inline-start: calc(-1 * var(--edge)); }

    .re--ne, .re--nw, .re--se, .re--sw { inline-size: var(--corner); block-size: var(--corner); }
    .re--ne { inset-block-start: calc(-1 * var(--edge)); inset-inline-end: calc(-1 * var(--edge)); cursor: nesw-resize; }
    .re--sw { inset-block-end: calc(-1 * var(--edge)); inset-inline-start: calc(-1 * var(--edge)); cursor: nesw-resize; }
    .re--nw { inset-block-start: calc(-1 * var(--edge)); inset-inline-start: calc(-1 * var(--edge)); cursor: nwse-resize; }
    .re--se { inset-block-end: calc(-1 * var(--edge)); inset-inline-end: calc(-1 * var(--edge)); cursor: nwse-resize; }

</style>
