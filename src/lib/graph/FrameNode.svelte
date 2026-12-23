<!-- Blender's frame: a labelled box behind nodes (docs/graph/model.md#node-display). One with nodes
     in it fits around them (the editor sizes it); an empty one can be resized by hand. -->
<script lang="ts">

    import { NodeResizer, type NodeProps } from '@xyflow/svelte';
    import type { GraphNode } from './editor.svelte.ts';
    import { useEditor } from './context.ts';
    import { nodeDef } from './registry.svelte.ts';
    import { defaultColour } from './icons.ts';

    const editor = useEditor();

    let { id, data, selected }: NodeProps<GraphNode> = $props();

    const empty = $derived(!editor.nodes.some((n) => n.data.parent === id));

</script>

{#if empty}
    <NodeResizer isVisible={selected} minWidth={80} minHeight={60} />
{/if}

<div
    class="fr"
    class:fr--selected={selected}
    style="--fr: {data.ui.colour ?? defaultColour(nodeDef(data.type))}"
>
    {#if data.ui.label}<div class="fr-label">{data.ui.label}</div>{/if}
</div>

<style>

    .fr {
        width:         100%;
        height:        100%;
        border-radius: var(--ne-node-radius);
        background:    color-mix(in srgb, var(--fr) 14%, transparent);
        border:        var(--border-width-sm) solid color-mix(in srgb, var(--fr) 35%, transparent);
    }

    .fr--selected { border-color: var(--ne-node-selected); }

    .fr-label {
        padding:       var(--space-2xs) var(--space-sm);
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-secondary);
    }

</style>
