<!-- Blender's reroute: a dot on a link, coloured by the type passing through it
     (docs/graph/model.md#special-nodes). Drag its rim, or just outside it, to move it (or G), its
     centre to draw a new link out of it. Links dropped near it go into it. Dimmed when the last
     run skipped what passes through it (docs/graph/execution/running.md#lazy-inputs). -->
<script lang="ts">

    import { Handle, Position, type NodeProps } from '@xyflow/svelte';
    import { REROUTE_SIZE, type GraphNode } from './editor.svelte.ts';
    import { useEditor, useWorkflow } from './context.ts';
    import { inHandle, nodeDef, outHandle, socketType, typeLabel } from './registry.svelte.ts';
    import { tip } from '#lib/i18n/i18n.svelte.ts';

    const editor = useEditor();
    const run = useWorkflow().run;

    let { id, data, selected }: NodeProps<GraphNode> = $props();

    const def  = $derived(nodeDef(data.type));
    const type = $derived(socketType(editor.rerouteType(id)));
    const skipped = $derived(run.skipped.has(editor.prefix + id));

</script>

<div
    class="rr"
    class:rr--selected={selected}
    class:rr--skipped={skipped}
    style="--rr: {type.colour}; --rr-size: {REROUTE_SIZE}px"
    data-tooltip={tip('Reroute ({type})', { type: typeLabel(type) })}
>
    {#if def}
        <Handle id={inHandle(def.inputs[0].id)} type="target" position={Position.Left} class="rr-handle rr-handle--in" />
        <Handle id={outHandle(def.outputs[0].id)} type="source" position={Position.Right} class="rr-handle" />
    {/if}
</div>

<style>

    .rr {
        position:      relative;
        width:         var(--rr-size);
        height:        var(--rr-size);
        border-radius: var(--radius-circle);
        background:    var(--rr);
        border:        1px solid color-mix(in srgb, var(--primitive-neutral-950, #000) 70%, transparent);
    }

    /* A target twice the dot's size, so it's easy to take hold of: what's around the dot moves it. */
    .rr::before {
        content:       '';
        position:      absolute;
        inset:         calc(var(--rr-size) / -2);
        border-radius: var(--radius-circle);
    }

    .rr--selected { box-shadow: 0 0 0 2px var(--ne-node-selected); }
    .rr--skipped  { opacity: 0.45; }

    /* Both handles sit in the middle. The input's is never pressed (links snap to it when
       dropped nearby), so only the output's small centre starts a link. */
    .rr :global(.rr-handle) {
        top:        50%;
        left:       50%; /* physical: centred */
        inset-inline-end:      auto;
        width:      45%;
        height:     45%;
        min-width:  0;
        min-height: 0;
        transform:  translate(-50%, -50%);
        background: transparent;
        border:     none;
    }

    .rr :global(.rr-handle--in) { pointer-events: none; }

</style>
