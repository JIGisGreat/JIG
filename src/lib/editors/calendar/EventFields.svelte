<!-- An event's fields (docs/editors/calendar.md#sidebar), each saved as it's changed, an undo step:
     the Calendar editor's sidebar for an event, and the Event editor's (N) without the description,
     attendees and history its body shows (`full` off). A subscribed calendar's events are shown,
     not changed, as are those of an account's calendar its server lets only be read; one changed
     here and not yet sent to its server says Not Synced. -->
<script lang="ts">

    import { engineText } from '#lib/app/errors.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { iso_day, time_of } from '#lib/utils/calendar.ts';
    import Button from '#lib/components/Button.svelte';
    import DatePicker from '#lib/components/DatePicker.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Select from '#lib/components/Select.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TimePicker from '#lib/components/TimePicker.svelte';
    import { relative } from '#lib/app/when.ts';
    import { calendarColour, findCalendar, minutesBetween, shifted, wall, writable, type CalendarEvent, type EventFields } from './calendar.svelte.ts';
    import { CUSTOM, NONE, repeatChoices } from './repeat.ts';

    interface Props {
        ev:     CalendarEvent;
        /** Save a change, as one undo step `name`. */
        onsave: (fields: EventFields, name: string) => void;
        /** The description, attendees and history too: not in the Event editor, whose body shows them. */
        full?:  boolean;
    }

    let { ev, onsave, full = true }: Props = $props();

    const locked = $derived(!!findCalendar(ev.calendar)?.read_only);

    const save = (fields: EventFields, name: string) => onsave(fields, name);
    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter' && (e.currentTarget as HTMLElement).tagName === 'INPUT') (e.currentTarget as HTMLInputElement).blur();
    };
    const changed = (field: 'title' | 'location' | 'description' | 'url', name: string) => (e: Event) => {
        if (text(e) !== ev[field]) save({ [field]: text(e) }, name);
    };

    // ── When ─────────────────────────────────────────────────────────────────

    /** A new start keeps how long it lasts, as Google's does. */
    function setStart(start: string) {
        if (start === ev.start) return;
        const end = ev.all_day ? shifted(ev.end, minutesBetween(`${ev.start.slice(0, 10)}T00:00`, `${start.slice(0, 10)}T00:00`)) : shifted(start, minutesBetween(ev.start, ev.end));
        save({ start, end }, t('Change Event Time'));
    }

    function setEnd(end: string) {
        if (end === ev.end) return;
        if (end < ev.start) return;
        save({ end }, t('Change Event Time'));
    }

    function setAllDay(on: boolean) {
        if (on === ev.all_day) return;
        const day = ev.start.slice(0, 10), last = ev.end.slice(0, 10);
        save(on ? { start: day, end: last } : { start: `${day}T09:00`, end: `${day}T10:00` }, t('Change Event Time'));
    }

    const at = (date: Date | undefined, time: string) => (date ? (time ? `${iso_day(date)}T${time}` : iso_day(date)) : '');
    const zones = $derived.by(() => {
        const all = (Intl as unknown as { supportedValuesOf?: (k: string) => string[] }).supportedValuesOf?.('timeZone') ?? [];
        const list = !all.includes(ev.zone) && ev.zone ? [ev.zone, ...all] : all;
        return list.map((z) => ({ value: z, label: z.replaceAll('_', ' ') }));
    });

    // ── Repeat (Google's choices) ────────────────────────────────────────────

    const repeats = $derived(repeatChoices(ev.start, locale()));
    let custom = $state(false);
    const repeat_value = $derived(custom || (ev.repeat && !repeats.some((r) => r.value === ev.repeat)) ? CUSTOM : ev.repeat || NONE);

    function setRepeat(v: string | undefined) {
        if (v === CUSTOM) return void (custom = true);
        custom = false;
        const rule = v === NONE ? '' : v;
        if (rule !== undefined && rule !== ev.repeat) save({ repeat: rule }, t('Change Repeat'));
    }

    function setReminders(e: Event) {
        const got = text(e).split(/[\s,]+/).filter(Boolean).map(Number).filter((n) => Number.isInteger(n) && n >= 0);
        if (JSON.stringify(got) !== JSON.stringify(ev.reminders)) save({ reminders: got }, t('Change Reminders'));
    }

    const options = $derived(writable().map((c) => ({ value: c.id, label: c.name, icon: 'lucide:circle', icon_colour: calendarColour(c) })));

</script>

