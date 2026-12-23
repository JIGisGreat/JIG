<!-- The node editor's queue pop-over: the run queue (`QueueList`), with agents' tool calls waiting
     for an answer at the top (docs/ai/tools/approving.md). The window's
     Notifications shows the same, from every workspace. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Popover from '#lib/components/Popover.svelte';
    import ApprovalCard from '#lib/editors/chat/ApprovalCard.svelte';
    import { approvals } from '#lib/editors/chat/chats.svelte.ts';
    import { engine } from './engine.svelte.ts';
    import QueueList from './QueueList.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** Runs of this workflow are marked. */
        workflow?: string | null;
    }

    let { workflow = null }: Props = $props();

    const active = $derived(engine.queue.filter((r) => r.status === 'queued' || r.status === 'running').length);

</script>

<Popover side="bottom" align="end">
    {#snippet trigger({ open })}
        <div class="qp-trigger" class:win-asking={approvals.list.length && !open}>
            <Button
                size="xs" compact
                variant={open ? 'solid' : approvals.list.length ? 'outline' : 'ghost'}
                icon={approvals.list.length ? 'lucide:shield-question' : 'lucide:list-ordered'}
                aria_label={t('Run queue')}
                tooltip={approvals.list.length ? tip(['Run queue: {n} waiting for your answer', 'Run queue: {n} waiting for your answer'], { n: approvals.list.length }) : tip('Run queue')}
            >{active ? String(active) : ''}</Button>
        </div>
    {/snippet}

    <div class="qp win-chrome">
        {#if approvals.list.length}
            <div class="qp-title">{t('Waiting for you')}</div>
            {#each approvals.list as a (a.id)}
                <ApprovalCard approval={a} source />
            {/each}
        {/if}
        <QueueList {workflow} />
    </div>
</Popover>

<style>

    .qp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        max-height:     60vh;
        overflow-y:     auto;
        margin:         calc(-1 * var(--space-sm));
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        color:          var(--colour-text-primary);
    }

    .qp-title { font-weight: var(--font-weight-semibold); }

    .qp-trigger {
        display:       inline-flex;
        border-radius: var(--control-compact-radius);
    }

</style>
