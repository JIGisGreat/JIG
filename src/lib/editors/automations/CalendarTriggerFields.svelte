<!-- A Calendar event trigger's fields (docs/communication/calendar/reminders.md#the-event-trigger): the
     calendars it takes (any when none are chosen), text its events' titles hold, how many minutes
     before or after their start or end it fires, and what happens when it's missed. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import MultiSelect from '#lib/components/MultiSelect.svelte';
    import NumberField from '#lib/components/NumberField.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { calendars, loadCalendars } from '#lib/editors/calendar/calendar.svelte.ts';
    import type { Trigger, TriggerInfo } from './automations.svelte.ts';

    interface Props {
        trigger:  TriggerInfo;
        /** What a missed time does, as schedules offer it. */
        missed:   { value: string; label: string; description?: string }[];
        onchange: (changes: Partial<Trigger>) => void;
    }

    let { trigger: tr, missed, onchange }: Props = $props();

    $effect(() => {
        if (!calendars.loaded) void loadCalendars();
    });

    const options = $derived(calendars.list.map((c) => ({ value: c.id, label: c.name })));

    // Minutes from the event's start or end, before when negative: the field holds how many, and
    // the choice which side of which edge.
    const WHEN = $derived([
        { value: 'before:start', label: t('Before it starts') },
        { value: 'after:start', label: t('After it starts') },
        { value: 'before:end', label: t('Before it ends') },
        { value: 'after:end', label: t('After it ends') }
    ]);
    const offset = $derived(tr.offset ?? 0);
    const side = $derived(`${offset < 0 ? 'before' : 'after'}:${tr.at === 'end' ? 'end' : 'start'}`);

    function minutes(n: number) {
        const m = Math.max(0, Math.round(n));
        onchange({ offset: side.startsWith('before') ? -m : m });
    }

    function when(value: string) {
        const [dir, edge] = value.split(':');
        const m = Math.abs(offset);
        onchange({ at: edge, offset: dir === 'before' ? -m : m });
    }

    const stop = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<MultiSelect compact label={t('Calendars')} placeholder={t('Any')} {options} value={tr.calendars ?? []} onchange={(v) => onchange({ calendars: v })} />
<TextField
    compact
    label={t('Title has')}
    placeholder={t('Any')}
    helper={tip('Only events whose title holds this text; any when empty')}
    value={tr.match ?? ''}
    onchange={(e) => onchange({ match: (e.currentTarget as HTMLInputElement).value })}
    onkeydown={stop}
/>
<div class="ct-row">
    <NumberField compact integer label={t('Minutes')} min={0} soft_max={120} value={Math.abs(offset)} onchange={minutes} />
    <Select compact aria_label={t('When')} options={WHEN} value={side} onchange={(o) => o && when(o.value)} />
</div>
<Select compact label={t('If missed')} options={missed} value={tr.missed ?? 'skip'} onchange={(o) => o && onchange({ missed: o.value as Trigger['missed'] })} />
<div class="ct-note">{t('Each occurrence runs it once. Its coming runs show in the Calendar editor.')}</div>

<style>

    .ct-row {
        display:               grid;
        grid-template-columns: 1fr 1.4fr;
        gap:                   var(--space-2xs);
    }

    .ct-note { color: var(--colour-text-tertiary); }

</style>
