<!-- A range of days, or one day (`type="single"`): a trigger showing it, and a month to pick it
     from, with presets (Today, Last 7 days…) beside it and Apply and Cancel under it for a range. -->
<script lang="ts">

    import CalendarMonth from './CalendarMonth.svelte';
    import FormField     from './FormField.svelte';
    import Icon          from './Icon.svelte';
    import PickerPanel   from './PickerPanel.svelte';
    import PickerTrigger from './PickerTrigger.svelte';
    import { popup_below } from '#lib/utils/popup_style.ts';
    import { day_ts } from '#lib/utils/calendar.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';

    export interface DateRange {
        from?: Date;
        to?:   Date;
    }

    interface Props {
        type?:        'range' | 'single';
        label?:       string;
        helper?:      string;
        error?:       string;
        placeholder?: string;
        value?:       Date;        // single mode
        range?:       DateRange;   // range mode
        min?:         Date;
        max?:         Date;
        disabled?:    boolean;
        onchange?:    (value: Date | DateRange) => void;
    }

    let {
        type        = 'range',
        label,
        helper,
        error,
        placeholder: given_placeholder,
        value       = $bindable(),
        range       = $bindable(),
        min,
        max,
        disabled    = false,
        onchange,
    }: Props = $props();
    const placeholder = $derived(given_placeholder ?? t('Select a date'));

    const _uid      = `rp-${Math.floor(Math.random() * 1e8)}`;
    let trigger_el: HTMLButtonElement | undefined = $state();
    let open        = $state(false);
    let panel_style = $state('');

    const today = new Date();
    today.setHours(0, 0, 0, 0);

    let view_year  = $state(today.getFullYear());
    let view_month = $state(today.getMonth());

    // The range being picked, until it's applied.
    let draft_from    = $state<Date | undefined>();
    let draft_to      = $state<Date | undefined>();
    let picking       = $state<'from' | 'to'>('from');
    let hover_date    = $state<Date | undefined>();
    let active_preset = $state('');

    const PRESETS = $derived([
        { id: 'today',      label: t('Today') },
        { id: 'yesterday',  label: t('Yesterday') },
        { id: 'last-7',     label: t('Last 7 days') },
        { id: 'last-30',    label: t('Last 30 days') },
        { id: 'this-month', label: t('This month') },
        { id: 'this-year',  label: t('This year') },
        { id: 'custom',     label: t('Custom') },
    ]);

    // While the second day is picked, the range runs to the day hovered.
    const eff_to = $derived(picking === 'to' && hover_date && draft_from ? hover_date : draft_to);

    function format_date(d: Date): string {
        return d.toLocaleDateString(locale(), { month: 'long', day: 'numeric', year: 'numeric' });
    }

    function format_short(d: Date): string {
        return d.toLocaleDateString(locale(), { month: 'short', day: 'numeric' });
    }

    const trigger_label = $derived.by(() => {
        if (type === 'single') return value ? format_date(value) : null;
        if (!range?.from) return null;
        if (!range.to || day_ts(range.from) === day_ts(range.to)) return format_date(range.from);
        return `${format_short(range.from)} → ${format_short(range.to)}`;
    });

    function open_panel() {
        if (trigger_el) panel_style = popup_below(trigger_el.getBoundingClientRect(), 4, 300);
        if (type === 'range') {
            draft_from    = range?.from;
            draft_to      = range?.to;
            active_preset = '';
        } else {
            const ref = value ?? today;
            view_year  = ref.getFullYear();
            view_month = ref.getMonth();
        }
        picking    = 'from';
        hover_date = undefined;
        open       = true;
    }

    function close() {
        open       = false;
        hover_date = undefined;
    }

    function toggle(e: MouseEvent) {
        e.stopPropagation();
        if (disabled) return;
        if (open) close(); else open_panel();
    }

    function click_day(d: Date) {
        if (type === 'single') {
            value = new Date(d);
            onchange?.(value);
            close();
            return;
        }

        if (picking === 'from') {
            draft_from    = new Date(d);
            draft_to      = undefined;
            picking       = 'to';
            active_preset = 'custom';
        } else {
            if (day_ts(d) >= day_ts(draft_from!)) {
                draft_to = new Date(d);
            } else {
                draft_to   = draft_from;
                draft_from = new Date(d);
            }
            picking = 'from';
        }
    }

    function apply_preset(id: string) {
        active_preset = id;
        const now = new Date(today);

        function set(from: Date, to: Date) {
            draft_from = from;
            draft_to   = to;
            picking    = 'from';
        }

        switch (id) {
            case 'today':      set(new Date(now), new Date(now)); break;
            case 'yesterday': {
                const y = new Date(now); y.setDate(y.getDate() - 1);
                set(y, y); break;
            }
            case 'last-7': {
                const f = new Date(now); f.setDate(f.getDate() - 6);
                set(f, new Date(now)); break;
            }
            case 'last-30': {
                const f = new Date(now); f.setDate(f.getDate() - 29);
                set(f, new Date(now)); break;
            }
            case 'this-month':
                set(new Date(now.getFullYear(), now.getMonth(), 1), new Date(now)); break;
            case 'this-year':
                set(new Date(now.getFullYear(), 0, 1), new Date(now)); break;
        }

        if (id !== 'custom' && draft_from) {
            view_year  = draft_from.getFullYear();
            view_month = draft_from.getMonth();
        }
    }

    function apply() {
        const new_range: DateRange = { from: draft_from, to: draft_to ?? draft_from };
        range = new_range;
        onchange?.(new_range);
        close();
    }

    function cancel() {
        draft_from = range?.from;
        draft_to   = range?.to;
        close();
    }

