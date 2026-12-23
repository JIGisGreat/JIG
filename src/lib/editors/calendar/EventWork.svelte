<!-- The Event editor's Links and Runs (docs/editors/event.md#layout): its links, each opening in a
     suitable editor, and the runs its automations' Calendar event triggers started, with how they
     ended, the occurrence each was for, and what each node did, as the Task editor's runs. -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { exact, relative } from '#lib/app/when.ts';
    import RunRow from '#lib/editors/info/RunRow.svelte';
    import { linkLabel, openLink } from '#lib/editors/tasks/task-links.ts';
    import { showTask } from '#lib/editors/tasks/tasks.svelte.ts';
    import { occurrenceStart, showAutomation, wall, type CalendarEvent, type EventRun } from './calendar.svelte.ts';

    interface Props {
        ev:       CalendarEvent & { runs: EventRun[] };
        open:     boolean;
        ontoggle: (open: boolean) => void;
    }

    let { ev, open, ontoggle }: Props = $props();

    const LINK_ICONS: Record<string, string> = {
        workflow: 'lucide:workflow', run: 'lucide:play', chat: 'lucide:message-square', file: 'lucide:file', task: 'lucide:square-check', url: 'lucide:link'
    };

    /** The day of the occurrence a run was for, when the series is shown. */
    function forDay(r: EventRun): string {
        if (ev.event || !ev.repeating) return '';
        const at = occurrenceStart(r.event);
        return at ? wall(at).toLocaleDateString(locale(), { weekday: 'short', day: 'numeric', month: 'short' }) : '';
    }

</script>

<CollapsibleSection title={t('Links and Runs')} description={tip('What it links to, and what its automations ran for it')} {open} {ontoggle}>
    {#if !ev.links.length && !ev.runs.length}
        <div class="ew-hint">{t('Nothing yet. An automation with a Calendar Event trigger that matches it lists its runs here.')}</div>
    {/if}
    <div class="ew-rows">
        {#each ev.links as l, i (i)}
            <div class="ew-row">
                <Icon icon={LINK_ICONS[l.kind] ?? 'lucide:link'} size="0.9rem" colour="var(--colour-text-secondary)" />
                <button type="button" class="ew-link ew-title" data-tooltip={l.target} disabled={l.kind === 'run'} onclick={() => openLink(l, (id) => void showTask(id))}>
                    <span translate="no">{linkLabel(l)}</span>
                </button>
            </div>
        {/each}
        {#each ev.runs as r, i (r.run ?? `${r.at}-${i}`)}
            <RunRow run={r.run ?? null} status={r.status}>
                <button type="button" class="ew-link ew-title" data-tooltip={tip('Open the automation')} onclick={() => void showAutomation(r.automation.id)}>
                    <span translate="no">{r.automation.name}</span>
                </button>
                {#if forDay(r)}<div class="ew-hint">{forDay(r)}</div>{/if}
                <div class="ew-hint" data-tooltip={exact(r.at)}>{relative(r.at)}</div>
                {#snippet below()}
                    {#if r.error}<div class="ew-error">{errorText(r)}</div>{/if}
                {/snippet}
            </RunRow>
        {/each}
    </div>
</CollapsibleSection>

<style>

    .ew-rows {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .ew-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
    }


    .ew-link {
        all:           unset;
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .ew-link:hover:not(:disabled) { text-decoration: underline; }
    .ew-link:disabled { cursor: default; }
    .ew-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .ew-title {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-primary);
    }

    .ew-error {
        padding-inline-start: calc(var(--space-md) + var(--space-xs));
        color:        var(--colour-feedback-error);
    }


    .ew-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

</style>
