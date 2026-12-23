<!-- The Event editor (docs/editors/event.md), editor type `event`: one event, with what the Calendar
     editor's sidebar can't show: its description formatted, who's coming and what they answered,
     a series' coming occurrences, its links and the runs its automations started for it, and its
     history. It shows the active event, as the Task editor shows the active task, unless it keeps
     its own (the pin); its sidebar is the event's fields (`EventFields`). Its sections are
     `EventDescription`, `EventOccurrences` and `EventWork`. -->
<script lang="ts">

    import { engineText } from '#lib/app/errors.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { untrack } from 'svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { editInSidebar } from '#lib/app/edit-in-sidebar.ts';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { regionLook } from '#lib/app/interface.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import { exact, relative } from '#lib/app/when.ts';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Timeline, { type TimelineItem } from '#lib/components/Timeline.svelte';
    import { iso_day } from '#lib/utils/calendar.ts';
    import EventAttendees from './EventAttendees.svelte';
    import EventDescription from './EventDescription.svelte';
    import EventFields from './EventFields.svelte';
    import EventOccurrences from './EventOccurrences.svelte';
    import EventWork from './EventWork.svelte';
    import WhichDialog from './WhichDialog.svelte';
    import {
        addDays, agenda, calendarColour, changeEvent, createEvent, deleteEvent, findCalendar, getEvent, loadCalendars, onAgendaChange,
        newEvent as makeEvent, whenText, type CalendarEvent, type EventFields as Fields, type EventRun, type Which
    } from './calendar.svelte.ts';
    import { eventShown, eventSpace, setEventSection } from './event-space.ts';
    import { showInCalendar } from './reminders.svelte.ts';
    import { repeatText } from './repeat.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = eventSpace(area);

    void loadCalendars();

    // ── The event shown ──────────────────────────────────────────────────────

    const id = $derived(eventShown(area));
    let ev = $state.raw<(CalendarEvent & { runs: EventRun[] }) | null>(null);
    let loaded = $state(false);
    let asked = 0;

    async function load(want: string | null) {
        const n = ++asked;
        const got = want ? await getEvent(want) : null;
        if (n !== asked) return;
        ev = got;
        loaded = true;
    }

    $effect(() => {
        const want = id;
        untrack(() => void load(want));
        return onAgendaChange(() => void load(want));
    });

    /** Show another event here: the pinned one changes, or the active one does. */
    function go(next: string | null) {
        if (space.pinned) space.event = next;
        else layout.activeEvent = next;
    }

    function pin() {
        space.pinned = !space.pinned;
        space.event = space.pinned ? (ev?.id ?? id) : null;
    }

    const calendar = $derived(ev ? findCalendar(ev.calendar) : undefined);
    const locked = $derived(!ev || !!calendar?.read_only);
    /** What the page shows, clicked, is edited in the sidebar. */
    const edit = editInSidebar(() => area, () => (space.sidebar = true));
    const section = (name: string) => ({ open: !space.closed.includes(name), ontoggle: (open: boolean) => setEventSection(space, name, open) });

    // ── Changing it ──────────────────────────────────────────────────────────

    /** A repeating event's change or delete waiting for This, Following or All. */
    let asking = $state<{ verb: 'change' | 'delete'; resolve: (w: Which | null) => void } | null>(null);
    const ask = (verb: 'change' | 'delete') => new Promise<Which | null>((resolve) => (asking = { verb, resolve }));

    async function change(fields: Fields, name: string) {
        if (!ev) return;
        const next = await changeEvent(ev, fields, name, ask);
        if (next && next !== ev.id) go(next);
        else if (next) await load(next);
    }

    let description: EventDescription | undefined = $state();

    async function remove() {
        if (!ev) return;
        const which = ev.event ? await ask('delete') : undefined;
        if (which === null) return;
        if (await deleteEvent(ev, which)) await load(id);
    }

    /** New Event: the next hour of today, an hour long, in this event's calendar if it can take one. */
    async function newEvent() {
        const made = await makeEvent(calendar && !calendar.read_only ? calendar.id : undefined);
        if (made) go(made.id);
    }

    async function duplicate() {
        if (!ev) return;
        const { title, description: text, location, start, end, all_day, zone, repeat, reminders, busy, status, url, calendar: cal, links } = ev;
        const made = await createEvent({ title, description: text, location, start, end, all_day, zone, repeat, reminders, busy, status, url, calendar: cal, links }, t('Duplicate Event'));
        if (made) go(made.id);
    }

    // ── Header ───────────────────────────────────────────────────────────────

    /** The browser: the next two weeks' events. */
    let coming = $state.raw<CalendarEvent[]>([]);
    async function browse() {
        const today = new Date();
        const got = await agenda(iso_day(today), iso_day(addDays(today, 14)));
        coming = (got ?? []).filter((i): i is { kind: 'event' } & CalendarEvent => i.kind === 'event');
    }

    /** The next two weeks' events under their days, in order. */
    const browse_menu = (): BrowserMenu => ({
        create: [{ id: 'new', label: t('New Event'), icon: 'lucide:plus', description: tip('An event in the calendar of the one shown'), onclick: () => void newEvent() }],
        recent: [],
        all: coming.map((e): BrowserEntry => ({
            id: e.id,
            label: e.title || t('(No title)'),
            description: whenText(e, locale()),
            icon: 'lucide:calendar',
            group: new Date(e.all_day ? `${e.start.slice(0, 10)}T00:00` : e.start_at).toLocaleDateString(locale(), { weekday: 'long', day: 'numeric', month: 'long' }),
            checked: e.id === ev?.id,
            onclick: () => go(e.id)
        })),
        empty: t('Nothing in the next two weeks')
    });

    const event_menu = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Event'), icon: 'lucide:plus', onclick: () => void newEvent() },
        { id: 'duplicate', label: t('Duplicate'), icon: 'lucide:copy', separator: true, disabled: !ev || locked, onclick: () => void duplicate() },
        { id: 'description', label: t('Edit Description'), icon: 'lucide:pencil', disabled: !ev || locked, onclick: () => void description?.edit() },
        { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: !ev || locked, onclick: () => void remove() }
    ];

    const view_menu = (): MenuButtonItem[] => [
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'pin', label: t('Keep This Event Here'), icon: 'lucide:pin', checked: space.pinned, disabled: !ev && !space.pinned, description: tip('Choosing an event in a Calendar editor leaves this area as it is'), onclick: pin },
        ...(onWall() ? [] : [{ id: 'calendar', label: t('Show in Calendar'), icon: 'lucide:calendar', separator: true, disabled: !ev, onclick: () => ev && void showInCalendar({ event: ev.id, start: ev.start, calendar: ev.calendar }) }]),
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', onclick: () => void load(id) },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        if (e.key.toLowerCase() !== 'n') return;
        space.sidebar = !space.sidebar;
        e.preventDefault();
    }

    // ── What it shows ────────────────────────────────────────────────────────

    const STATUSES = { confirmed: () => t('Confirmed'), tentative: () => t('Tentative'), cancelled: () => t('Cancelled') };

    const who = (by?: { kind?: string; text?: string }) => (by?.text === 'you' ? t('You') : (by?.text ?? 'JIG'));
    const history = $derived<TimelineItem[]>((ev?.history ?? []).map((h) => ({
        title: engineText(h.text, h.said, t.engine),
        date: t('{who} · {when}', { who: who(h.by), when: relative(h.at) }),
        description: exact(h.at),
        icon: h.by?.kind === 'run' ? 'lucide:workflow' : 'lucide:user'
    })));

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [
    { id: 'event', label: t('Event'), items: event_menu },
    { id: 'view', label: t('View'), items: view_menu }
]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:calendar-check"
            noun={t('event')}
            heading={t('Events')}
            browser={browse_menu}
            onbrowse={() => void browse()}
            name={ev ? ev.title || t('(No title)') : undefined}
            placeholder={t('No event')}
            onrename={locked ? undefined : (name) => void change({ title: name }, t('Rename Event'))}
            onnew={() => void newEvent()}
            pin={{ pinned: !!space.pinned, disabled: !ev && !space.pinned, onclick: pin, label: t('Keep this event here'), tooltip: space.pinned ? tip('Kept here: choosing an event in a Calendar editor leaves this area') : tip('Keep this event here, whatever event is chosen elsewhere') }}
        />
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar), tooltip: tip('Sidebar: its fields ({key})', { key: t('N', null, 'key') }) }}
        />
    {/snippet}
