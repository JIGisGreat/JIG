<!-- The run queue (docs/graph/execution/run-queue.md): what's running, what's waiting, and recent
     runs, from every workflow, with what started each and why one went ahead of others
     (docs/graph/execution/run-queue.md#run-priority). Waiting runs can be moved to the front (Run
     Next) or taken off the queue, and running ones stopped, those one Run queued together all at
     once (Cancel All). In the node editor's queue pop-over and the
     window's Notifications. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { nodeLabel } from '#lib/graph/registry.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import { cancelQueued, clearFinishedRuns, engine, runNext, sourceText, type QueueRun } from './engine.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { engineText } from './errors.ts';
    import { duration, timeOfDay } from './when.ts';

    interface Props {
        /** Runs of this workflow are marked. */
        workflow?: string | null;
    }

    let { workflow = null }: Props = $props();

    const runs = $derived([...engine.queue].reverse());
    const finished = $derived(engine.queue.some((r) => r.status !== 'queued' && r.status !== 'running'));

    /** How many of each batch (the runs one Run queued) are still waiting or running. */
    const left = $derived.by(() => {
        const out = new Map<string, number>();
        for (const r of engine.queue) {
            if (r.batch && (r.status === 'queued' || r.status === 'running')) out.set(r.batch, (out.get(r.batch) ?? 0) + 1);
        }
        return out;
    });

    const ICONS: Record<QueueRun['status'], string> = {
        queued: 'lucide:clock',
        running: 'lucide:loader',
        succeeded: 'lucide:check',
        failed: 'lucide:circle-alert',
        cancelled: 'lucide:circle-slash'
    };

    function waitingFor(id: string): string {
        const name = engine.queue.find((r) => r.id === id)?.workflow.name;
        return name ? t('Waiting for “{name}”', { name }) : t('Waiting for another run');
    }

    function detail(r: QueueRun): string {
        switch (r.status) {
            case 'queued':
                return t('Waiting');
            case 'running':
                if (r.waiting_for === 'approval') return t('Waiting for your approval');
                if (r.waiting_for === 'time') return `${nodeLabel(r.current?.node_type, r.current?.label) ?? t('Wait For', null, 'node')} · ${r.current?.message ? engineText(r.current.message, r.current.said, t.engine) : t('Waiting')}`;
                if (r.waiting_for) return waitingFor(r.waiting_for);
                if (r.current?.pass) return `${nodeLabel(r.current.node_type, r.current.label)} · ${engineText(r.current.message ?? '', r.current.said, t.engine)} · ${t('{done}/{total}', { done: r.done, total: r.total })}`;
                return `${nodeLabel(r.current?.node_type, r.current?.label) ?? t('Starting')} · ${t('{done}/{total}', { done: r.done, total: r.total })}`;
            case 'succeeded': {
                const time = duration(r.duration_ms ?? 0);
                return r.cached ? t(['{time}, {n} cached', '{time}, {n} cached'], { time, n: r.cached }) : time;
            }
            case 'failed':
                return r.error ? engineText(r.error.message, r.error.said) : t('Failed');
            case 'cancelled':
                return t('Cancelled');
        }
    }

    const time = (s: number) => timeOfDay(new Date(s * 1000), true);

</script>

