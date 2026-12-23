<!-- A node editor showing one workflow (or none): header, toolbar (T), canvas and sidebar
     (N). Remade when the area switches workflow, so everything inside gets the workflow
     from context. -->
<script lang="ts">

    import EditorToolbar from '#lib/app/EditorToolbar.svelte';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { onDestroy, untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { agents, loadAgents } from '#lib/editors/chat/agents.svelte.ts';
    import { provideWorkflow } from './context.ts';
    import { GraphEditor } from './editor.svelte.ts';
    import { exitTo } from './grouping.ts';
    import { LivePacer } from './workflow/live-pacer.ts';
    import { newWorkflow, type Workflow } from './workflow.svelte.ts';
    import EditorCanvas from './EditorCanvas.svelte';
    import NodeHeader from './NodeHeader.svelte';
    import Sidebar from './Sidebar.svelte';
    import ToolPanel from './ToolPanel.svelte';
    import { nodeSpace } from './NodeEditor.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area:    AreaLeaf;
        wf:      Workflow | undefined;
        loading: boolean;
    }

    let { area, wf, loading }: Props = $props();

    // Both are fixed for this component's life: NodeEditor remakes it for another workflow.
    // svelte-ignore state_referenced_locally
    const space = nodeSpace(area);
    space.paths ??= {};

    /** This area's editor: its own path into the workflow's groups, where it last was. */
    // svelte-ignore state_referenced_locally
    const editor = wf ? new GraphEditor(wf.doc, wf.doc.validPath(space.paths[wf.id])) : undefined;
    // svelte-ignore state_referenced_locally
    if (wf && editor) provideWorkflow(wf, editor);
    if (editor) editor.reuseResults = () => space.cache !== false;
    if (editor) editor.runCount = () => space.count ?? 1;
    if (editor) editor.showParameters = () => { space.sidebar = true; space.tab = 'group'; };
    onDestroy(() => editor?.dispose());
    // Agents that are assets are in the Add menu, as Send to Agent nodes.
    if (!agents.loaded) void loadAgents();

    const MAX_PATHS = 30;

    $effect(() => {
        if (!wf || !editor) return;
        // Another area deleted or ungrouped the instance this one entered through: leave.
        const depth = editor.validDepth();
        if (depth < editor.path.length) return exitTo(editor, depth);
        const path = $state.snapshot(editor.path);
        const id = wf.id;
        // Only the path is a dependency; the saved record is written, not watched.
        untrack(() => {
            const paths = space.paths!;
            delete paths[id];
            paths[id] = path;
            const keys = Object.keys(paths);
            for (const k of keys.slice(0, Math.max(0, keys.length - MAX_PATHS))) delete paths[k];
        });
    });

    // Live (docs/graph/execution/caching-and-live-runs.md#live-runs): a run of the Viewer, else the
    // Group Output, each time what runs changes, and once as it's turned on. The target is derived,
    // so selecting or moving nodes, which replaces the node list, doesn't run it again.
    // While a value is dragged, the pacer runs it as often as runs keep up (`live-pacer.ts`).
    const live_target = $derived(space.live && editor ? editor.liveTarget() : undefined);
    // svelte-ignore state_referenced_locally
    const pacer = wf && new LivePacer({
        start: () => wf.run.start({ viewer: live_target, cache: 'reuse', live: area.id }),
        ended: (id) => wf.run.ended(id)
    });
    $effect(() => {
        if (!wf || !pacer || !space.live) return;
        const key = `${wf.liveKey}\n${live_target ?? ''}`;
        const dragging = wf.liveDragging;
        untrack(() => pacer.request(key, dragging));
    });
    $effect(() => {
        if (wf && space.live) return wf.watchLive();
    });

    let canvas = $state<EditorCanvas>();

</script>

<div class="ne">
    <NodeHeader {area} {wf} {editor} {canvas} />

    <div class="ne-body">
        {#if wf}
            {#if space.toolbar}
                <EditorToolbar {area} width="13rem">
                    <ToolPanel {area} annotating={canvas?.annotating} onadd={(type) => canvas?.add(type)} />
                </EditorToolbar>
            {/if}
            <EditorCanvas bind:this={canvas} {area} />
            {#if space.sidebar}
                <Sidebar {area} ongoto={(frame) => canvas?.goToFrame(frame)} />
            {/if}
        {:else if loading}
            <div class="ne-empty"><Spinner size="1rem" /></div>
        {:else}
            <div class="ne-empty">
                <!-- A wall display's node editor is view-only: nothing is made there. -->
                {#if onWall()}
                    <EmptyState icon="lucide:workflow" title={t('No workflow')} description={t('Pick one from the menu above.')} />
                {:else}
                    <EmptyState icon="lucide:workflow" title={t('No workflow')} description={t('Pick one from the menu above, or start a new one.')}>
                        {#snippet actions()}
                            <Button size="sm" icon="lucide:file-plus" onclick={() => (space.workflow = newWorkflow().id)}>{t('New Workflow')}</Button>
                        {/snippet}
                    </EmptyState>
                {/if}
            </div>
        {/if}
    </div>
</div>

<style>

    .ne {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .ne-body {
        position:   relative;
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ne-empty {
        display:         flex;
        align-items:     center;
        justify-content: center;
        flex:            1;
    }

</style>
