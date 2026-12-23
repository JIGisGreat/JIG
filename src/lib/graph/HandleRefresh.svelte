<!-- Gives the area's editor Svelte Flow's refresh of nodes' handle positions, which only works
     inside the canvas. Nodes ask through `editor.refreshHandles` when their sockets change, and the
     editor refreshes all that asked at once: each refresh is a pass over every node. -->
<script lang="ts">

    import { useUpdateNodeInternals } from '@xyflow/svelte';
    import { useEditor } from './context.ts';

    const editor = useEditor();
    const update = useUpdateNodeInternals();

    $effect(() => {
        editor.updateInternals = update;
        return () => {
            if (editor.updateInternals === update) editor.updateInternals = null;
        };
    });

</script>
