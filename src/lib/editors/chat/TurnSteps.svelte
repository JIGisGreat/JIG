<!-- Everything a turn did, for the Chat editor's sidebar
     (docs/editors/chat/chat-editor.md#sidebar-n): what the model thought, in full, what its other
     nodes wrote, then each tool call on the Timeline with its status and time, its inputs, its
     result and how it was allowed. Nodes shows what the call's run went through, as Info shows a
     run, while the engine keeps the run. -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import Button from '#lib/components/Button.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import Timeline, { type TimelineItem } from '#lib/components/Timeline.svelte';
    import RunActivity from '#lib/editors/info/RunActivity.svelte';
    import ValueView from '#lib/graph/ValueView.svelte';
    import { followEnd } from './follow-end.svelte.ts';
    import { secs, type Step } from './chats.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { toolLabel } from './tool-label.ts';

    interface Props {
        steps:     Step[];
        /** The run that did it, for each step's nodes. */
        run?:      string;
        running?:  boolean;
        thinking?: string;
        /** What nodes other than the reply's wrote, under their names. */
        written?:  string;
    }

    let { steps, run, running = false, thinking = '', written = '' }: Props = $props();

    const ANSWERS: Record<string, () => string> = {
        once: () => t('Allowed once'),
        chat: () => t('Allowed for this chat'),
        always: () => t('Always allowed'),
        deny: () => t('Denied'),
        timeout: () => t('Nobody answered in time')
    };

    // Several agents' calls are each under the agent's name, as their thinking is.
    const several = $derived(new Set(steps.map((s) => s.node)).size > 1);

    const items = $derived<TimelineItem[]>(
        steps.map((s): TimelineItem => {
            const tool = toolLabel(s);
            const label = several && s.node_label ? t('{agent}: {tool}', { agent: t.node(s.node_label), tool }) : tool;
            return {
                title: s.denied ? t('{tool} (not allowed)', { tool: label }) : label,
                date: s.duration_ms != null ? secs(s.duration_ms) : s.ok === undefined ? t('running') : undefined,
                description: errorText(s) || undefined,
                icon: s.kind === 'agent' ? 'lucide:bot' : s.kind === 'skill' ? 'lucide:book-open' : s.kind === 'workflow' ? 'lucide:workflow' : 'lucide:wrench',
                variant: s.ok === undefined ? 'info' : s.denied ? 'warning' : s.ok ? 'success' : 'error'
            };
        })
    );

    let nodes = $state<Record<string, boolean>>({});
    const key = (s: Step) => `${s.node}|${s.call}`;

</script>

<div class="ts">
    {#if thinking}
        <div class="ts-heading">{t('Thinking')}</div>
        <div class="ts-thinking" {@attach followEnd(() => thinking)}><Markdown compact source={thinking} /></div>
    {/if}
    {#if written}
        <div class="ts-heading">{t('Written on the Way')}</div>
        <div class="ts-thinking" {@attach followEnd(() => written)}><Markdown compact source={written} /></div>
    {/if}
    {#if steps.length}
        <div class="ts-heading">{t('Tools')}</div>
        <Timeline compact {items}>
            {#snippet detail(_, i)}
                {@const s = steps[i]}
                {#if s}
                    <div class="ts-detail">
                        {#if Object.keys(s.arguments ?? {}).length || s.result !== undefined || s.approval}
                            <div class="ts-values">
                                {#each Object.entries(s.arguments ?? {}) as [k, v] (k)}
                                    <div class="ts-name">{k}</div>
                                    <div class="ts-value"><ValueView value={v} /></div>
                                {/each}
                                {#if s.result !== undefined}
                                    <div class="ts-name ts-name--out">{t('→ result')}</div>
                                    <div class="ts-value"><ValueView value={s.result} /></div>
                                {/if}
                                {#if s.approval}
                                    <div class="ts-name">{t('asked')}</div>
                                    <div class="ts-value">{ANSWERS[s.approval]?.() ?? s.approval}</div>
                                {/if}
                            </div>
                        {/if}
                        {#if run && s.kind !== 'skill' && s.kind !== 'unknown'}
                            <Button size="xs" compact variant="ghost" icon={nodes[key(s)] ? 'lucide:chevron-down' : 'lucide:chevron-right'}
                                onclick={() => (nodes[key(s)] = !nodes[key(s)])}>{t('Nodes')}</Button>
                            {#if nodes[key(s)]}
                                <RunActivity {run} under={`${s.node}/${s.call}`} />
                            {/if}
                        {/if}
                    </div>
                {/if}
            {/snippet}
        </Timeline>
    {/if}
    {#if !thinking && !written && !steps.length}
        <div class="ts-hint">{running ? t('Nothing yet.') : t('Answered without thinking or tools.')}</div>
    {/if}
</div>

<style>

    .ts {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        min-width:      0;
    }

    .ts-heading {
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .ts-thinking {
        max-height:    24rem;
        overflow-y:    auto;
        padding:       var(--space-xs) var(--space-sm);
        border-inline-start:   var(--border-width-md) solid var(--colour-border-default);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
    }

    /* A code block in what the agent wrote or thought wraps, rather than scrolling sideways. */
    .ts-thinking :global(pre) {
        white-space:   pre-wrap;
        overflow-wrap: anywhere;
        overflow-x:    hidden;
    }

    /* The Timeline's items are bare `li`s, which the base layer sizes for body text. */
    .ts-detail {
        font-size:      var(--font-size-xs);
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
        gap:            var(--space-2xs);
        width:          100%;
    }

    .ts-values {
        display:               grid;
        grid-template-columns: auto 1fr;
        gap:                   var(--space-3xs) var(--space-sm);
        width:                 100%;
    }

    .ts-name        { color: var(--colour-text-secondary); }
    .ts-name--out   { color: var(--colour-feedback-success); }
    .ts-value       { min-width: 0; max-height: 16rem; overflow: auto; }
    .ts-hint        { color: var(--colour-text-tertiary); }

</style>
