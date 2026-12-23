<!-- A wire in the Wiring view (docs/editors/dashboard/wiring.md#the-wiring-view), curved as the
     node editor's links are: a value's in its output's colour, an event's dashed in the events'.
     -->
<script lang="ts">

    import { BaseEdge, type EdgeProps } from '@xyflow/svelte';
    import { noodlePath } from '#lib/graph/noodle.ts';

    let { id, data, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition }: EdgeProps = $props();

    const path = $derived(noodlePath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition }));
    const event = $derived(data?.kind === 'event');

</script>

<BaseEdge
    {id}
    {path}
    style="stroke: {event ? 'var(--ne-event)' : (data?.colour ?? 'var(--colour-text-secondary)')}; stroke-width: 2;{event ? ' stroke-dasharray: 6 4;' : ''}"
/>
