<!-- The Event editor's Occurrences (docs/editors/event.md#layout): a repeating event's next ones,
     from today, through List Events' Event (`occurrencesOf`); cancelled and moved ones marked,
     the one shown too, each showing that occurrence here. -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { untrack } from 'svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { iso_day } from '#lib/utils/calendar.ts';
    import { addDays, occurrencesOf, onAgendaChange, whenText, type CalendarEvent } from './calendar.svelte.ts';

    interface Props {
        ev:       CalendarEvent;
        open:     boolean;
        ontoggle: (open: boolean) => void;
        ongo:     (id: string) => void;
    }

    let { ev, open, ontoggle, ongo }: Props = $props();

    // How many are listed, and how far ahead they're looked for.
    const SHOWN = 8;
    const AHEAD = 366;

    const series = $derived(ev.event ?? ev.id);
    let list = $state.raw<CalendarEvent[]>([]);
    let asked = 0;

    async function load(id: string) {
        const n = ++asked;
        const today = new Date();
        const got = await occurrencesOf(id, iso_day(today), iso_day(addDays(today, AHEAD)));
        if (n === asked) list = got.slice(0, SHOWN);
    }

    $effect(() => {
        const id = series;
        untrack(() => void load(id));
        return onAgendaChange(() => void load(id));
    });

    const moved = (o: CalendarEvent) => !!o.planned && o.planned.slice(0, 16) !== o.start.slice(0, 16);

</script>

<CollapsibleSection title={t('Occurrences')} description={tip('The next ones, from today')} {open} {ontoggle}>
    {#if !list.length}
        <div class="eo-hint">{t('None to come in the next year.')}</div>
    {/if}
    <div class="eo-rows">
        {#each list as o (o.id)}
            <button type="button" class="eo-row" class:is-shown={o.id === ev.id} onclick={() => ongo(o.id)}>
                <Icon icon={o.status === 'cancelled' ? 'lucide:calendar-x' : moved(o) ? 'lucide:calendar-clock' : 'lucide:calendar'} size="0.85rem" colour="currentColor" />
                <div class="eo-when" class:is-struck={o.status === 'cancelled'}>{whenText(o, locale())}</div>
                {#if o.status === 'cancelled'}<div class="eo-hint">{t('Cancelled')}</div>
                {:else if moved(o)}<div class="eo-hint">{t('Moved')}</div>{/if}
                {#if o.id === ev.id}<div class="eo-hint">{t('Shown')}</div>{/if}
            </button>
        {/each}
    </div>
</CollapsibleSection>

<style>

    .eo-rows {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .eo-row {
        all:           unset;
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        min-height:    var(--control-compact-height);
        padding:       0 var(--space-2xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-secondary);
        cursor:        pointer;
    }

    .eo-row:hover { background: var(--colour-state-hover); }
    .eo-row:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .eo-row.is-shown { color: var(--colour-text-primary); font-weight: var(--font-weight-medium); }

    .eo-when { flex: 1; min-width: 0; }
    .eo-when.is-struck { text-decoration: line-through; }

    .eo-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

</style>
