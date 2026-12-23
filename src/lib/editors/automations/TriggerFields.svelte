<!-- One trigger of an automation (docs/editors/automations.md): a schedule set as once, every
     interval, or on days and times, with a cron expression under Advanced; its time zone and what
     happens when it's missed; and the next few times it runs, from the engine, to check it. Or
     start-up, which has nothing to set, a calendar event (`CalendarTriggerFields`), mail received
     (`MailTriggerFields`), a file changed (`FileTriggerFields`) or a form submitted
     (`FormTriggerFields`). -->
<script lang="ts">

    import { locale, rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Autocomplete from '#lib/components/Autocomplete.svelte';
    import Button from '#lib/components/Button.svelte';
    import CalendarTriggerFields from './CalendarTriggerFields.svelte';
    import DatePicker from '#lib/components/DatePicker.svelte';
    import FileTriggerFields from './FileTriggerFields.svelte';
    import FormTriggerFields from './FormTriggerFields.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import MailTriggerFields from './MailTriggerFields.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import TagInput from '#lib/components/TagInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TimePicker from '#lib/components/TimePicker.svelte';
    import { report } from '#lib/app/engine.svelte.ts';
    import { triggerText, type Repeat, type Trigger, type TriggerInfo } from './automations.svelte.ts';
    import { newTrigger } from './trigger-choices.ts';
    import { exact, localInput, when } from '#lib/app/when.ts';
    import { iso_day, parse_day, parse_time, time_of, with_time, zoned_input } from '#lib/utils/calendar.ts';

    interface Props {
        trigger:   TriggerInfo;
        /** The system's time zone, used when the trigger names none. */
        timezone:  string;
        disabled?: boolean;
        /** Its automation is switched off: no next runs are listed, since none will happen. */
        off?:      boolean;
        onchange:  (trigger: Trigger) => void;
        onremove:  () => void;
        /** Its changes are the window's undo steps (the sidebar's), so its tag fields leave
            Ctrl+Z to the window (`TagInput`'s); not while New Automation's form is filled in. */
        window_undo?: boolean;
    }

    let { trigger: tr, timezone, disabled = false, off = false, onchange, onremove, window_undo = false }: Props = $props();

    const REPEATS = $derived([
        { value: 'once', label: t('Once') },
        { value: 'interval', label: t('Every') },
        { value: 'days', label: t('Days') },
        { value: 'cron', label: t('Cron') }
    ]);

    const UNITS = $derived([
        { value: 'minutes', label: t('Minutes') },
        { value: 'hours', label: t('Hours') },
        { value: 'days', label: t('Days') }
    ]);

    const MISSED = $derived([
        { value: 'skip', label: t('Skip it'), description: tip('A time that passed while JIG was off is skipped') },
        { value: 'run_once', label: t('Run once at start-up'), description: tip('However many times were missed') }
    ]);

    // The weekdays from Monday (0), as the trigger keeps them, in the language's own words: a
    // letter on the button and the whole name as its tooltip. 1 January 2024 was a Monday.
    const weekdays = (weekday: 'narrow' | 'long') => {
        const f = new Intl.DateTimeFormat(locale(), { weekday });
        return Array.from({ length: 7 }, (_, i) => f.format(new Date(2024, 0, 1 + i)));
    };
    const DAYS = $derived(weekdays('narrow'));
    const DAY_NAMES = $derived(weekdays('long'));

    let zones: string[] = [];
    try {
        zones = Intl.supportedValuesOf('timeZone');
    } catch {
        zones = [];
    }
    const zone_options = zones.map((z) => ({ value: z }));

    /** The zone text names: itself in any case, or the one zone it's part of; else none. */
    function zoneFor(text: string): string | null {
        const want = text.trim().toLowerCase();
        const exact_zone = zones.find((z) => z.toLowerCase() === want);
        if (exact_zone) return exact_zone;
        const some = zones.filter((z) => z.toLowerCase().includes(want));
        return some.length === 1 ? some[0] : null;
    }

    // Text typed in the time zone field that names no zone: said, never saved as the system's.
    let zone_typed = $state<string | null>(null);
    const zone_wrong = $derived(zone_typed !== null && !!zone_typed.trim() && !zones.some((z) => z.toLowerCase() === zone_typed!.trim().toLowerCase()));

    function zoneTyped(v: string) {
        zone_typed = v;
        const found = zones.find((z) => z.toLowerCase() === v.trim().toLowerCase());
        if (!v.trim()) save({ timezone: '' });
        else if (found && found !== tr.timezone) save({ timezone: found });
    }

    /** Enter takes the zone the text names, the one suggestion left among them. */
    function zoneKey(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key !== 'Enter' || zone_typed === null) return;
        const found = zoneFor(zone_typed);
        if (!found) return;
        e.preventDefault();
        zone_typed = null;
        if (found !== tr.timezone) save({ timezone: found });  // typed whole, it's saved already
        (e.currentTarget as HTMLInputElement).blur();
    }

    /** The trigger as stored, with `changes`. */
    function save(changes: Partial<Trigger>) {
        const { text: _t, next: _n, upcoming: _u, ...stored } = tr;
        onchange({ ...stored, ...changes });
    }

    function repeat(value: string) {
        const r = value as Repeat;
        if (r === tr.repeat) return;
        // What it lacks, as Add Trigger starts it: Once an hour from now, never a time already
        // past, which would never run; both in the trigger's own time zone.
        const zone = tr.timezone || timezone;
        const fresh = newTrigger('schedule', r, zone);
        save({
            repeat: r,
            ...(r === 'once' && (!tr.at || tr.at <= zoned_input(new Date(), zone)) ? { at: fresh.at } : {}),
            ...(r === 'interval' && !tr.start ? { start: fresh.start, every: tr.every ?? 1, unit: tr.unit ?? 'hours' } : {}),
            ...(r === 'days' && !tr.times?.length ? { days: fresh.days, times: fresh.times } : {}),
            ...(r === 'cron' && !tr.cron ? { cron: fresh.cron } : {})
        });
    }

    function toggleDay(d: number) {
        const days = new Set(tr.days ?? []);
        if (days.has(d)) days.delete(d);
        else days.add(d);
        save({ days: [...days].sort() });
    }

    function times(tags: string[]) {
        const good: string[] = [];
        for (const tag of tags) {
            const at = parse_time(tag);
            if (at) good.push(at);
            else report('warning', rpt("“{time}” isn't a time. Use hours and minutes, such as 08:00 or 17:30.", { time: tag }), {}, 4000);
        }
        save({ times: good });
    }

    // A date and time kept as `YYYY-MM-DDTHH:MM`: its day from the calendar, keeping its time (or
    // now's), and its time from the time picker, keeping its day (or today).
    const withDay = (v: string | null | undefined, d: Date) => with_time(iso_day(d), time_of(v) || time_of(localInput()));
    const withTime = (v: string | null | undefined, time: string) => with_time(v, time || '00:00');

    const text = (e: Event) => (e.currentTarget as HTMLInputElement).value;
    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<div class="tf" inert={disabled}>
    <div class="tf-head">
        <div class="tf-icon"><Icon icon={tr.kind === 'startup' ? 'lucide:power' : tr.kind === 'calendar_event' ? 'lucide:calendar' : tr.kind === 'mail_received' ? 'lucide:mail' : tr.kind === 'file_changed' ? 'lucide:folder-sync' : tr.kind === 'form_submitted' ? 'lucide:send' : 'lucide:clock'} size="0.9rem" colour="currentColor" /></div>
        <div class="tf-text" data-tooltip={triggerText(tr)}>{triggerText(tr)}</div>
        <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Remove trigger')} tooltip={tip('Remove this trigger')} onclick={onremove} />
    </div>

    {#if tr.kind === 'startup'}
        <div class="tf-note">{t('Runs each time JIG starts.')}</div>
    {:else if tr.kind === 'calendar_event'}
        <CalendarTriggerFields trigger={tr} missed={MISSED} onchange={save} />
    {:else if tr.kind === 'mail_received'}
        <MailTriggerFields trigger={tr} {window_undo} onchange={save} />
    {:else if tr.kind === 'file_changed'}
        <FileTriggerFields trigger={tr} onchange={save} />
    {:else if tr.kind === 'form_submitted'}
        <FormTriggerFields trigger={tr} onchange={save} />
    {:else}
        <SegmentedControl compact options={REPEATS} value={tr.repeat ?? 'days'} onchange={repeat} />

        {#if tr.repeat === 'once'}
            <div class="tf-when">
                <div class="tf-grow"><DatePicker compact label={t('At')} value={parse_day(tr.at)} onselect={(d) => d && save({ at: withDay(tr.at, d) })} /></div>
                <div class="tf-clock"><TimePicker compact aria_label={t('At time')} value={time_of(tr.at)} onchange={(v) => save({ at: withTime(tr.at, v) })} onkeydown={(e) => e.stopPropagation()} /></div>
            </div>
        {:else if tr.repeat === 'interval'}
            <div class="tf-row">
                <NumberField compact integer label={t('Every')} min={1} soft_max={60} value={tr.every ?? 1} onchange={(v) => save({ every: Math.max(1, Math.round(v)) })} />
                <Select compact aria_label={t('Unit')} options={UNITS} value={tr.unit ?? 'hours'} onchange={(o) => o && save({ unit: o.value as Trigger['unit'] })} />
            </div>
            <div class="tf-when">
                <div class="tf-grow"><DatePicker compact label={t('From')} placeholder={t('Now')} value={parse_day(tr.start)} onselect={(d) => d && save({ start: withDay(tr.start, d) })} /></div>
                <div class="tf-clock"><TimePicker compact aria_label={t('From time')} value={time_of(tr.start)} onchange={(v) => save({ start: v || tr.start ? withTime(tr.start, v) : null })} onkeydown={(e) => e.stopPropagation()} /></div>
            </div>
        {:else if tr.repeat === 'cron'}
            <TextField compact label={t('Cron')} placeholder="0 8 * * 1-5" value={tr.cron ?? ''} onchange={(e) => save({ cron: text(e).trim() })} onkeydown={stop} />
            <div class="tf-note">{t('Minute, hour, day of the month, month and day of the week, as in cron.')}</div>
        {:else}
            <div class="tf-days" role="group" aria-label={t('Days of the week')}>
                {#each DAYS as d, i (i)}
                    <Button
                        size="xs" compact
                        variant={tr.days?.includes(i) ? 'solid' : 'ghost'}
                        aria_label={DAY_NAMES[i]}
                        tooltip={DAY_NAMES[i]}
                        onclick={() => toggleDay(i)}
                    >{d}</Button>
                {/each}
            </div>
            <TagInput compact {window_undo} label={t('At')} placeholder="08:00" value={tr.times ?? []} onchange={times} />
        {/if}

        <Autocomplete
            compact
            toggle
            label={t('Time zone')}
            placeholder={timezone ? t('System ({zone})', { zone: timezone }) : t('System')}
            options={zone_options}
            value={tr.timezone ?? ''}
            error={zone_wrong ? t("That isn't a time zone, so it's not saved: pick one from the list.") : undefined}
            onselect={() => (zone_typed = null)}
            onchange={zoneTyped}
            onkeydown={zoneKey}
        />
        <Select compact label={t('If missed')} options={MISSED} value={tr.missed ?? 'skip'} onchange={(o) => o && save({ missed: o.value as Trigger['missed'] })} />

        {#if off}
            <!-- The sidebar says it's disabled. -->
        {:else if tr.upcoming?.length}
            <div class="tf-next">
                <div class="tf-next-head">{t('Next runs')}</div>
                {#each tr.upcoming as at (at)}
                    <div class="tf-time" data-tooltip={exact(at)}>{when(at)}</div>
                {/each}
            </div>
        {:else}
            <div class="tf-note">{t("It won't run again.")}</div>
        {/if}
    {/if}
</div>

<style>

    .tf {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        var(--space-xs);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-md);
        background:     var(--colour-bg-base);
    }

    .tf-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .tf-icon { display: flex; color: var(--colour-text-tertiary); }

    .tf-text {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-weight:   var(--font-weight-semibold);
    }

    .tf-row {
        display:               grid;
        grid-template-columns: 1fr 1fr;
        gap:                   var(--space-2xs);
    }

    .tf-when {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .tf-grow  { flex: 1; min-width: 0; }
    .tf-clock { width: 4.5rem; flex-shrink: 0; }

    .tf-days {
        display:               grid;
        /* minmax(0, …): seven days share a narrow sidebar's width rather than overflow it. */
        grid-template-columns: repeat(7, minmax(0, 1fr));
        gap:                   2px;
    }

    .tf-days :global(.btn) {
        width:          100%;
        min-width:      0;
        padding-inline: 0;
    }

    .tf-note { color: var(--colour-text-tertiary); }

    .tf-next {
        display:        flex;
        flex-direction: column;
        gap:            2px;
        padding-top:    var(--space-3xs);
    }

    .tf-next-head { color: var(--colour-text-secondary); }

    .tf-time {
        color:       var(--colour-text-secondary);
        font-family: var(--font-family-mono);
        font-size:   var(--font-size-xs);
    }

</style>
