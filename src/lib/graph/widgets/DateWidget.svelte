<!-- A text input that holds a date (docs/graph/nodes/input-widgets.md#dates): a calendar button
     that picks the day, keeping a time already there, and a clock button that picks the time, on
     the day there or today, side by side over the text, which may be a date and time, so the text
     has the row. -->
<script lang="ts">

    import DatePicker from '#lib/components/DatePicker.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TimePicker from '#lib/components/TimePicker.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { iso_day, parse_day, time_of, with_time } from '#lib/utils/calendar.ts';

    interface Props {
        value:    string;
        label:    string;
        onchange: (value: string) => void;
        compact?: boolean;
    }

    let { value, label, onchange, compact = true }: Props = $props();

    const text = (e: Event) => onchange((e.currentTarget as HTMLInputElement).value);


    function pick(d: Date | undefined) {
        if (!d) return;
        const at = value.indexOf('T');
        onchange(iso_day(d) + (at >= 0 && parse_day(value) ? value.slice(at) : ''));
    }

</script>

<div class="dw">
    <div class="dw-buttons">
        <DatePicker compact icon_only aria_label={t('Choose {input}', { input: label })} value={parse_day(value)} onselect={pick} />
        <TimePicker compact icon_only aria_label={t('Choose {input} time', { input: label })} value={time_of(value)} onchange={(time) => onchange(with_time(value, time))} />
    </div>
    <TextField {compact} {label} {value} placeholder={t('YYYY-MM-DD')} oninput={text} />
</div>

<style>

    .dw {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .dw-buttons {
        display: flex;
        gap:     var(--space-3xs);
    }

    /* Each button takes half the row, on the compact controls' surface. */
    .dw-buttons > :global(*) { flex: 1; }

    .dw .dw-buttons :global(button) {
        width:      100%;
        background: var(--control-compact-bg);
    }

    .dw .dw-buttons :global(button:hover:not(:disabled)) { background: var(--control-compact-bg-hover); }

</style>
