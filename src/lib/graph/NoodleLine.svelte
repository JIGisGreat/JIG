<!-- The link being dragged from a socket, curved as the links are (noodle.ts). -->
<script lang="ts">

    import { useConnection } from '@xyflow/svelte';
    import { noodlePath } from './noodle.ts';

    const connection = useConnection();

    const path = $derived.by(() => {
        const c = connection.current;
        if (!c.inProgress) return '';
        return noodlePath({
            sourceX: c.from.x, sourceY: c.from.y, sourcePosition: c.fromPosition,
            targetX: c.to.x, targetY: c.to.y, targetPosition: c.toPosition
        });
    });

</script>

<path d={path} fill="none" class="svelte-flow__connection-path" />
