<!-- The sidebar's Data tab (docs/editors/layout-editor/layout-document.md): the widget's data
     sources. Each runs a saved workflow, or a node without side effects
     (#a-node-as-a-data-source), with a binding for each of its inputs, by itself as its update
     mode says, and by controls' actions. Its outputs are what components bind to. -->
<script lang="ts">
    import { missingText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { holdEdit } from '#lib/app/drafts.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { allResources } from '#lib/editors/assets/resources.svelte.ts';
    import { isGoing } from '#lib/editors/dashboard/dashboards.svelte.ts';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import { nodeDef, registry } from '#lib/graph/registry.svelte.ts';
    import BindingField from './BindingField.svelte';
    import ProjectField from '#lib/app/ProjectField.svelte';
    import {
        addSource, MIN_EVERY, removeSource, updateSource, updateLayout, type Binding, type DataSource, type UpdateMode, type LayoutInfo, type WidgetInstance
    } from './layouts.svelte.ts';
    import { sourceMark } from './page-marks.ts';
    import { sourceKey } from './layout-types.ts';

    interface Props {
        widget: LayoutInfo;
        /** The canvas's instance, to run a source now and show its last run. */
        inst:   WidgetInstance;
    }

    let { widget, inst }: Props = $props();

    const UPDATES = $derived([
        { value: 'manual', label: t('Only when asked') },
        { value: 'load', label: t('When it’s shown') },
        { value: 'timer', label: t('On a timer, while shown') }
    ]);

    /** Saved workflows, assets first, as a dashboard's Add menu lists them. */
    const workflows = $derived(
        allResources()
            .filter((r) => r.kind === 'workflow' && r.workflow?.saved && !r.unsaved)
            .sort((a, b) => Number(b.asset) - Number(a.asset) || a.name.localeCompare(b.name))
            .map((r) => ({ value: r.key, label: r.asset ? r.name : t('{name} (not an asset)', { name: r.name }) }))
    );

    /** The nodes a source can run: those that change nothing outside the run, as the engine
        allows (docs/editors/layout-editor/layout-document.md#a-node-as-a-data-source), by category
        and name. */
    const nodes = $derived(
        registry.nodes
            .filter((n) => n.kind === 'node' && !n.side_effects && !n.legacy)
            .map((n) => ({ value: n.id, label: `${t.node(n.category)} › ${t.node(n.label)}`, description: tip.node(n.description) ?? undefined }))
            .sort((a, b) => a.label.localeCompare(b.label))
    );

    const KINDS = $derived([
        { value: 'workflow', label: t('Workflow') },
        { value: 'node', label: t('Node') }
    ]);

    /** What a source runs, while it has nothing chosen yet: a node's is known once it's chosen. */
    let kinds = $state<Record<string, string>>({});
    const kindOf = (s: DataSource) => (s.node ? 'node' : s.workflow ? 'workflow' : (kinds[s.id] ?? 'workflow'));

    function setKind(s: DataSource, kind: string) {
        if (kind === kindOf(s)) return;
        kinds[s.id] = kind;
        if (s.workflow || s.node) void updateSource(widget, s.id, { workflow: '', node: '', inputs: {} }, t('Change Data Source'));
    }

    let open = $state<Record<string, boolean>>({});

    async function add() {
        const id = await addSource(widget);
        open[id] = true;
    }

    const stop = (e: KeyboardEvent) => e.stopPropagation();

    function rename(s: DataSource, input: HTMLInputElement) {
        const v = input.value.trim();
        if (v && v !== s.name) void updateSource(widget, s.id, { name: v }, t('Rename Data Source'));
    }

    // A dragged number changes on every move: save once it settles.
    let every = $state<Record<string, number>>({});
    let timer: ReturnType<typeof setTimeout> | undefined;
    let release: (() => void) | undefined;
    /** Applied once they settle, or at once when the layout is saved or left (flushEdits). */
    function apply_every() {
        clearTimeout(timer);
        release?.();
        release = undefined;
        const now = { ...every };
        every = {};
        for (const s of widget.sources) {
            const n = now[s.id];
            if (n !== undefined && n !== s.every) void updateSource(widget, s.id, { every: n }, t('Change Timer'));
        }
    }
    function set_every(s: DataSource, v: number) {
        every[s.id] = Math.max(MIN_EVERY, Math.round(v));
        clearTimeout(timer);
        timer = setTimeout(apply_every, 500);
        release ??= holdEdit(widget.key, apply_every);
    }

    function status(s: DataSource): string {
        const r = inst.result(s.id);
        if (!r) return s.update === 'manual' ? t('Not run yet') : t('Waiting for its first run');
        if (r.status === 'queued') return t('Queued…');
        if (r.status === 'running') return t('Running…');
        if (r.status === 'failed') return r.error ?? t('Failed');
        if (r.status === 'cancelled') return t('Cancelled');
        return t('Ran');
    }

</script>

<div class="dp">
    <div class="dp-muted">{t('Each data source runs a workflow or a node. Components show its outputs, and controls’ actions run it.')}</div>
    <ProjectField value={widget.project} onchange={(p) => void updateLayout(widget, { project: p }, t('Change Project'))} />

    {#each widget.sources as s (s.id)}
        {@const tg = s.target}
        {@const r = inst.result(s.id)}
        <CollapsibleSection compact title={s.name} open={open[s.id] ?? widget.sources.length === 1} ontoggle={(o) => (open[s.id] = o)}>
            <div class="dp-source">
                {#key s.name}
                    <TextField
                        compact
                        label={t('Name')}
                        value={s.name}
                        onblur={(e) => rename(s, e.currentTarget as HTMLInputElement)}
                        onkeydown={(e) => { stop(e); if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur(); }}
                    />
                {/key}
                <Select compact label={t('Runs a')} tooltip={tip('A saved workflow, or one node that changes nothing outside the run')} options={KINDS} value={kindOf(s)} onchange={(o) => o && setKind(s, o.value)} />
                {#if kindOf(s) === 'node'}
                    <Select
                        compact
                        search
                        label={t('Node')}
                        options={nodes}
                        value={s.node ?? ''}
                        placeholder={t('Choose…')}
                        onchange={(o) => o && o.value !== s.node && void updateSource(widget, s.id, { node: o.value, workflow: '', inputs: {} }, t('Choose Node'))}
                    />
                {:else}
                    <div class="dp-row">
                        <div class="dp-grow">
                            <Select
                                compact
                                label={t('Workflow')}
                                options={workflows}
                                value={s.workflow}
                                placeholder={t('Choose…')}
                                onchange={(o) => o && o.value !== s.workflow && void updateSource(widget, s.id, { workflow: o.value, node: '', inputs: {} }, t('Choose Workflow'))}
                            />
                        </div>
                        <Button size="xs" compact variant="ghost" icon="lucide:external-link" aria_label={t('Open')} tooltip={tip('Open the workflow in a node editor')} disabled={!tg?.workflow} onclick={() => tg?.workflow && void showWorkflow(tg.workflow.id)} />
                    </div>
                {/if}
                {#if tg?.missing && sourceKey(s)}<div class="dp-warn">{missingText(tg)}</div>{/if}

                <Select
                    compact
                    label={t('Runs')}
                    tooltip={tip('Runs by themselves are background runs: they wait for yours')}
                    options={UPDATES}
                    value={s.update}
                    onchange={(o) => o && o.value !== s.update && void updateSource(widget, s.id, { update: o.value as UpdateMode }, t('Change When It Runs'))}
                />
                {#if s.update === 'timer'}
                    <NumberField compact integer label={t('Every (seconds)')} min={MIN_EVERY} soft_max={3600} step={10} value={every[s.id] ?? s.every} onchange={(v) => set_every(s, v)} />
                {/if}
                {#if sourceMark(widget, s)}<div class="dp-muted">{sourceMark(widget, s)}</div>{/if}

                {#if tg?.inputs?.length}
                    <div class="dp-section">{t('Inputs')}</div>
                    {#each tg.inputs as input (input.id)}
                        <BindingField
                            {widget}
                            id={input.id}
                            label={s.node ? t.node(input.name, undefined, nodeDef(s.node)?.inputs.find((i) => i.id === input.id)?.context) : input.name}
                            type={input.type}
                            binding={s.inputs[input.id]}
                            default={input.default}
                            description={s.node ? tip.node(input.description) : input.description}
                            hints={tg?.hints?.[input.id]}
                            source={s.id}
                            onchange={(b) => {
                                const inputs: Record<string, Binding> = { ...($state.snapshot(s.inputs) as Record<string, Binding>) };
                                if (b) inputs[input.id] = b;
                                else delete inputs[input.id];
                                return updateSource(widget, s.id, { inputs }, t('Change {property}', { property: input.name }));
                            }}
                        />
                    {/each}
                {/if}
                {#if tg?.outputs?.length}
                    <div class="dp-section">{t('Outputs')}</div>
                    <div class="dp-muted">{t('{outputs}: bind a component’s property to one with Data Output.', { outputs: tg.outputs.map((o) => (s.node ? t.node(o.name, undefined, nodeDef(s.node)?.outputs.find((x) => x.id === o.id)?.context) : o.name)).join(', ') })}</div>
                {:else if tg && !tg.missing}
                    <div class="dp-muted">{s.node ? t('The node has no outputs to show.') : t('Its workflow has no outputs to show: give its Group Output some.')}</div>
                {/if}

                <div class="dp-row">
                    {#if isGoing(r)}<Spinner size="0.7rem" />{/if}
                    <div class="dp-grow dp-status" class:is-error={r?.status === 'failed'} data-tooltip={status(s)}>{status(s)}</div>
                    <Button size="xs" compact variant="ghost" icon="lucide:play" disabled={!sourceKey(s) || !!tg?.missing} tooltip={tip('Run it now')} onclick={() => void inst.run(s.id, true)}>{t('Run')}</Button>
                    <Button size="xs" compact variant="ghost" icon="lucide:trash-2" aria_label={t('Remove')} tooltip={tip('Remove the data source')} onclick={() => void removeSource(widget, s.id)} />
                </div>
            </div>
        </CollapsibleSection>
    {/each}

    <div>
        <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => void add()}>{t('Add Data Source')}</Button>
    </div>
</div>

<style>

    .dp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .dp-source {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding-bottom: var(--space-xs);
    }

    .dp-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .dp-grow { flex: 1; min-width: 0; }

    .dp-section {
        margin-top:  var(--space-2xs);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .dp-muted { color: var(--colour-text-tertiary); }

    .dp-warn { color: var(--colour-feedback-warning); }

    .dp-status {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-secondary);
    }

    .dp-status.is-error { color: var(--colour-feedback-error-text); }

</style>
