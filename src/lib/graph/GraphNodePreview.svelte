<!-- What a node shows of its output (GraphNode.svelte), folded to one line as Blender's Shift+H
     folds a node's preview (docs/editors/node-editor/nodes-and-links.md#output-previews): the text
     it streams, what Run to Here gave back, and a Preview node's value. Drawn only while it's open.
     -->
<script lang="ts">

    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import { useEditor, useWorkflow } from './context.ts';
    import { lastLine, summarize } from './preview-summary.ts';
    import { inHandle, nodeDef } from './registry.svelte.ts';
    import StreamView from './StreamView.svelte';
    import ValueView from './ValueView.svelte';
    import type { NodeRunState, NodeStream } from './run.svelte.ts';
    import type { GraphNodeData, ResolvedSocket } from './types.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        id:           string;
        data:         GraphNodeData;
        path:         string;
        is_preview:   boolean;
        stream:       NodeStream | undefined;
        /** What Run to Here gave back, an output each. */
        reached_rows: { s: ResolvedSocket; value: unknown }[];
        node_state:   NodeRunState | undefined;
    }

    let { id, data, path, is_preview, stream, reached_rows, node_state }: Props = $props();

    const wf = useWorkflow();
    const editor = useEditor();
    const run = wf.run;

    const has_value = $derived(path in run.previews);
    // Only say "not evaluated" once a run has finished without reaching this preview.
    const run_over = $derived(run.status === 'succeeded' || run.status === 'failed' || run.status === 'cancelled');
    // The node the shown run failed at, said by name as the reason nothing came after it (QA-62).
    const failed_at = $derived.by(() => {
        if (run.status !== 'failed') return undefined;
        const at = Object.keys(run.nodes).find((p) => run.nodes[p].status === 'error');
        if (!at) return undefined;
        const local = (at.startsWith(editor.prefix) ? at.slice(editor.prefix.length) : at).split('/')[0];
        const node = editor.node(local);
        return node ? editor.nodeTitle(node.data) : t('a node');
    });
    const preview_edge = $derived.by(() => {
        const input = is_preview ? nodeDef(data.type)?.inputs[0] : undefined;
        return input ? editor.linksInto(id, inHandle(input.id))[0] : undefined;
    });
    const preview_type = $derived(preview_edge ? editor.socket(preview_edge.source, preview_edge.sourceHandle)?.type.id : undefined);
    // What it watches was on a route the run didn't take, here or through reroutes and groups
    // (docs/graph/execution/running.md#lazy-inputs).
    const source_skipped = $derived(is_preview && run.skipped.has(path));

    // The fold: saved with the node (an undo step), or only here in a group that can't be changed.
    let local_open = $state<boolean | null>(null);
    const open = $derived(local_open ?? data.ui.preview ?? is_preview);
    const summary = $derived.by(() => {
        if (stream && node_state?.status === 'running') return stream.text ? lastLine(stream.text) : t('Thinking…');
        if (reached_rows.length === 1) return t('{output} · {value}', { output: reached_rows[0].s.label, value: summarize(reached_rows[0].value, reached_rows[0].s.type.id) });
        if (reached_rows.length) return t(['{n} output', '{n} outputs'], { n: reached_rows.length });
        if (stream) return stream.text ? summarize(stream.text) : t('Thinking');
        if (data.mute) return t('Muted');
        if (source_skipped) return t('Not evaluated');
        return has_value ? summarize(run.previews[path], preview_type) : t('No value');
    });
    function toggle(to: boolean) {
        if (editor.readonly) local_open = to;
        else editor.setUI(id, 'preview', to);
    }

</script>

<div class="gn-fold nodrag">
    <CollapsibleSection compact title={open ? t('Output') : summary} {open} ontoggle={toggle}>
        {#if open}
            {#if stream}
                <StreamView {stream} running={node_state?.status === 'running'} />
            {/if}

            {#if reached_rows.length}
                <div class="gn-reached nodrag nowheel" aria-label={t('Outputs from Run to Here')}>
                    {#each reached_rows as r (r.s.id)}
                        {#if reached_rows.length > 1}<div class="gn-reached-name">{r.s.label}</div>{/if}
                        <ValueView value={r.value} type={r.s.type.id} />
                    {/each}
                </div>
            {/if}

            {#if is_preview}
                <div class="gn-preview nodrag nowheel">
                    {#if data.mute}
                        <span class="gn-muted">{t('Muted.')}</span>
                    {:else if source_skipped}
                        <span class="gn-muted">{t("Not evaluated: it's on a route a switch didn't take.")}</span>
                    {:else if has_value}
                        <ValueView value={run.previews[path]} type={preview_type} />
                    {:else if failed_at}
                        <span class="gn-muted">{t('Not evaluated: {node} failed', { node: failed_at })}</span>
                    {:else if run_over && run.viewer}
                        <span class="gn-muted">{t('Not evaluated: the last run only went up to the viewer.')}</span>
                    {:else if run_over}
                        <span class="gn-muted">{editor.path.length === 1 ? t("Not evaluated: its input doesn't feed the Output.") : t("Not evaluated: its input doesn't feed the Group Output.")}</span>
                    {:else if data.ui.viewer}
                        <span class="gn-muted">{t('Ctrl+Shift+click a node to view its output here.')}</span>
                    {:else}
                        <span class="gn-muted">{t('Run the workflow to see a value.')}</span>
                    {/if}
                </div>
            {/if}
        {/if}
    </CollapsibleSection>
</div>

<style>

    /* The fold sits in the node's margins, a compact control's ground under its summary. */
    .gn-fold {
        margin:    var(--space-2xs) var(--space-sm) 0;
        min-width: 0;
    }

    .gn-fold :global(.cs-summary) {
        padding:       0 var(--space-2xs);
        min-height:    var(--control-compact-height);
        border-radius: var(--radius-sm);
        background:    var(--control-compact-bg);
    }

    .gn-fold :global(.cs-summary:hover) { background: var(--control-compact-bg-hover); }
    .gn-fold :global(.cs-body) { padding-bottom: 0; }
    .gn-fold :global(.sv) { margin-inline-start: 0; margin-inline-end: 0; }

    .gn-reached {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        margin:         var(--space-2xs) 0 0;
        padding:        var(--space-xs);
        max-height:     12rem;
        overflow:       auto;
        border-radius:  var(--radius-sm);
        border-inline-start:    2px solid var(--ne-node-active);
        background:     var(--control-compact-bg);
        cursor:         text;
        user-select:    text;
    }

    .gn-reached-name { color: var(--colour-text-tertiary); }

    .gn-preview {
        margin:        var(--space-2xs) 0 0;
        padding:       var(--space-xs);
        max-height:    12rem;
        overflow:      auto;
        border-radius: var(--radius-sm);
        background:    var(--control-compact-bg);
        cursor:        text;
        user-select:   text;
    }

    /* A picture or a video is shown whole at the node's width, not scrolled as text is. */
    .gn-preview:has(:global(.iv)),
    .gn-reached:has(:global(.iv)),
    .gn-preview:has(:global(.mv)),
    .gn-reached:has(:global(.mv)) { max-height: none; }

    .gn-muted { color: var(--colour-text-tertiary); }

</style>
