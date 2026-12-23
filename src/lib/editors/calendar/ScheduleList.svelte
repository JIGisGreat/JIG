<!-- Schedule (docs/editors/calendar.md#layout): the days with something on them, from the day
     shown on, more as it's scrolled to its end, in the design system's VirtualList. Search's
     results are drawn the same way, by the day each starts. -->
<script lang="ts">

    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { iso_day } from '#lib/utils/calendar.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import AgendaChip from './AgendaChip.svelte';
    import { sameDay, wall, type AgendaItem } from './calendar.svelte.ts';
    import { itemContext } from './calendar-menus.ts';
    import { keyOf, type CalendarView } from './calendar-view.svelte.ts';

    interface Props {
        cv: CalendarView;
        /** Search's results rather than the days from the day shown. */
        results?: AgendaItem[] | null;
    }

    let { cv, results = null }: Props = $props();

    type Row = { kind: 'day'; day: string } | { kind: 'item'; day: string; item: AgendaItem };

    const days = $derived.by((): [string, AgendaItem[]][] => {
        if (!results) return cv.scheduleDays;
        const by = new Map<string, AgendaItem[]>();
        for (const i of results) {
            const day = (i.all_day ? i.start : i.start_at).slice(0, 10);
            if (!by.has(day)) by.set(day, []);
            by.get(day)!.push(i);
        }
        return [...by];
    });
    const rows = $derived(days.flatMap(([day, items]): Row[] => [{ kind: 'day', day }, ...items.map((item) => ({ kind: 'item' as const, day, item }))]));
    const heading = $derived(new Intl.DateTimeFormat(locale(), { weekday: 'short', day: 'numeric', month: 'long', year: 'numeric' }));

    function press(e: MouseEvent, i: AgendaItem) {
        if ((e.target as HTMLElement).closest('.ac-check')) return;
        cv.click(e, keyOf(i));
        if (!e.ctrlKey && !e.metaKey && !e.shiftKey) cv.card = { key: keyOf(i), draft: null, x: e.clientX, y: e.clientY };
    }

    // More days once the end is in view.
    const more = (el: HTMLElement) => {
        const seen = new IntersectionObserver((entries) => {
            if (entries.some((x) => x.isIntersecting) && cv.more < 24) {
                cv.more += 1;
                void cv.load();
            }
        });
        seen.observe(el);
        return () => seen.disconnect();
    };

</script>

<div class="sl">
    {#if rows.length}
        <VirtualList items={rows} key={(r) => (r.kind === 'day' ? `d:${r.day}` : `${r.day}:${keyOf(r.item)}`)} estimate={36}>
            {#snippet children(r: Row)}
                {#if r.kind === 'day'}
                    <div class="sl-day" class:is-today={sameDay(wall(r.day), cv.now)}>{heading.format(wall(r.day))}</div>
                {:else}
                    <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
                    <div class="sl-item" onclick={(e) => press(e, r.item)} ondblclick={() => cv.open(r.item)} oncontextmenu={(e) => itemContext(cv, r.item, e)}>
                        <AgendaChip item={r.item} variant="row" selected={cv.pk.marked.has(keyOf(r.item))} ontoggle={(id) => void cv.toggleTask(id)} />
                    </div>
                {/if}
            {/snippet}
        </VirtualList>
    {:else if cv.loaded || results}
        <div class="sl-empty">
            <Icon icon={results ? 'lucide:search-x' : 'lucide:calendar-check'} size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{results ? t('Nothing found in the calendars shown.') : t('Nothing on from {day}.', { day: heading.format(cv.range.start) })}</div>
        </div>
    {/if}
    {#if !results && cv.loaded}
        <div class="sl-more" {@attach more}>
            <Button size="xs" compact variant="ghost" onclick={() => { cv.more += 1; void cv.load(); }}>{t('Show More')}</Button>
            <div class="sl-hint">{t('Up to {day}', { day: heading.format(new Date(cv.fetch_end.getTime() - 86_400_000)) })}</div>
        </div>
    {/if}
</div>

<style>

    .sl {
        flex:       1;
        min-height: 0;
        overflow-y: auto;
        padding:    0 var(--space-sm) var(--space-sm);
    }

    .sl-day {
        position:      sticky;
        top:           0;
        z-index:       var(--z-raised);
        padding:       var(--space-sm) var(--space-xs) var(--space-xs);
        background:    var(--colour-bg-base);
        border-bottom: 1px solid var(--colour-border-default);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-medium);
    }

    .sl-day.is-today { color: var(--colour-primary); }
    .sl-item { padding: 1px 0; }

    .sl-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        margin:         var(--space-xl) auto;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .sl-more {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-2xs);
        padding:        var(--space-md);
    }

    .sl-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
