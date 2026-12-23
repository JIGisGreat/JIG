<script lang="ts">

    import Icon from './Icon.svelte';
    import { first_weekday, weekday_names } from '#lib/utils/calendar.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';

    export interface CalendarEvent {
        date:    string;    // YYYY-MM-DD
        label:   string;
        colour?: string;
    }

    interface Props {
        year?:    number;
        month?:   number;         // 0-indexed (0 = January)
        events?:  CalendarEvent[];
        ondate?:  (date: string) => void;
    }

    const today_date = new Date();

    let {
        year   = $bindable(today_date.getFullYear()),
        month  = $bindable(today_date.getMonth()),
        events = [],
        ondate,
    }: Props = $props();

    // The week and the month's name as the locale has them.
    const first_day = $derived(first_weekday(locale()));
    const day_names = $derived(weekday_names(locale(), first_day));
    const title     = $derived(new Date(year, month).toLocaleDateString(locale(), { month: 'long', year: 'numeric' }));
    const day_label = (day: number) => new Date(year, month, day).toLocaleDateString(locale(), { month: 'long', day: 'numeric', year: 'numeric' });

    const cells = $derived(() => {
        const first_dow = (new Date(year, month, 1).getDay() - first_day + 7) % 7;
        const days_in   = new Date(year, month + 1, 0).getDate();
        const grid: (number | null)[] = [];

        for (let i = 0; i < first_dow; i++) grid.push(null);
        for (let d = 1; d <= days_in; d++) grid.push(d);
        while (grid.length % 7 !== 0) grid.push(null);

        return grid;
    });

    const event_map = $derived(() => {
        const m: Record<string, CalendarEvent[]> = {};
        for (const ev of events) {
            if (!m[ev.date]) m[ev.date] = [];
            m[ev.date].push(ev);
        }
        return m;
    });

    function fmt(day: number) {
        return `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`;
    }

    function is_today(day: number) {
        return (
            day === today_date.getDate() &&
            month === today_date.getMonth() &&
            year  === today_date.getFullYear()
        );
    }

    function prev() {
        if (month === 0) { month = 11; year--; }
        else month--;
    }

    function next() {
        if (month === 11) { month = 0; year++; }
        else month++;
    }

</script>

<div class="cv-root">
    <!-- Header nav -->
    <div class="cv-nav">
        <button class="cv-nav-btn" onclick={prev} aria-label={t('Previous month')}>
            <Icon icon="lucide:chevron-left" size="1rem" colour="currentColor" />
        </button>
        <h2 class="cv-month">{title}</h2>
        <button class="cv-nav-btn" onclick={next} aria-label={t('Next month')}>
            <Icon icon="lucide:chevron-right" size="1rem" colour="currentColor" />
        </button>
    </div>

    <!-- Day-of-week headers -->
    <div class="cv-grid cv-dow">
        {#each day_names as d}
            <div class="cv-dow-cell">{d}</div>
        {/each}
    </div>

    <!-- Day cells -->
    <div class="cv-grid cv-days">
        {#each cells() as day}
            {#if day === null}
                <div class="cv-cell cv-empty"></div>
            {:else}
                {@const date_str = fmt(day)}
                {@const day_evs  = event_map()[date_str] ?? []}
                <button
                    class="cv-cell cv-day"
                    class:cv-today={is_today(day)}
                    class:cv-has-events={day_evs.length > 0}
                    type="button"
                    aria-label={day_label(day)}
                    onclick={() => ondate?.(date_str)}
                >
                    <span class="cv-day-num">{day}</span>
                    {#if day_evs.length > 0}
                        <div class="cv-dots">
                            {#each day_evs.slice(0, 3) as ev}
                                <span
                                    class="cv-dot"
                                    style="background: {ev.colour ?? 'var(--colour-accent)'};"
                                    role="img" aria-label={ev.label} data-tooltip={ev.label}
                                ></span>
                            {/each}
                        </div>
                    {/if}
                </button>
            {/if}
        {/each}
    </div>
</div>

<style>

    .cv-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        width:          100%;
    }

    .cv-nav {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        padding:         var(--space-xs) 0;
    }

    .cv-nav-btn {
        all:             unset;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           2rem;
        height:          2rem;
        border-radius:   var(--radius-lg);
        cursor:          pointer;
        color:           var(--colour-text-secondary);
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .cv-nav-btn:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    .cv-month {
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
    }

    .cv-grid {
        display:               grid;
        grid-template-columns: repeat(7, 1fr);
        gap:                   2px;
    }

    .cv-dow-cell {
        text-align:  center;
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        padding:     var(--space-xs) 0;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .cv-cell {
        position:      relative;
        aspect-ratio:  1;
        border-radius: var(--radius-lg);
        display:       flex;
        flex-direction: column;
        align-items:   center;
        justify-content: flex-start;
        padding-top:   var(--space-xs);
        gap:           2px;
    }

    .cv-empty {
        background: transparent;
    }

    .cv-day {
        all:           unset;
        box-sizing:    border-box;
        position:      relative;
        aspect-ratio:  1;
        border-radius: var(--radius-lg);
        display:       flex;
        flex-direction: column;
        align-items:   center;
        justify-content: flex-start;
        padding-top:   var(--space-xs);
        gap:           2px;
        cursor:        pointer;
        color:         var(--colour-text-primary);
        transition:    background var(--duration-fast) var(--ease-out);
    }

    .cv-day:hover {
        background: var(--colour-state-hover);
    }

    .cv-today .cv-day-num {
        background:    var(--colour-accent);
        color:         var(--colour-bg-surface);
        width:         1.5rem;
        height:        1.5rem;
        border-radius: var(--radius-circle);
        display:       flex;
        align-items:   center;
        justify-content: center;
    }

    .cv-day-num {
        font-size:            var(--font-size-xs);
        font-variant-numeric: tabular-nums;
        line-height:          1;
    }

    .cv-dots {
        display:     flex;
        gap:         2px;
        align-items: center;
    }

    .cv-dot {
        width:         4px;
        height:        4px;
        border-radius: var(--radius-circle);
        flex-shrink:   0;
    }

</style>
