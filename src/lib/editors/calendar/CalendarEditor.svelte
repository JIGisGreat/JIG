<!-- The Calendar editor (docs/editors/calendar.md): everything dated in one place, as Google
     Calendar shows it. The calendars on the left (T), the days in the middle as Day, Week, Days,
     Month or Schedule, and the selected event's fields in the sidebar (N). Its state is a
     CalendarView (`calendar-view.svelte.ts`), and its menus and keys are in `calendar-menus.ts`. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import IconDialog from '#lib/app/IconDialog.svelte';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import DatePicker from '#lib/components/DatePicker.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import { loadAutomations } from '#lib/editors/automations/automations.svelte.ts';
    import { loadTasks } from '#lib/editors/tasks/tasks.svelte.ts';
    import { iso_day } from '#lib/utils/calendar.ts';
    import CalendarsPanel from './CalendarsPanel.svelte';
    import EventCard from './EventCard.svelte';
    import EventSidebar from './EventSidebar.svelte';
    import MonthGrid from './MonthGrid.svelte';
    import ScheduleList from './ScheduleList.svelte';
    import TimeGrid from './TimeGrid.svelte';
    import WhichDialog from './WhichDialog.svelte';
    import { findCalendar, loadCalendars, syncCalendar, updateCalendar } from './calendar.svelte.ts';
    import { DISPLAYS, eventMenu, keydown, newAtCentre, viewMenu } from './calendar-menus.ts';
    import { CalendarView } from './calendar-view.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const cv = new CalendarView(area);
    const { space } = cv;

    // Opened, its accounts' calendars shown are synced, quietly: what goes wrong is on the
    // calendar's row (docs/communication/calendar.md#syncing).
    void loadCalendars().then(() => {
        for (const c of cv.scoped) if (c.kind === 'account' && !space.hidden.includes(c.id)) void syncCalendar(c.id, true);
    });
    void loadTasks();
    void loadAutomations();

    // What's on the days shown, asked again when they change, and as what's on them changes.
    $effect(() => {
        void [iso_day(cv.range.start), iso_day(cv.fetch_end)];
        untrack(() => void cv.load());
    });
    $effect(() => cv.follow());

    // An event selected here is the window's active event, which Event editors show
    // (docs/editors/event.md#which-event-it-shows): when the selection changes, not each time
    // what's shown is asked for again.
    $effect(() => {
        const key = space.selected;
        if (key?.startsWith('e:')) untrack(() => { layout.activeEvent = key.slice(2); });
    });

    // Search, a moment after typing settles, over the calendars shown.
    $effect(() => {
        void [space.query, space.hidden.length, cv.scoped.length];
        const tk = setTimeout(() => untrack(() => void cv.search()), 250);
        return () => clearTimeout(tk);
    });

    // The line at now and Today move on while the editor is open.
    $effect(() => {
        const tk = setInterval(() => { cv.now = new Date(); }, 60000);
        return () => clearInterval(tk);
    });

    let search_box: HTMLDivElement | undefined = $state();
    const focusSearch = () => search_box?.querySelector('input')?.focus();
    const searching = $derived(!!space.query.trim());
    const icon_calendar = $derived(cv.icon_for ? findCalendar(cv.icon_for) : undefined);

</script>

<svelte:window onkeydown={(e) => keydown(cv, e, focusSearch)} />

<AreaHeader {area} menus={() => [
    { id: 'event', label: t('Event'), items: () => eventMenu(cv) },
    { id: 'view', label: t('View'), items: () => viewMenu(cv) }
]}>
    {#snippet left()}
        <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('New event ({key})', { key: t('C', null, 'key') })} onclick={() => newAtCentre(cv)}>{t('New')}</Button>
    {/snippet}
    {#snippet centre()}
        <div class="ce-tools">
            <Button size="xs" compact variant="ghost" tooltip={tip('Go to today ({key})', { key: t('Home', null, 'key') })} onclick={() => cv.today()}>{t('Today')}</Button>
            <Button size="xs" compact variant="ghost" icon="lucide:chevron-left" tooltip={tip('Previous ({key})', { key: t('K', null, 'key') })} onclick={() => cv.step(-1)} />
            <Button size="xs" compact variant="ghost" icon="lucide:chevron-right" tooltip={tip('Next ({key})', { key: t('J', null, 'key') })} onclick={() => cv.step(1)} />
            <div class="ce-title">{cv.title}</div>
            <DatePicker compact icon_only aria_label={t('Go to a day')} value={cv.day} onselect={(d) => d && cv.goTo(d)} />
            <div class="ce-search" bind:this={search_box}>
                <SearchInput compact aria_label={t('Search events')} bind:value={space.query} />
            </div>
        </div>
    {/snippet}
    {#snippet right()}
        <SegmentedControl compact icon_only options={DISPLAYS.map((d) => ({ value: d.value, label: d.label(), icon: d.icon }))} value={cv.display} onchange={(v) => cv.setDisplay(v as typeof cv.display)} />
        <HeaderToggles
            toolbar={{ shown: space.calendars, onclick: () => (space.calendars = !space.calendars), label: t('Calendars'), tooltip: tip('Calendars ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="ce">
    {#if space.calendars}
        <EditorToolbar {area} width="15rem" label={t('Calendars')}>
            <CalendarsPanel {cv} />
        </EditorToolbar>
    {/if}
    <div class="ce-main" role="region" aria-label={t('Calendar')}>
        {#if searching}
            <ScheduleList {cv} results={cv.results ?? []} />
        {:else if cv.display === 'month'}
            <MonthGrid {cv} />
        {:else if cv.display === 'schedule'}
            <ScheduleList {cv} />
        {:else}
            <TimeGrid {cv} />
        {/if}
    </div>
    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'event', label: t('Event'), icon: 'lucide:calendar-check' }]} onclose={() => (space.sidebar = false)}>
            <EventSidebar {cv} />
        </EditorSidebar>
    {/if}
</div>

{#if cv.card}
    <EventCard {cv} />
{/if}
{#if cv.asking}
    {@const ask = cv.asking}
    <WhichDialog verb={ask.verb} onanswer={(w) => { ask.resolve(w); cv.asking = null; }} />
{/if}
{#if icon_calendar}
    <IconDialog
        title={t('Calendar Icon')}
        icon={icon_calendar.icon ?? ''}
        colour=""
        none={t('No Icon')}
        onchange={(icon) => void updateCalendar(icon_calendar.id, { icon: icon || null }, t('Change Calendar Icon'))}
        onclose={() => (cv.icon_for = null)}
    />
{/if}

<style>

    .ce {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ce-main {
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .ce-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .ce-title {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-weight:   var(--font-weight-medium);
    }

    .ce-search { min-width: 8rem; }

</style>
