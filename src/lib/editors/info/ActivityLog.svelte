<!-- Info's activity log: everything that happened, newest at the bottom, narrowed by the area's
     kinds filter and search. The same entry again and again shows once with a count, as browser
     consoles fold repeats; a run's entry opens to show what each node did
     (docs/architecture/logging.md#in-info). -->
<script lang="ts">

    import Badge from '#lib/components/Badge.svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import { engine, sourceText, type LogEntry, type LogLevel } from '#lib/app/engine.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import ValueView from '#lib/graph/ValueView.svelte';
    import { foldRepeats } from '#lib/utils/fold_repeats.ts';
    import { matches } from '#lib/utils/search.ts';
    import { FollowEnd } from './follow-end.svelte.ts';
    import RunActivity from './RunActivity.svelte';
    import { infoSpace } from './sources.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { clockTime } from './clock.ts';

    interface Props {
        area: AreaLeaf;
        /** What's shown in place of JIG's log: the security log's entries. */
        entries?: LogEntry[];
    }

    let { area, entries }: Props = $props();

    // The area never changes: Area.svelte remakes its editor per area.
    // svelte-ignore state_referenced_locally
    const space = infoSpace(area);

    const shown = $derived(
        (entries ?? engine.log).filter((e) => (space.filter === 'all' || e.level === space.filter) && matches(space.query, e.message, e.label, e.workflow?.name))
    );

    /** Entries one after another that say the same, folded into one row: the latest, and each
        time (docs/editors/info.md#repeats). A run's outcome or results never fold: each opens to
        its own. */
    const same = (a: LogEntry, b: LogEntry) =>
        !a.outcome && !a.outputs && !b.outcome && !b.outputs &&
        a.level === b.level && a.message === b.message && a.label === b.label && a.detail === b.detail &&
        by_of(a) === by_of(b) && origin_of(a) === origin_of(b);

    const rows = $derived(foldRepeats(shown, same, (e) => e.key, (e) => e.time));

    const ICONS: Record<LogLevel, string> = {
        info: 'lucide:info',
        warning: 'lucide:triangle-alert',
        error: 'lucide:circle-x',
        result: 'lucide:circle-check'
    };

    /** The node an entry is about, unless the message already names it. */
    const node_of = (e: LogEntry) => (e.label && !e.message.includes(e.label) ? e.label : null);

    /** Who did it, when a workflow did. */
    const by_of = (e: LogEntry) => (e.by?.kind === 'run' && !e.label ? e.by.text : null);

    /** What started a run, on its outcome and results: an automation, another run. */
    const origin_of = (e: LogEntry) => (e.outcome || e.level === 'result' ? sourceText(e.origin) : null);

    // Entries opened to show a run's nodes or a traceback. Not kept with the area: it's a glance.
    let expanded = $state<Record<string, boolean>>({});

    const end = new FollowEnd();
    $effect(() => {
        void rows.length;
        void rows.at(-1)?.times.length;
        end.changed();
    });
    $effect(() => end.observe());

</script>

<div class="ie nowheel" bind:this={end.list} onscroll={end.scrolled} role="log" aria-live="polite">
    <!-- Drawn only where it's in view: the engine keeps 2,000 entries, and drawn whole they slowed
         every part of the window (H45). -->
    {#if rows.length}
    <div bind:this={end.drawn}>
    <VirtualList items={rows} key={(r) => r.key}>
        {#snippet children(row)}
        {@const e = row.item}
        {@const open = expanded[row.key]}
        <div class="ie-row ie-row--{e.level}">
            <div class="ie-time">{clockTime(e.time)}</div>
            <div class="ie-icon"><Icon icon={ICONS[e.level]} size="1em" colour="currentColor" /></div>
            <div class="ie-main">
                <!-- The engine's own text isn't translated yet
                     (docs/architecture/i18n/engine.md#what-isnt-translated); what the editor adds
                     to it is. -->
                <div class="ie-message" translate={e.source === 'editor' ? undefined : 'no'}>
                    {#if row.times.length > 1}<span class="ie-count"><Badge type="count" count={row.times.length} compact /></span>{/if}
                    {e.message}
                    {#if node_of(e)}<em class="ie-node" translate="yes">· {t.node(node_of(e))}</em>{/if}
                    {#if by_of(e)}<em class="ie-node" translate="yes">{t('· by {name}', { name: by_of(e) })}</em>{/if}
                    {#if origin_of(e)}<em class="ie-node" translate="yes">{t('· from {name}', { name: origin_of(e) })}</em>{/if}
                </div>
                {#if open && row.times.length > 1}
                    <div class="ie-times">
                        {#each row.times as at, i (i)}<div>{clockTime(at)}</div>{/each}
                    </div>
                {/if}
                {#if open && e.outcome && e.run}
                    <RunActivity run={e.run} />
                {/if}
                <!-- A failed run's too: Python's own words for what its message says in JIG's. -->
                {#if open && e.detail}
                    <div class="ie-detail" translate="no">{e.detail}</div>
                {/if}
                {#if e.outputs}
                    {#if e.outputs.length}
                        <div class="ie-outputs" translate="no">
                            {#each e.outputs as o (o.id)}
                                <div class="ie-out-name">{o.name}</div>
                                <div class="ie-out-value"><ValueView value={o.value} type={o.type ?? undefined} /></div>
                            {/each}
                        </div>
                    {:else if e.no_output_node}
                        <div class="ie-quiet">{t('The workflow has no Output node, so there are no results. Add one to get a result.')}</div>
                    {:else}
                        <div class="ie-quiet">{t('The Output node has no sockets. Link something into it to get a result.')}</div>
                    {/if}
                {/if}
            </div>
            {#if (e.outcome && e.run) || e.detail || row.times.length > 1}
                <Button
                    size="xs" compact variant="ghost"
                    icon={open ? 'lucide:chevron-up' : 'lucide:chevron-down'}
                    aria_label={e.outcome ? (open ? t('Hide the nodes') : t('Show what each node did')) : e.detail ? (open ? t('Hide details') : t('Show details')) : open ? t('Hide each time') : t('Show each time')}
                    tooltip={e.outcome ? tip('What each node did') : e.detail ? tip('Details') : tip('Each time')}
                    onclick={() => (expanded[row.key] = !open)}
                />
            {/if}
        </div>
        {/snippet}
    </VirtualList>
    </div>
    {:else}
        <div class="ie-empty">
            {engine.log.length ? t('Nothing matches.') : t('Nothing has happened yet. Runs, results, saves and problems are listed here.')}
        </div>
    {/if}
</div>

<style>

    /* No scroll anchoring: the spacers above the rows drawn change as they're measured, and the
       browser moving the view for them would move it off the end. */
    .ie {
        flex:        1;
        min-height:  0;
        overflow-y:  auto;
        overflow-anchor: none;
        padding:     var(--space-2xs) 0;
        font-size:   var(--font-size-xs);
        line-height: var(--font-leading-tight);
    }

    .ie-row {
        display:               grid;
        grid-template-columns: auto auto 1fr auto;
        gap:                   var(--space-xs);
        padding:               var(--space-3xs) var(--space-sm);
    }

    .ie-row:hover { background: var(--colour-state-hover); }

    .ie-time {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    .ie-icon { padding-top: 1px; color: var(--colour-text-secondary); }
    .ie-row--warning .ie-icon { color: var(--colour-feedback-warning); }
    .ie-row--error   .ie-icon { color: var(--colour-feedback-error); }
    .ie-row--result  .ie-icon { color: var(--colour-feedback-success); }
    .ie-row--error   .ie-message { color: var(--colour-feedback-error-text); }

    .ie-main { min-width: 0; }

    .ie-message { overflow-wrap: anywhere; white-space: pre-wrap; }

    .ie-node { color: var(--colour-text-secondary); font-style: normal; }

    .ie-count { margin-inline-end: var(--space-2xs); }

    .ie-times {
        margin-top:           var(--space-2xs);
        padding-inline-start:         var(--space-xs);
        border-inline-start:          2px solid var(--colour-border-default);
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    .ie-detail {
        margin-top:    var(--space-2xs);
        padding:       var(--space-2xs) var(--space-xs);
        max-height:    16rem;
        overflow:      auto;
        white-space:   pre;
        font-family:   var(--font-family-mono);
        background:    var(--colour-bg-surface);
        border-radius: var(--radius-sm);
    }

    .ie-outputs {
        display:               grid;
        grid-template-columns: auto 1fr;
        gap:                   var(--space-2xs) var(--space-sm);
        margin-top:            var(--space-2xs);
        padding:               var(--space-2xs) var(--space-xs);
        border-inline-start:           2px solid var(--colour-feedback-success);
        background:            var(--colour-bg-surface);
        border-radius:         var(--radius-sm);
    }

    .ie-out-name  { color: var(--colour-text-secondary); }
    .ie-out-value { min-width: 0; max-height: 20rem; overflow: auto; }

    .ie-quiet,
    .ie-empty { color: var(--colour-text-secondary); }

    .ie-empty { padding: var(--space-sm); }

</style>
