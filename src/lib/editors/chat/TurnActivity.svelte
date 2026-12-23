<!-- A turn's status line in the conversation (docs/editors/chat/chat-editor.md#activity): while it
     runs, a few words for what the agent is doing ("Thinking…", "Using Search Records…", "Waiting
     for your approval", "Writing…") with a spinner and the time so far; when it's done, a summary
     ("Thought · used 3 tools · 12 s"), red if a step failed. Clicking it shows the turn's steps
     in the sidebar (`TurnSteps.svelte`). -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onDestroy } from 'svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { secs, type Step } from './chats.svelte.ts';

    interface Props {
        steps:        Step[];
        running?:     boolean;
        /** What's happening now, while it runs. */
        current?:     string;
        /** When it started (ms), for the time so far. */
        started?:     number;
        duration_ms?: number | null;
        /** Whether the model thought. */
        thought?:     boolean;
        /** The sidebar shows this turn. */
        shown?:       boolean;
        onshow:       () => void;
    }

    let { steps, running = false, current = '', started, duration_ms, thought = false, shown = false, onshow }: Props = $props();

    let now = $state(Date.now());
    const tick = setInterval(() => (now = Date.now()), 500);
    onDestroy(() => clearInterval(tick));

    const failed = $derived(steps.some((s) => s.ok === false && !s.denied));
    const elapsed = $derived(running && started ? secs(now - started) : duration_ms != null ? secs(duration_ms) : '');

    const summary = $derived.by(() => {
        const parts: string[] = [];
        if (thought) parts.push(t('thought'));
        const used = new Set(steps.map((s) => s.label)).size;
        if (steps.length > used) parts.push(t(['used {n} tool {times} times', 'used {n} tools {times} times'], { n: used, times: steps.length }));
        else if (steps.length) parts.push(t(['used {n} tool', 'used {n} tools'], { n: used }));
        const denied = steps.filter((s) => s.denied).length;
        if (denied) parts.push(t(['{n} not allowed', '{n} not allowed'], { n: denied }));
        if (failed) parts.push(t(['{n} failed', '{n} failed'], { n: steps.filter((s) => s.ok === false && !s.denied).length }));
        if (elapsed) parts.push(elapsed);
        const text = parts.join(' · ');
        return text ? text[0].toLocaleUpperCase(locale()) + text.slice(1) : '';
    });

</script>

{#if running || summary}
    <button type="button" class="ta" class:ta--failed={!running && failed} class:ta--shown={shown} onclick={onshow}
        data-tooltip={tip('Show the steps in the sidebar ({key})', { key: t('N', null, 'key') })}>
        {#if running}
            <Spinner size="0.8rem" />
        {:else}
            <Icon icon={failed ? 'lucide:circle-alert' : 'lucide:circle-check'} size="0.8rem" colour="currentColor" />
        {/if}
        <div class="ta-text">{running ? current || t('Thinking…') : summary}</div>
        {#if running && elapsed}<div class="ta-time">{elapsed}</div>{/if}
        <Icon icon="lucide:panel-right" size="0.8rem" colour="currentColor" />
    </button>
{/if}

<style>

    .ta {
        display:       inline-flex;
        align-items:   center;
        align-self:    flex-start;
        gap:           var(--space-2xs);
        max-width:     100%;
        padding:       var(--space-3xs) var(--space-xs);
        border:        none;
        border-radius: var(--radius-pill);
        background:    var(--colour-bg-subtle);
        color:         var(--colour-text-secondary);
        font:          inherit;
        font-size:     var(--font-size-xs);
        cursor:        pointer;
    }

    .ta:hover         { color: var(--colour-text-primary); }
    .ta:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }
    .ta--failed       { color: var(--colour-feedback-error-text); }
    .ta--shown        { box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--colour-primary) 60%, transparent); }

    .ta-text {
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .ta-time {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

</style>
