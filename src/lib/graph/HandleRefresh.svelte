<!-- Gives the area's editor Svelte Flow's refresh of nodes' handle positions, which only works
     inside the canvas. Nodes ask through `editor.refreshHandles` when their sockets change, and the
     editor refreshes all that asked at once: each refresh is a pass over every node. -->
<script lang="ts">

    import { useStore } from '@xyflow/svelte';
    import { useEditor } from './context.ts';

    const editor = useEditor();
    const store = useStore();

    /** Svelte Flow's `useUpdateNodeInternals`, finding the nodes' elements in one pass over the
        canvas rather than a search of it per node: undoing Ctrl+H on 1,000 nodes searched it
        1,000 times (H189). */
    const update = (ids: string[]) => {
        const wanted = new Set(ids);
        const updates = new Map<string, { id: string; nodeElement: HTMLDivElement; force: boolean }>();
        for (const el of store.domNode?.querySelectorAll<HTMLDivElement>('.svelte-flow__node') ?? []) {
            const id = el.dataset.id;
            if (id && wanted.has(id)) updates.set(id, { id, nodeElement: el, force: true });
        }
        requestAnimationFrame(() => store.updateNodeInternals(updates));
    };

    $effect(() => {
        editor.updateInternals = update;
        return () => {
            if (editor.updateInternals === update) editor.updateInternals = null;
        };
    });

</script>
