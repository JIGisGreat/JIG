<!-- A day: a trigger showing it, and a month to pick it from, its title clicked for the year's
     months and then the decade's years (CalendarMonth); the day picked, or today, is focused as it
     opens, so the arrow keys move from it. `icon_only` is just a calendar button beside a field
     that holds the date as text (the Calendar's Go to a Day), and its panel isn't compact: away
     from the field's row, there's room for a larger month. -->
<script lang="ts">

    import CalendarMonth from './CalendarMonth.svelte';
    import FormField     from './FormField.svelte';
    import PickerPanel   from './PickerPanel.svelte';
    import PickerTrigger from './PickerTrigger.svelte';
    import { popup_below } from '#lib/utils/popup_style.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        label?:       string;
        helper?:      string;
        error?:       string;
        placeholder?: string;
        value?:       Date;
        min?:         Date;
        max?:         Date;
        disabled?:    boolean;
        /** Dense single row with the label inside the trigger (node editors, panels, widgets);
            messages become a tooltip. */
        compact?:     boolean;
        /** Accessible name when there's no visible label. */
        aria_label?:  string;
        /** Only a calendar button, beside a field that holds the date as text (a node's date
            input); `aria_label` names it. */
        icon_only?:   boolean;
        onselect?:    (date: Date | undefined) => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?: string;
    }

    let {
        surface,
        label,
        helper,
        error,
        placeholder,
        value       = $bindable(),
        min,
        max,
        disabled    = false,
        compact     = false,
        aria_label,
        icon_only   = false,
        onselect,
    }: Props = $props();

    const _uid      = `dp-${Math.floor(Math.random() * 1e8)}`;
    let trigger_el: HTMLButtonElement | undefined = $state();
    let open        = $state(false);
    let panel_style = $state('');

    let view_year  = $state(new Date().getFullYear());
    let view_month = $state(new Date().getMonth());

    /** The panel's look: compact only beside a compact field, not under a lone button. */
    const small = $derived(compact && !icon_only);

    function open_panel() {
        if (trigger_el) panel_style = popup_below(trigger_el.getBoundingClientRect(), 4, small ? 280 : 380);
        const ref = value ?? new Date();
        view_year  = ref.getFullYear();
        view_month = ref.getMonth();
        open = true;
    }

    function toggle(e: MouseEvent) {
        e.stopPropagation();
        if (disabled) return;
        if (open) open = false; else open_panel();
    }

    function pick(d: Date) {
        value = new Date(d);
        onselect?.(value);
        open = false;
    }

    function format_date(d: Date): string {
        return d.toLocaleDateString(locale(), { month: compact ? 'short' : 'long', day: 'numeric', year: 'numeric' });
    }

    const shown = $derived(value ? format_date(value) : (placeholder ?? t('Select a date')));

</script>

<FormField {label} {helper} {error} {disabled} {compact} fit={icon_only} id={_uid}>
    <PickerTrigger
        {surface}
        id={_uid}
        bind:el={trigger_el}
        {open}
        error={!!error}
        {disabled}
        {compact}
        {label}
        {icon_only}
        icon="lucide:calendar"
        chevron={compact ? 'lucide:calendar' : 'lucide:chevron-down'}
        placeholder={!value}
        haspopup="dialog"
        controls="{_uid}-panel"
        aria_label={icon_only ? aria_label : compact && label ? t('{label}: {value}', { label, value: shown }) : aria_label}
        onclick={toggle}
    >{shown}</PickerTrigger>

    {#if open}
        <PickerPanel
            id="{_uid}-panel"
            anchor={trigger_el}
            style="{panel_style};width:{small ? 16 : 20}rem;padding:var(--space-{small ? 'xs' : 'md'})"
            compact={small}
            role="dialog"
            aria-label={t('Date picker')}
            onclose={() => (open = false)}
        >
            <CalendarMonth bind:year={view_year} bind:month={view_month} {value} {min} {max} compact={small} focus
                onpick={pick} />
        </PickerPanel>
    {/if}
</FormField>