</AreaHeader>

<div class="ee" style={regionLook(area)}>
    <div class="ee-main nowheel" role="region" aria-label={t('Event')}>
        {#if ev}
            <div class="ee-page">
                <div class="ee-path" translate="no">
                    <div class="ee-swatch" style:background={calendarColour(calendar)}></div>
                    {#if calendar?.account_name}<div>{calendar.account_name}</div><Icon icon="lucide:chevron-right" size="0.75rem" colour="currentColor" />{/if}
                    <div {@attach edit('calendar', locked)}>{calendar?.name ?? t('A calendar')}</div>
                    {#if ev.event}<Icon icon="lucide:chevron-right" size="0.75rem" colour="currentColor" /><button type="button" class="ee-link" onclick={() => ev?.event && go(ev.event)}>{t('The series')}</button>{/if}
                </div>

                <div class="ee-title" class:is-struck={ev.status === 'cancelled'} role="heading" aria-level="2" translate="no"><span {@attach edit('title', locked)}>{ev.title || t('(No title)')}</span></div>

                <div class="ee-facts">
                    <div class="ee-fact" {@attach edit('start', locked)}><Icon icon="lucide:clock" size="0.85rem" colour="currentColor" />{whenText(ev, locale())}</div>
                    {#if ev.repeating}<div class="ee-fact" {@attach edit('repeat', locked)}><Icon icon="lucide:repeat" size="0.85rem" colour="currentColor" />{repeatText(ev.repeat, ev.planned ?? ev.start, locale())}</div>{/if}
                    {#if ev.location}<div class="ee-fact" translate="no" {@attach edit('location', locked)}><Icon icon="lucide:map-pin" size="0.85rem" colour="currentColor" />{ev.location}</div>{/if}
                    <div class="ee-fact" {@attach edit('busy', locked)}><Icon icon={ev.busy ? 'lucide:circle' : 'lucide:circle-dashed'} size="0.85rem" colour="currentColor" />{ev.busy ? t('Busy') : t('Free')}</div>
                    <div class="ee-fact" class:is-warning={ev.status !== 'confirmed'} {@attach edit('status', locked)}>{STATUSES[ev.status]?.() ?? ev.status}</div>
                    {#if ev.not_synced}<div class="ee-fact is-warning" data-tooltip={tip('Changed here and not yet sent to its server; it’s tried again until it goes')}><Icon icon="lucide:cloud-off" size="0.85rem" colour="currentColor" />{t('Not Synced')}</div>{/if}
                    {#if locked}<div class="ee-fact"><Icon icon="lucide:lock" size="0.85rem" colour="currentColor" />{calendar?.kind === 'subscribed' ? t('Subscribed: changed where it comes from') : t('Its server lets it only be read')}</div>{/if}
                    {#if ev.url}<a class="ee-fact ee-web" href={ev.url} target="_blank" rel="noopener noreferrer"><Icon icon="lucide:external-link" size="0.85rem" colour="currentColor" />{t('Web address')}</a>{/if}
                </div>

                <EventDescription bind:this={description} {ev} {locked} {...section('description')} onsave={(text) => void change({ description: text }, t('Change Description'))} />

                {#if ev.organizer || ev.attendees.length}
                    <EventAttendees {ev} {...section('attendees')} />
                {/if}

                {#if ev.repeating}
                    <EventOccurrences {ev} {...section('occurrences')} ongo={go} />
                {/if}

                <EventWork {ev} {...section('work')} />

                <CollapsibleSection title={t('History')} description={tip('Who changed what, and when')} {...section('history')}>
                    <Timeline compact items={history} />
                </CollapsibleSection>
            </div>
        {:else if loaded}
            <div class="ee-empty">
                <Icon icon="lucide:calendar-check" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{id ? t('The event shown here is gone.') : t('No event chosen.')}</div>
                <div class="ee-hint">{t('Choose an event in a Calendar editor and it shows here, or double-click one to open it. Its description, attendees, occurrences, runs and history are here, its fields in the sidebar.')}</div>
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'event', label: t('Event'), icon: 'lucide:calendar-check' }]} onclose={() => (space.sidebar = false)}>
            {#if ev}
                {#key ev.id}<EventFields {ev} full={false} onsave={(fields, name) => void change(fields, name)} />{/key}
            {:else}
                <div class="esb-empty">{t('No event chosen.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

{#if asking}
    {@const a = asking}
    <WhichDialog verb={a.verb} onanswer={(w) => { a.resolve(w); asking = null; }} />
{/if}

<style>

    .ee {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ee-main {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-md);
    }

    .ee-page {
        display:         flex;
        flex-direction:  column;
        gap:             var(--space-md);
        width:           100%;
        max-width:       46rem;
        margin:          0 auto;
        padding:         var(--space-md);
        min-width:       0;
        border-radius:   var(--radius-md);
        background:      color-mix(in srgb, var(--colour-bg-surface) var(--region-opacity), transparent);
        backdrop-filter: blur(var(--region-blur));
        font-size:       var(--font-size-xs);
    }

    .ee-path {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-2xs);
        color:       var(--colour-text-tertiary);
    }

    .ee-swatch { width: 0.65rem; height: 0.65rem; border-radius: var(--radius-sm); }

    .ee-title {
        margin-top:    calc(-1 * var(--space-xs));
        font-size:     var(--font-size-lg);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
        overflow-wrap: anywhere;
    }

    .ee-title.is-struck { color: var(--colour-text-tertiary); text-decoration: line-through; }

    .ee-facts {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-xs) var(--space-md);
        color:     var(--colour-text-secondary);
    }

    .ee-fact {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .ee-fact.is-warning { color: var(--colour-feedback-warning); }
    .ee-web { color: var(--colour-text-secondary); text-decoration: none; }
    .ee-web:hover { text-decoration: underline; }

    .ee-link {
        all:           unset;
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .ee-link:hover { text-decoration: underline; }
    .ee-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .ee-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

    .ee-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      28rem;
        margin:         var(--space-xl) auto;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .ee-empty .ee-hint { font-size: var(--font-size-xs); flex-shrink: 1; }

</style>