</script>

<FormField {label} {helper} {error} {disabled} id={_uid}>
    <PickerTrigger
        id={_uid}
        bind:el={trigger_el}
        {open}
        error={!!error}
        {disabled}
        {label}
        icon="lucide:calendar"
        placeholder={!trigger_label}
        haspopup="dialog"
        controls="{_uid}-panel"
        onclick={toggle}
    >
        {#if type === 'range' && range?.from && range?.to}
            <span class="rp-range-label">
                <span>{format_short(range.from)}</span>
                <Icon icon="lucide:arrow-right" size="0.75rem" colour="currentColor" />
                <span>{format_short(range.to)}</span>
            </span>
        {:else}
            {trigger_label ?? placeholder}
        {/if}
    </PickerTrigger>

    {#if open}
        <PickerPanel id="{_uid}-panel" anchor={trigger_el} style={panel_style} role="dialog" aria-label={t('Date picker')} onclose={close}>
            <div class="rp-body">
                {#if type === 'range'}
                    <div class="rp-presets">
                        {#each PRESETS as preset}
                            <button
                                type="button"
                                class="preset-btn"
                                class:is-active={active_preset === preset.id}
                                onclick={() => apply_preset(preset.id)}
                            >
                                {preset.label}
                            </button>
                        {/each}
                    </div>
                {/if}

                <div class="rp-calendar">
                    <CalendarMonth
                        bind:year={view_year}
                        bind:month={view_month}
                        value={type === 'single' ? value : undefined}
                        from={type === 'range' ? draft_from : undefined}
                        to={eff_to}
                        range={type === 'range'}
                        {min}
                        {max}
                        onpick={click_day}
                        onhover={(d) => { hover_date = d && type === 'range' && picking === 'to' ? d : undefined; }}
                    />
                </div>
            </div>

            {#if type === 'range'}
                <div class="rp-actions">
                    <button class="rp-cancel" type="button" onclick={cancel}>{t('Cancel')}</button>
                    <button class="rp-apply"  type="button" onclick={apply}  disabled={!draft_from}>{t('Apply')}</button>
                </div>
            {/if}
        </PickerPanel>
    {/if}
</FormField>

<style>

    .rp-range-label {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .rp-body { display: flex; }

    /* ---- Presets ---- */

    .rp-presets {
        display:        flex;
        flex-direction: column;
        border-inline-end:   var(--border-width-sm) solid var(--colour-border-default);
        padding:        var(--space-sm) var(--space-2xs);
        min-width:      8rem;
    }

    .preset-btn {
        all:           unset;
        box-sizing:    border-box;
        display:       block;
        width:         100%;
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-md);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-xs);
        color:         var(--colour-text-secondary);
        cursor:        pointer;
        white-space:   nowrap;
        transition:    background var(--duration-fast) var(--ease-out),
                       color      var(--duration-fast) var(--ease-out);
    }

    .preset-btn:hover { background: var(--colour-state-hover); color: var(--colour-text-primary); }
    .preset-btn:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .preset-btn.is-active {
        background:  var(--colour-state-selected);
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

    .rp-calendar {
        padding: var(--space-md);
        width:   18rem;
    }

    /* ---- Actions ---- */

    .rp-actions {
        display:         flex;
        align-items:     center;
        justify-content: flex-end;
        gap:             var(--space-xs);
        padding:         var(--space-sm) var(--space-md);
        border-top:      var(--border-width-sm) solid var(--colour-border-default);
    }

    .rp-cancel,
    .rp-apply {
        all:           unset;
        box-sizing:    border-box;
        display:       inline-flex;
        align-items:   center;
        height:        2rem;
        padding:       0 var(--space-sm);
        border-radius: var(--radius-lg);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-xs);
        font-weight:   var(--font-weight-semibold);
        cursor:        pointer;
        transition:    background var(--duration-fast) var(--ease-out),
                       border-color var(--duration-fast) var(--ease-out);
    }

    .rp-cancel:focus-visible,
    .rp-apply:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .rp-cancel {
        border: var(--border-width-sm) solid var(--colour-border-default);
        color:  var(--colour-text-secondary);
    }

    .rp-cancel:hover { background: var(--colour-state-hover); border-color: var(--colour-border-strong); }

    .rp-apply {
        background: var(--colour-accent);
        color:      var(--colour-text-on-primary);
    }

    .rp-apply:hover:not(:disabled) { opacity: 0.9; }
    .rp-apply:disabled { opacity: 0.4; cursor: not-allowed; }

</style>
