<!-- The Node Editor, as an area's editor (docs/editors/window/README.md). The area's state says
     which open workflow it shows and how (panels, view); a new area picks a workflow itself. -->
<script lang="ts" module>

    import { space as area_space, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import type { SidebarTab } from './Sidebar.svelte';
    import type { PathEntry } from './editor.svelte.ts';
    import type { Pen } from '#lib/app/annotate/strokes.ts';

    /** A node editor area's state (Blender's space data), saved with the layout. */
    export interface NodeSpace extends Record<string, unknown> {
        /** Id of the workflow shown. Unset: pick one. Null: none (it was closed). */
        workflow?: string | null;
        toolbar:   boolean;
        /** Toolbar categories collapsed by the user, by title. */
        closed?:   Record<string, boolean>;
        sidebar:   boolean;
        tab:       SidebarTab;
        /** The Node tab's Description, Inputs and Outputs, by title: open when true. */
        opened?:   Record<string, boolean>;
        /** Remembered views, by workflow and group path: the graph point at the canvas's
            centre, and the zoom. */
        views?:    Record<string, { x: number; y: number; zoom: number }>;
        /** The path into groups, by workflow, so the area is still inside a group after a
            reload or after showing another workflow. */
        paths?:    Record<string, PathEntry[]>;
        /** Runs from this area reuse cached results; unset is on
            (docs/graph/execution/caching-and-live-runs.md#caching). */
        cache?:    boolean;
        /** Live: the area's Viewer or Group Output runs again as the workflow changes; unset is
            off (docs/graph/execution/caching-and-live-runs.md#live-runs). */
        live?:     boolean;
        /** How many runs Run queues, each its own; unset is one
            (docs/graph/execution/run-queue.md). */
        count?:    number;
        /** The pen the Annotate tool draws with here (docs/editors/annotations.md). */
        pen?:      Pen;
    }

    /** The area's node editor state. Components take it from here rather than as a prop,
        because they change it. */
    export function nodeSpace(area: AreaLeaf): NodeSpace {
        return area_space<NodeSpace>(area, 'node', () => ({ toolbar: true, sidebar: false, tab: 'node' }));
    }

</script>

<script lang="ts">

    import { untrack } from 'svelte';
    import { SvelteFlowProvider } from '@xyflow/svelte';
    import { defaultWorkflow, findOpen, openWorkflow } from './workflow.svelte.ts';
    import NodeEditorBody from './NodeEditorBody.svelte';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // The area never changes: Area.svelte remakes its editor per area.
    // svelte-ignore state_referenced_locally
    const space = nodeSpace(area);
    const wf = $derived(findOpen(space.workflow));
    let loading = $state(false);

    // Showing a workflow that isn't open (after a reload, or Back to one closed since): open it;
    // never saved, or deleted since: pick another. None chosen yet: pick one.
    $effect(() => {
        const id = space.workflow;
        if (id === null || (id && findOpen(id))) return;
        untrack(() => void (id ? reopen(id) : pick()));
    });

    async function reopen(id: string) {
        if (loading) return;
        loading = true;
        const opened = await openWorkflow(id, true);
        loading = false;
        if (!opened && space.workflow === id) space.workflow = undefined;
    }

    async function pick() {
        if (loading) return;
        loading = true;
        const found = await defaultWorkflow();
        loading = false;
        // Something chose one meanwhile (the area was opened to show it): keep that.
        if (space.workflow === undefined) space.workflow = found.id;
    }

</script>

{#key wf}
    <SvelteFlowProvider>
        <NodeEditorBody {area} {wf} {loading} />
    </SvelteFlowProvider>
{/key}
