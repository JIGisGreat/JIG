<!-- What the active marker runs as playback passes it (docs/editors/timeline.md#markers-that-run-workflows):
     a workflow asset and its inputs, each a value or a field of the marker's event, as an
     automation's are (`WorkflowTarget`). One read from a file JIG didn't set it in waits, with
     Allow, until it's set here. Each change is Change Markers' edit and an undo step. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { engineCall } from '#lib/app/engine.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import WorkflowTarget, { type TargetInfo } from '#lib/graph/WorkflowTarget.svelte';
    import type { Binding } from '#lib/graph/bindings.ts';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import { changeMarkers } from '../sequencer/sequence-edits.ts';
    import type { Marker, MarkerRun } from '../sequencer/strips.ts';
    import type { Timeline } from './timeline.svelte.ts';

    interface Props {
        tl:     Timeline;
        marker: Marker;
    }

    let { tl, marker: m }: Props = $props();

    const key = $derived(m.run?.workflow);

    // What the workflow takes, read again when it changes.
    let target = $state<TargetInfo | null>(null);
    $effect(() => {
        const k = key;
        target = null;
        if (!k) return;
        void engineCall<TargetInfo>('GET', `/api/targets/${encodeURIComponent(k)}`, undefined, { quiet: true }).then((got) => {
            if (key === k) target = got;
        });
    });

    const fields = $derived([
        { value: 'name', label: t("The marker's name") },
        { value: 'frame', label: t('Its frame, from 0') },
        { value: 'time', label: t('Its time, in seconds') },
        { value: 'sequence', label: t("The sequence's path") },
        { value: 'marker', label: t("The marker's id") }
    ]);

    const set = (name: string, id: string, run: MarkerRun | null) => changeMarkers(tl, name, [id], { run });

    function inputs(owner: string, inputs: Record<string, Binding>) {
        const was = tl.info?.markers.find((x) => x.id === owner);
        if (was?.run) return set(t('Change Input'), owner, { workflow: was.run.workflow, inputs });
    }

</script>

<div class="mrf">
    {#if m.run && !m.allowed}
        <div class="mrf-note" role="status">
            <div class="mrf-said">{t("It wasn't set in this JIG, so it doesn't run until it's allowed.")}</div>
            <Button size="xs" compact icon="lucide:shield-check" tooltip={tip('Run it when playback passes this marker')} onclick={() => m.run && void set(t('Allow Run'), m.id, m.run)}>{t('Allow')}</Button>
        </div>
    {/if}
    <WorkflowTarget
        owner={m.id}
        {key}
        {target}
        bindings={m.run?.inputs ?? {}}
        {fields}
        from_hint={tip("Take it from the marker: its name, frame or time")}
        onkey={(k) => void set(t('Change Workflow'), m.id, { workflow: k, inputs: {} })}
        oninputs={inputs}
        onopen={() => target?.workflow && void showWorkflow(target.workflow.id)}
    />
    {#if m.run}
        <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Run nothing when playback passes it')} onclick={() => void set(t('Run Nothing'), m.id, null)}>{t('Run Nothing')}</Button>
    {/if}
</div>

<style>

    .mrf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .mrf-note {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-feedback-warning) 14%, transparent);
        color:         var(--colour-text-primary);
    }

    .mrf-said { flex: 1; }

</style>