{#key ev.id}
    <div class="es">
        <div data-field="title"><TextField compact label={t('Title')} value={ev.title} disabled={locked} onchange={changed('title', t('Rename Event'))} onkeydown={stop} /></div>
        {#if ev.not_synced}
            <div class="es-hint es-unsynced" data-tooltip={tip('Changed here and not yet sent to its server; it’s tried again until it goes')}><Icon icon="lucide:cloud-off" size="0.8rem" colour="currentColor" /> {t('Not Synced')}</div>
        {/if}
        {#if locked && findCalendar(ev.calendar)?.kind === 'account'}
            <div class="es-hint"><Icon icon="lucide:lock" size="0.8rem" colour="currentColor" /> {t('Its server lets this calendar only be read.')}</div>
        {:else if locked}
            <div class="es-hint"><Icon icon="lucide:rss" size="0.8rem" colour="currentColor" /> {t('A subscribed calendar’s events are changed where it comes from.')}</div>
        {:else}
            <div data-field="calendar"><Select compact label={t('Calendar')} {options} value={ev.calendar} onchange={(o) => o && o.value !== ev.calendar && save({ calendar: o.value }, t('Move to Calendar'))} /></div>
        {/if}
        <Switch compact label={t('All Day')} checked={ev.all_day} disabled={locked} onchange={setAllDay} />
        <div class="es-pair">
            <div data-field="start"><DatePicker compact label={t('Start')} value={wall(ev.start)} disabled={locked} onselect={(d) => d && setStart(at(d, time_of(ev.start)))} /></div>
            {#if !ev.all_day}<TimePicker compact aria_label={t('Start time')} value={time_of(ev.start)} disabled={locked} onchange={(v) => v && setStart(`${ev.start.slice(0, 10)}T${v}`)} />{/if}
        </div>
        <div class="es-pair">
            <DatePicker compact label={t('End')} value={wall(ev.end)} disabled={locked} onselect={(d) => d && setEnd(at(d, time_of(ev.end)))} />
            {#if !ev.all_day}<TimePicker compact aria_label={t('End time')} value={time_of(ev.end)} disabled={locked} onchange={(v) => v && setEnd(`${ev.end.slice(0, 10)}T${v}`)} />{/if}
        </div>
        {#if !ev.all_day}
            <Select compact search label={t('Time Zone')} options={zones} value={ev.zone} disabled={locked} onchange={(o) => o && o.value !== ev.zone && save({ zone: o.value }, t('Change Time Zone'))} />
        {/if}
        <div data-field="repeat"><Select compact label={t('Repeat')} options={repeats} value={repeat_value} disabled={locked} onchange={(o) => setRepeat(o?.value)} /></div>
        {#if repeat_value === CUSTOM}
            <TextField compact label={t('Rule')} value={ev.repeat ?? ''} disabled={locked} placeholder={t('An RRULE, as FREQ=WEEKLY;INTERVAL=2')}
                onchange={(e) => text(e) !== (ev.repeat ?? '') && save({ repeat: text(e) }, t('Change Repeat'))} onkeydown={stop} />
        {/if}
        <TextField compact label={t('Reminders')} value={ev.reminders.join(', ')} disabled={locked} placeholder={t('Minutes before, as 10, 60')} onchange={setReminders} onkeydown={stop} />
        <div data-field="location"><TextField compact label={t('Location')} value={ev.location} disabled={locked} onchange={changed('location', t('Change Location'))} onkeydown={stop} /></div>
        {#if full}<TextArea compact label={t('Description')} value={ev.description} disabled={locked} rows={4} onchange={changed('description', t('Change Description'))} />{/if}
        <div data-field="busy"><Select compact label={t('Show As')} disabled={locked} value={ev.busy ? 'busy' : 'free'}
            options={[{ value: 'busy', label: t('Busy') }, { value: 'free', label: t('Free') }]}
            onchange={(o) => o && (o.value === 'busy') !== ev.busy && save({ busy: o.value === 'busy' }, t('Change Busy or Free'))} /></div>
        <div data-field="status"><Select compact label={t('Status')} disabled={locked} value={ev.status}
            options={[{ value: 'confirmed', label: t('Confirmed') }, { value: 'tentative', label: t('Tentative') }, { value: 'cancelled', label: t('Cancelled') }]}
            onchange={(o) => o && o.value !== ev.status && save({ status: o.value as CalendarEvent['status'] }, t('Change Status'))} /></div>
        <TextField compact label={t('Web Address')} value={ev.url} disabled={locked} onchange={changed('url', t('Change Web Address'))} onkeydown={stop} />

        {#if ev.links.length}
            <div class="es-heading">{t('Links')}</div>
            {#each ev.links as l, i (i)}
                <div class="es-line">
                    <Icon icon="lucide:link" size="0.8rem" colour="currentColor" />
                    <div class="es-grow" translate="no">{l.label || l.target}</div>
                    {#if !locked}
                        <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={tip('Remove the link')}
                            onclick={() => save({ links: ev.links.filter((_, n) => n !== i) }, t('Remove Link'))} />
                    {/if}
                </div>
            {/each}
        {/if}
        {#if full && (ev.organizer || ev.attendees.length)}
            <div class="es-heading">{t('Attendees')}</div>
            {#each [...(ev.organizer ? [ev.organizer] : []), ...ev.attendees] as a, i (i)}
                <div class="es-line" translate="no"><Icon icon="lucide:user" size="0.8rem" colour="currentColor" /><div class="es-grow">{a.name || a.email}</div></div>
            {/each}
        {/if}
        {#if full && ev.history.length}
            <div class="es-heading">{t('History')}</div>
            {#each ev.history as h, i (i)}
                <div class="es-change"><div>{engineText(h.text, h.said, t.engine)}</div><div class="es-hint">{h.by?.text ? t('{who} · {when}', { who: h.by.text === 'you' ? t('You') : h.by.text, when: relative(h.at) }) : relative(h.at)}</div></div>
            {/each}
        {/if}
    </div>
{/key}

<style>

    .es {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
    }

    .es-pair { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: var(--space-xs); }
    .es-pair:not(:has(> :nth-child(2))) { grid-template-columns: minmax(0, 1fr); }
    .es-pair > [data-field] { min-width: 0; }

    .es-heading {
        margin-top:  var(--space-sm);
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-medium);
    }

    .es-line { display: flex; align-items: center; gap: var(--space-xs); font-size: var(--font-size-sm); }
    .es-grow { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .es-change { font-size: var(--font-size-sm); }
    .es-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
