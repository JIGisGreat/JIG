<!-- A month to pick a day from: the month with Previous and Next, the weekdays, and its days in a
     grid, today in the accent colour, days outside `min` and `max` disabled, a dot under each of `dotted` (the tray's days with events). It marks `value`, or
     the range `from` to `to` with the days between tinted (a range is shown without gaps between
     days). Its title, clicked, zooms out to the year's months, and again to the decade's years
     (CalendarPeriods); picking one zooms back in, as Escape does. The arrow keys move between
     days, on into the months either side. DatePicker and RangePicker show it. -->
<script lang="ts">

    import { onMount, tick } from 'svelte';
    import CalendarPeriods from './CalendarPeriods.svelte';
    import Icon from './Icon.svelte';
    import { arrow_step, day_ts, decade_of, first_weekday, get_calendar_days, weekday_names, type PeriodCell } from '#lib/utils/calendar.ts';
    import { page_rtl } from '#lib/utils/popup_style.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        year:     number;
        /** 0 to 11. */
        month:    number;
        value?:   Date;
        /** A range: its start, and its end (the day hovered while picking it). */
        from?:    Date;
        to?:      Date;
        range?:   boolean;
        min?:     Date;
        max?:     Date;
        compact?: boolean;
        /** Days with a dot under them, as `day_ts` gives them. */
        dotted?:  Set<number>;
        /** Focuses the day marked (or today, or the 1st) as it's drawn, so the keys work at once
            (a picker's panel). */
        focus?:   boolean;
        onpick:   (day: Date) => void;
        onhover?: (day: Date | undefined) => void;
    }

    let {
        year     = $bindable(),
        month    = $bindable(),
        value,
        from,
        to,
        range    = false,
        min,
        max,
        compact  = false,
        dotted,
        focus    = false,
        onpick,
        onhover,
    }: Props = $props();

    const today = day_ts(new Date());
    // The week as the locale has it: its first day and its weekdays' names.
    const first = $derived(first_weekday(locale()));
    const days  = $derived(get_calendar_days(year, month, first));
    const weekdays = $derived(weekday_names(locale(), first));
    /** Days, or zoomed out to the year's months or the decade's years. */
    let zoom = $state<'days' | 'months' | 'years'>('days');
    let grid_el: HTMLDivElement | undefined = $state();
    const title = $derived(
        zoom === 'days' ? new Date(year, month).toLocaleDateString(locale(), { month: 'long', year: 'numeric' })
        : zoom === 'months' ? String(year) : `${decade_of(year)}–${decade_of(year) + 9}`
    );

    const ends = $derived.by(() => {
        if (!from) return null;
        const a = day_ts(from), b = to ? day_ts(to) : a;
        return a <= b ? [a, b] : [b, a];
    });

    const off = (ts: number) => (min !== undefined && ts < day_ts(min)) || (max !== undefined && ts > day_ts(max));

    /** Back a page or on one: a month, a year, or a decade. */
    function step(by: number) {
        const d = new Date(year, month + by * (zoom === 'days' ? 1 : zoom === 'months' ? 12 : 120));
        year  = d.getFullYear();
        month = d.getMonth();
    }

    function zoom_out() {
        zoom = zoom === 'days' ? 'months' : 'years';
    }

    function zoom_in(cell?: PeriodCell) {
        if (cell?.month !== undefined) month = cell.month;
        if (cell) year = cell.year;
        zoom = zoom === 'years' ? 'months' : 'days';
        if (zoom === 'days') void focus_day();
    }

    /** Focuses a day of the month shown: `ts`, else the day marked, today or the 1st. */
    async function focus_day(ts?: number) {
        await tick();
        const at = (t: number | undefined) => t === undefined ? null : grid_el?.querySelector<HTMLButtonElement>(`.cm-day[data-day="${t}"]:not(.out-of-month)`);
        const marked = value ?? from;
        (at(ts) ?? at(marked && day_ts(marked)) ?? at(today) ?? grid_el?.querySelector<HTMLButtonElement>('.cm-day:not(.out-of-month)'))?.focus();
    }

    onMount(() => { if (focus) void focus_day(); });

    /** Arrows move a day or a week, on into the month before or after. */
    function day_keys(e: KeyboardEvent, day: Date) {
        const by = arrow_step(e.key, 7, page_rtl());
        if (by === null) return;
        e.preventDefault();
        e.stopPropagation();
        const to = new Date(day.getFullYear(), day.getMonth(), day.getDate() + by);
        year  = to.getFullYear();
        month = to.getMonth();
        void focus_day(day_ts(to));
    }

    /** Escape zooms back in before it closes what the calendar is in. */
    function keydown(e: KeyboardEvent) {
        if (e.key !== 'Escape' || zoom === 'days') return;
        e.preventDefault();
        e.stopPropagation();
        zoom_in();
    }

