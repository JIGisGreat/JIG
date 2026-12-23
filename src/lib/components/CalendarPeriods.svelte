<!-- CalendarMonth zoomed out: a year's months or a decade's years (with the year either side,
     muted), four to a row, to pick one from. This month or year is in the accent colour, the
     picked day's marked, and those wholly outside `min` and `max` disabled. The arrow keys move
     between them, on into the next year or decade; Enter picks. -->
<script lang="ts">

    import { onMount, tick } from 'svelte';
    import { arrow_step, decade_of, period_cells, period_off, type PeriodCell } from '#lib/utils/calendar.ts';
    import { page_rtl } from '#lib/utils/popup_style.ts';
    import { locale } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        kind:     'months' | 'years';
        /** The year shown: its months, or its decade's years. */
        year:     number;
        /** The cell focused as it's drawn: the month's index, or the year. */
        start:    number;
        /** The day picked, marked. */
        value?:   Date;
        min?:     Date;
        max?:     Date;
        compact?: boolean;
        onpick:   (cell: PeriodCell) => void;
        /** Moves the year shown by this many years (one, or a decade's ten). */
        onstep:   (by: number) => void;
    }

    let { kind, year, start, value, min, max, compact = false, onpick, onstep }: Props = $props();

    let grid_el: HTMLDivElement | undefined = $state();
    const now = new Date();
    const cells = $derived(period_cells(kind, year));
    const month_name = (m: number, style: 'short' | 'long') => new Date(2000, m, 1).toLocaleDateString(locale(), { month: style });

    const label = (c: PeriodCell) => (c.month === undefined ? String(c.year) : month_name(c.month, 'short'));
    const named = (c: PeriodCell) => (c.month === undefined ? String(c.year) : `${month_name(c.month, 'long')} ${c.year}`);
    const is_now = (c: PeriodCell) => c.year === now.getFullYear() && (c.month === undefined || c.month === now.getMonth());
    const is_marked = (c: PeriodCell) => !!value && c.year === value.getFullYear() && (c.month === undefined || c.month === value.getMonth());

    async function focus(v: number) {
        await tick();
        grid_el?.querySelector<HTMLButtonElement>(`[data-value="${v}"]`)?.focus();
    }

    onMount(() => void focus(start));

    function keydown(e: KeyboardEvent, c: PeriodCell) {
        const by = arrow_step(e.key, 4, page_rtl());
        if (by === null) return;
        e.preventDefault();
        e.stopPropagation();
        if (kind === 'months') {
            const to = c.value + by;
            const years = Math.floor(to / 12);
            if (years) onstep(years);
            void focus(((to % 12) + 12) % 12);
        } else {
            const to = c.value + by;
            const off = decade_of(to) - decade_of(year);
            if (off) onstep(off);
            void focus(to);
        }
    }

</script>

<div class="cp" class:is-compact={compact} bind:this={grid_el} role="group" aria-label={kind === 'months' ? String(year) : `${decade_of(year)}–${decade_of(year) + 9}`}>
    {#each cells as c (c.value)}
        <button
            type="button"
            class="cp-cell"
            class:is-outside={c.outside}
            class:is-now={is_now(c)}
            class:is-marked={is_marked(c)}
            data-value={c.value}
            disabled={period_off(c.year, c.month, min, max)}
            aria-pressed={is_marked(c)}
            aria-label={named(c)}
            onclick={() => onpick(c)}
            onkeydown={(e) => keydown(e, c)}
        >{label(c)}</button>
    {/each}
</div>

<style>

    .cp {
        display:               grid;
        grid-template-columns: repeat(4, 1fr);
        gap:                   var(--space-2xs);
    }

    .cp-cell {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        justify-content: center;
        height:          3rem;
        border-radius:   var(--radius-md);
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        color:           var(--colour-text-primary);
        cursor:          pointer;
        transition:      background var(--duration-fast) var(--ease-out);
    }

    .cp-cell:hover:not(:disabled)   { background: var(--colour-state-hover); }
    .cp-cell:focus-visible          { box-shadow: var(--shadow-focus-ring); }
    .cp-cell.is-outside             { color: var(--colour-text-tertiary); }
    .cp-cell.is-now                 { color: var(--colour-accent); font-weight: var(--font-weight-semibold); }

    .cp-cell.is-marked,
    .cp-cell.is-marked:hover {
        background:  var(--colour-accent);
        color:       var(--colour-text-on-primary);
        font-weight: var(--font-weight-semibold);
    }

    .cp-cell:disabled { opacity: 0.3; cursor: not-allowed; }

    .is-compact .cp-cell { height: 2.25rem; font-size: var(--control-compact-font-size); border-radius: var(--radius-sm); }

</style>