<div class="ql">
    <div class="qp-head">
        <div class="qp-title">{t('Run queue')}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:eraser" disabled={!finished} onclick={clearFinishedRuns}>{t('Clear finished')}</Button>
    </div>
    {#each runs as r (r.id)}
        <div class="qp-run qp-run--{r.status}" class:is-mine={r.workflow.id === workflow}>
            <div class="qp-icon"><Icon icon={ICONS[r.status]} size="1em" colour="currentColor" /></div>
            <div class="qp-main">
                <div class="qp-name">
                    {r.workflow.name}
                    {#if r.viewer}<div class="qp-tag">{t('viewer')}</div>{/if}
                    {#if r.cache === 'reuse'}<div class="qp-tag" data-tooltip={tip('Reuses cached results from earlier runs')}>{t('cache')}</div>{:else if r.cache === 'refresh'}<div class="qp-tag" data-tooltip={tip('Runs every node again and caches the new results')}>{t('fresh')}</div>{/if}
                    {#if r.class === 'background'}<div class="qp-tag" data-tooltip={tip('Started on its own: interactive runs go first, unless it has waited too long')}>{t('background')}</div>{/if}
                    {#if r.slot === 'light'}<div class="qp-tag" data-tooltip={tip('Nothing slow in it, so it runs beside the slow run')}>{t('alongside')}</div>{/if}
                </div>
                {#if sourceText(r.source)}
                    <div class="qp-detail" data-tooltip={tip('What started it')}>{sourceText(r.source)}</div>
                {/if}
                <div class="qp-detail" data-tooltip={detail(r)}>{time(r.started_at ?? r.queued_at)} · {detail(r)}</div>
                {#if r.reason}
                    <div class="qp-reason">{t('Went ahead: {reason}', { reason: engineText(r.reason, r.reason_said, t.engine) })}</div>
                {/if}
                {#if r.status === 'running'}
                    <ProgressBar thickness="3px" aria_label={t('Run progress')} value={r.progress * 100} />
                {/if}
            </div>
            {#if r.status === 'queued'}
                <Button
                    size="xs" compact
                    variant="ghost"
                    icon="lucide:chevrons-up"
                    aria_label={t('Run next')}
                    tooltip={tip('Run next: put it at the front of the queue, once')}
                    onclick={() => runNext(r.id)}
                />
            {/if}
            {#if r.status === 'queued' || r.status === 'running'}
                <Button
                    size="xs" compact
                    variant="ghost"
                    icon="lucide:x"
                    aria_label={r.status === 'queued' ? t('Remove from the queue') : t('Stop the run')}
                    tooltip={r.status === 'queued' ? tip('Remove from the queue') : tip('Stop the run')}
                    onclick={() => cancelQueued(r.id)}
                />
                {#if r.batch && (left.get(r.batch) ?? 0) > 1}
                    <Button
                        size="xs" compact
                        variant="ghost"
                        icon="lucide:list-x"
                        aria_label={t('Cancel all')}
                        tooltip={tip(['Cancel All: this run and the {n} queued with it', 'Cancel All: this run and the {n} queued with it'], { n: (left.get(r.batch) ?? 0) - 1 })}
                        onclick={() => cancelQueued(r.id, true)}
                    />
                {/if}
            {/if}
        </div>
    {:else}
        <div class="qp-empty">{t('Nothing has run yet. Runs wait here while another one is running.')}</div>

    {/each}
</div>

<style>

    .ql {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .qp-head {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        padding-bottom:  var(--space-2xs);
        border-bottom:   var(--border-width-sm) solid var(--colour-border-default);
    }

    .qp-title { font-weight: var(--font-weight-semibold); }

    .qp-run {
        display:       flex;
        align-items:   flex-start;
        gap:           var(--space-xs);
        padding:       var(--space-2xs) var(--space-xs);
        border-radius: var(--radius-sm);
    }

    .qp-run.is-mine { background: color-mix(in srgb, var(--colour-primary) 10%, transparent); }

    .qp-icon { padding-top: 2px; color: var(--colour-text-secondary); }
    .qp-run--running   .qp-icon { color: var(--colour-primary); }
    .qp-run--succeeded .qp-icon { color: var(--colour-feedback-success); }
    .qp-run--failed    .qp-icon { color: var(--colour-feedback-error); }

    .qp-main {
        display:        flex;
        flex-direction: column;
        gap:            2px;
        flex:           1;
        min-width:      0;
    }

    .qp-name {
        display:     flex;
        align-items: baseline;
        font-weight: var(--font-weight-semibold);
    }

    .qp-tag {
        margin-inline-start: var(--space-2xs);
        font-weight: var(--font-weight-normal);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-tertiary);
    }

    .qp-detail {
        color:         var(--colour-text-secondary);
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .qp-reason { color: var(--colour-text-tertiary); }

    .qp-empty { padding: var(--space-xs); color: var(--colour-text-secondary); }

</style>