</script>

<!-- svelte-ignore a11y_no_static_element_interactions (Escape, from the buttons inside) -->
<div class="cm" class:is-compact={compact} onkeydown={keydown}>
    <div class="cm-header">
        <button class="cm-nav" type="button" onclick={() => step(-1)}
            aria-label={zoom === 'days' ? t('Previous month') : zoom === 'months' ? t('Previous year') : t('Previous decade')}>
            <Icon icon="lucide:chevron-left" size="1rem" colour="currentColor" />
        </button>
        {#if zoom === 'years'}
            <div class="cm-title">{title}</div>
        {:else}
            <button class="cm-title cm-zoom" type="button" onclick={zoom_out}
                aria-label={zoom === 'days' ? t('{month}: choose a month', { month: title }) : t('{year}: choose a year', { year: title })}>{title}</button>
        {/if}
        <button class="cm-nav" type="button" onclick={() => step(1)}
            aria-label={zoom === 'days' ? t('Next month') : zoom === 'months' ? t('Next year') : t('Next decade')}>
            <Icon icon="lucide:chevron-right" size="1rem" colour="currentColor" />
        </button>
    </div>

    {#if zoom !== 'days'}
        {#key zoom}
            <CalendarPeriods kind={zoom} {year} start={zoom === 'months' ? month : year} value={value ?? from} {min} {max} {compact}
                onpick={zoom_in} onstep={(by) => (year += by)} />
        {/key}
    {:else}
        <div class="cm-grid" class:is-range={range} bind:this={grid_el}>
            {#each weekdays as wd}
                <div class="cm-weekday">{wd}</div>
            {/each}
            {#each days as day}
                {@const ts       = day_ts(day.date)}
                {@const disabled = off(ts)}
                {@const start    = !!ends && ts === ends[0]}
                {@const end      = !!ends && ts === ends[1]}
                {@const marked   = (value !== undefined && ts === day_ts(value)) || start || end}
                <button
                    type="button"
                    class="cm-day"
                    class:out-of-month={!day.in_month}
                    class:is-today={ts === today}
                    class:is-marked={marked}
                    class:is-start={start && !end}
                    class:is-end={end && !start}
                    class:is-between={!!ends && ts > ends[0] && ts < ends[1]}
                    {disabled}
                    aria-pressed={marked}
                    data-day={ts}
                    aria-label={day.date.toLocaleDateString(locale(), { month: 'long', day: 'numeric', year: 'numeric' })}
                    onclick={() => onpick(day.date)}
                    onkeydown={(e) => day_keys(e, day.date)}
                    onmouseenter={() => onhover?.(day.date)}
                    onmouseleave={() => onhover?.(undefined)}
                >
                    <span class="cm-day-inner" class:is-dotted={dotted?.has(ts)}>{day.date.getDate()}</span>
                </button>
            {/each}
        </div>
    {/if}
</div>

<style>

    .cm-header {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        margin-bottom:   var(--space-sm);
    }

    .cm-nav {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           2rem;
        height:          2rem;
        border-radius:   var(--radius-md);
        cursor:          pointer;
        color:           var(--colour-text-secondary);
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .cm-nav:hover { background: var(--colour-state-hover); color: var(--colour-text-primary); }
    .cm-nav:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .cm-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

    /* The title that zooms out: a button that looks like the title until pointed at. */
    .cm-zoom {
        all:           unset;
        box-sizing:    border-box;
        padding:       var(--space-3xs) var(--space-xs);
        border-radius: var(--radius-md);
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
        cursor:        pointer;
        transition:    background var(--duration-fast) var(--ease-out);
    }

    .cm-zoom:hover         { background: var(--colour-state-hover); }
    .cm-zoom:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .cm-grid {
        display:               grid;
        grid-template-columns: repeat(7, 1fr);
        gap:                   var(--space-3xs);
    }

    /* A range's tint runs on from day to day. */
    .cm-grid.is-range { column-gap: 0; }

    .cm-weekday {
        display:         flex;
        align-items:     center;
        justify-content: center;
        height:          2rem;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-2xs);
        font-weight:     var(--font-weight-semibold);
        color:           var(--colour-text-tertiary);
        text-transform:  uppercase;
        letter-spacing:  0.04em;
    }

    .cm-day {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           100%;
        aspect-ratio:    1;
        cursor:          pointer;
        transition:      background var(--duration-fast) var(--ease-out);
    }

    .cm-day.is-between { background: color-mix(in srgb, var(--colour-accent) 12%, transparent); }

    /* The range's first and last days are tinted on their inner half. */
    .cm-day.is-start {
        background: linear-gradient(to right, transparent 50%, color-mix(in srgb, var(--colour-accent) 12%, transparent) 50%);
    }

    .cm-day.is-end {
        background: linear-gradient(to left, transparent 50%, color-mix(in srgb, var(--colour-accent) 12%, transparent) 50%);
    }

    /* Inner is to the left of the first day under a language written right to left. */
    .cm-day.is-start:dir(rtl) {
        background: linear-gradient(to left, transparent 50%, color-mix(in srgb, var(--colour-accent) 12%, transparent) 50%);
    }

    .cm-day.is-end:dir(rtl) {
        background: linear-gradient(to right, transparent 50%, color-mix(in srgb, var(--colour-accent) 12%, transparent) 50%);
    }

    .cm-day-inner {
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           100%;
        height:          100%;
        border-radius:   var(--radius-md);
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-xs);
        color:           var(--colour-text-primary);
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .cm-day:hover:not(:disabled) .cm-day-inner { background: var(--colour-state-hover); }

    .cm-day-inner.is-dotted { position: relative; }

    .cm-day-inner.is-dotted::after {
        content:       '';
        position:      absolute;
        bottom:        12%;
        left:          50%; /* physical: centred */
        width:         0.25rem;
        height:        0.25rem;
        margin-inline-start:   -0.125rem;
        border-radius: var(--radius-circle);
        background:    currentColor;
        opacity:       0.7;
    }
    .cm-day:focus-visible .cm-day-inner        { box-shadow: var(--shadow-focus-ring); }

    .cm-day.out-of-month .cm-day-inner { color: var(--colour-text-tertiary); opacity: 0.45; }
    .cm-day.is-today .cm-day-inner     { color: var(--colour-accent); font-weight: var(--font-weight-semibold); }

    .cm-day.is-marked .cm-day-inner,
    .cm-day.is-marked:hover .cm-day-inner {
        background:  var(--colour-accent);
        color:       var(--colour-text-on-primary);
        font-weight: var(--font-weight-semibold);
    }

    .cm-day:disabled { opacity: 0.3; cursor: not-allowed; }

    /* ---- Compact ---- */

    .is-compact .cm-header      { margin-bottom: var(--space-2xs); }
    .is-compact .cm-nav         { width: 1.5rem; height: 1.5rem; }
    .is-compact .cm-title       { font-size: var(--control-compact-font-size); }
    .is-compact .cm-weekday     { height: 1.5rem; }
    .is-compact .cm-day-inner   { font-size: var(--font-size-2xs); border-radius: var(--radius-sm); }

</style>
