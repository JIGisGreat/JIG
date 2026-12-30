<!-- A link, coloured by the type of the output it comes from (Blender's wire colours) and,
     into an input that converts it, blending into that input's colour along the way; highlighted
     while a node dragged over it would be inserted into it, and dimmed when the last run skipped
     either end or the value of the output it comes from, out of a group instance only partly
     skipped (docs/graph/execution/running.md#lazy-inputs). One out of a zone's body is red, as
     Blender draws it (docs/graph/zones/how-zones-run.md#whats-in-a-zone), as is one that gives a
     field to an input that takes one value (docs/graph/fields.md#where-a-field-goes). -->
<script module lang="ts">

    let made = 0;

</script>

<script lang="ts">

    import type { EdgeProps } from '@xyflow/svelte';
    import { useEditor, useWorkflow } from './context.ts';
    import { noodlePath } from './noodle.ts';
    import { linkBlend, linkColour, linkInvalid, linkSkipped, slotOffset } from './link-look.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    const editor = useEditor();
    const run = useWorkflow().run;

    let {
        id, source, sourceHandleId, target, targetHandleId, selected,
        sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition
    }: EdgeProps = $props();

    // Its two nodes' data: what follows depends on these, not on the whole list of nodes, nor on
    // where the nodes are, so moving 1,000 nodes doesn't look at every link again (QA-154).
    const from_data = $derived(editor.nodeData(source));
    const to_data   = $derived(editor.nodeData(target));
    const from = $derived(from_data && { id: source, data: from_data });
    const to   = $derived(to_data && { id: target, data: to_data });

    const out_socket = $derived(editor.socketOf(from, sourceHandleId));
    const in_socket  = $derived(editor.socketOf(to, targetHandleId));

    // Into a multi-input socket, its own slot of the pill. Apart from `targetY`, so a move only
    // adds it.
    const slot_offset = $derived(slotOffset(editor, id, target, targetHandleId, to?.data, in_socket));
    const end_y = $derived(targetY + slot_offset);

    const path = $derived(noodlePath({ sourceX, sourceY, targetX, targetY: end_y, sourcePosition, targetPosition }));

    const skipped = $derived(linkSkipped(run, editor.prefix, source, target, sourceHandleId));
    const invalid = $derived(linkInvalid(editor, id, source, target));

    const out_type = $derived(out_socket?.type);
    const in_type = $derived(in_socket?.type);
    const colour = $derived(linkColour(out_type));

    // Into an input that converts the value, a gradient from one colour to the other along the
    // link. Its id is this link's own, as another area can show the same link.
    const blend = $derived(linkBlend(out_type, in_type));
    const gradient = `se-blend-${made++}`;

    // What a screen reader calls the link, by its nodes' names, in the language shown: Svelte Flow
    // would name it in English by their ids, so it's told to name none, and the path that takes
    // the pointer is named instead.
    const label = $derived(t('Link from {from} to {to}', { from: from ? editor.nodeTitle(from.data) : source, to: to ? editor.nodeTitle(to.data) : target }));

</script>

{#if blend}
    <defs>
        <linearGradient id={gradient} gradientUnits="userSpaceOnUse" x1={sourceX} y1={sourceY} x2={targetX} y2={end_y}>
            <stop offset="0" stop-color={colour} />
            <stop offset="1" stop-color={blend} />
        </linearGradient>
    </defs>
{/if}

<!-- Svelte Flow's BaseEdge, drawn here: its wider path, which takes the pointer, spreads its other
     attributes, so moving 1,000 nodes set every attribute of every link at each step (QA-154). -->
<path
    {id}
    d={path}
    class="svelte-flow__edge-path se {selected ? 'se--selected' : ''} {editor.insertTarget === id ? 'se--insert' : ''} {skipped ? 'se--skipped' : ''} {invalid ? 'se--invalid' : ''}"
    fill="none"
    style="--se-colour: {blend ? `url(#${gradient})` : colour}"
/>
<path d={path} stroke-opacity={0} stroke-width={20} fill="none" class="svelte-flow__edge-interaction" role="img" aria-label={label} />

<style>

    :global(.svelte-flow__edge-path.se) {
        stroke:       var(--se-colour);
        stroke-width: 2;
    }

    :global(.svelte-flow__edge-path.se--selected) {
        stroke:       var(--colour-text-primary);
        stroke-width: 3;
    }

    :global(.svelte-flow__edge-path.se--skipped) { opacity: 0.35; }

    :global(.svelte-flow__edge-path.se--invalid) { stroke: var(--colour-feedback-error); }

    /* A node dropped now would be inserted here. */
    :global(.svelte-flow__edge-path.se--insert) {
        stroke:       var(--colour-text-primary);
        stroke-width: 4;
    }

</style>
