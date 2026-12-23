<!-- Month (docs/editors/calendar.md#layout): the weeks, each day with the events that fit and
     "3 more", which opens that day. Everything is laid in lanes across its week, longer first,
     as Google's month is. Dragging is a `Gesture`'s: an item to another day, or across empty days
     to make an all-day event on them. -->
<script lang="ts">

    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { iso_day } from '#lib/utils/calendar.ts';
    import AgendaChip from './AgendaChip.svelte';
    import { lanes, sameDay } from './calendar.svelte.ts';
    import { itemContext } from './calendar-menus.ts';
    import type { CalendarView } from './calendar-view.svelte.ts';
    import { Gesture } from './gesture.svelte.ts';

    interface Props {
        cv: CalendarView;
    }

    let { cv }: Props = $props();

    let root: HTMLDivElement | undefined = $state();
    // svelte-ignore state_referenced_locally
    const g = new Gesture(cv, () => root);

    const per_week = $derived(cv.weekends ? 7 : 5);
    const weeks = $derived(Array.from({ length: Math.ceil(cv.range.days.length / per_week) }, (_, i) => cv.range.days.slice(i * per_week, (i + 1) * per_week)));
    const weekday = $derived(new Intl.DateTimeFormat(locale(), { weekday: 'short' }));
    const month = $derived(cv.day.getMonth());

    // How many lanes a week's row has room for, from its height.
    let row_height = $state(0);
    let lane_height = $state(20);
    const fit = $derived(Math.max(1, Math.floor((row_height - lane_height * 1.4) / lane_height)));

    function laidIn(days: Date[]) {
        const laid = lanes(cv.spans, days, true);
        const shown = laid.filter((l) => l.lane < fit - 1 || (l.lane === fit - 1 && !laid.some((o) => o.lane >= fit && o.first <= l.last && o.last >= l.first)));
        const hidden = days.map((_, i) => laid.filter((l) => l.first <= i && l.last >= i && !shown.includes(l)).length);
        return { shown, hidden };
    }

    function dblclick(e: MouseEvent) {
        const key = (e.target as HTMLElement).closest<HTMLElement>('[data-key]')?.dataset.key;
        const item = key && cv.by_key.get(key);
        if (item) return cv.open(item);
        const day = (e.target as HTMLElement).closest<HTMLElement>('[data-day]')?.dataset.day;
        if (day) cv.draft({ start: day, end: day, all_day: true }, e.clientX, e.clientY);
    }

    function context(e: MouseEvent) {
        const key = (e.target as HTMLElement).closest<HTMLElement>('[data-key]')?.dataset.key;
        const item = key && cv.by_key.get(key);
        if (item) itemContext(cv, item, e);
    }

</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
    class="mg"
    class:is-dragging={!!g.active?.moved}
    style:--mg-days={per_week}
    bind:this={root}
    onpointerdown={(e) => g.down(e)}
    onpointermove={(e) => g.move(e)}
    onpointerup={(e) => g.up(e)}
    onpointercancel={() => g.cancel()}
    ondblclick={dblclick}
    oncontextmenu={context}
>
    <div class="mg-names">
        {#each weeks[0] ?? [] as d (iso_day(d))}<div class="mg-name">{weekday.format(d)}</div>{/each}
    </div>
    <div class="mg-weeks">
        {#each weeks as week, w (iso_day(week[0]))}
            {@const { shown, hidden } = laidIn(week)}
            {#if w === 0}
                <div class="mg-measure" bind:clientHeight={lane_height} aria-hidden="true">&nbsp;</div>
            {/if}
            <div class="mg-week">
                {#if w === 0}<div class="mg-size" bind:clientHeight={row_height}></div>{/if}
                <div class="mg-cells">
                    {#each week as d, i (iso_day(d))}
                        <div class="mg-day" class:is-other={d.getMonth() !== month} data-day={iso_day(d)}>
                            <button type="button" class="mg-date" class:is-today={sameDay(d, cv.now)} data-no-press onclick={() => cv.setDisplay('day', d)}>
                                {d.getDate() === 1 ? d.toLocaleDateString(locale(), { day: 'numeric', month: 'short' }) : d.getDate()}
                            </button>
                            {#if hidden[i]}
                                <button type="button" class="mg-more" data-no-press onclick={() => cv.setDisplay('day', d)}>{t('{n} more', { n: hidden[i] })}</button>
                            {/if}
                        </div>
                    {/each}
                </div>
                <div class="mg-items">
                    {#each shown as l (l.key)}
                        {@const item = cv.by_key.get(l.key)}
                        {@const by = g.moving.has(l.key) ? g.days : 0}
                        {#if item}
                            <div class="mg-item" data-key={l.key} class:is-moving={by !== 0}
                                style:grid-column="{Math.max(1, Math.min(per_week, l.first + 1 + by))} / {Math.max(2, Math.min(per_week + 1, l.last + 2 + by))}"
                                style:grid-row={l.lane + 2}>
                                <AgendaChip {item} variant="line" selected={cv.pk.marked.has(l.key)} ontoggle={(id) => void cv.toggleTask(id)} />
                            </div>
                        {/if}
                    {/each}
                </div>
            </div>
        {/each}
    </div>
</div>

<style>

    .mg {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
        user-select:    none;
    }

    .mg.is-dragging { cursor: grabbing; }
    :global(.cg-pointing [data-key]) { pointer-events: none !important; }

    .mg-names {
        display:               grid;
        grid-template-columns: repeat(var(--mg-days), minmax(0, 1fr));
        border-bottom:         1px solid var(--colour-border-default);
    }

    .mg-name {
        padding:    var(--space-xs);
        color:      var(--colour-text-secondary);
        font-size:  var(--font-size-xs);
        text-align: center;
    }

    .mg-weeks {
        flex:           1;
        min-height:     0;
        display:        flex;
        flex-direction: column;
        position:       relative;
    }

    .mg-measure { position: absolute; visibility: hidden; font-size: var(--font-size-xs); line-height: 1.25; padding: 0.15rem 0; }

    .mg-week {
        flex:          1;
        min-height:    4rem;
        position:      relative;
        border-bottom: 1px solid var(--colour-border-default);
        overflow:      hidden;
    }

    .mg-size { position: absolute; inset: 0; pointer-events: none; }

    .mg-cells, .mg-items {
        position:              absolute;
        inset:                 0;
        display:               grid;
        grid-template-columns: repeat(var(--mg-days), minmax(0, 1fr));
    }

    .mg-items {
        grid-template-rows: 1.75rem;
        grid-auto-rows:     min-content;
        align-content:      start;
        pointer-events:     none;
    }

    .mg-item { pointer-events: auto; }

    .mg-day {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        border-inline-start:    1px solid var(--colour-border-default);
    }

    .mg-day:first-child { border-inline-start: none; }
    .mg-day.is-other { background: var(--colour-state-hover); }
    .mg-day.is-other .mg-date { color: var(--colour-text-tertiary); }

    .mg-date, .mg-more {
        border:        none;
        background:    transparent;
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-xs);
        cursor:        pointer;
        border-radius: var(--radius-full, 999px);
        padding:       0.15rem 0.4rem;
        margin-top:    0.15rem;
    }

    .mg-date.is-today { background: var(--colour-primary); color: var(--colour-text-on-primary); }
    .mg-date:hover, .mg-more:hover { background: var(--colour-state-hover); }
    .mg-date:focus-visible, .mg-more:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }
    .mg-more { margin-top: auto; margin-bottom: 0.15rem; color: var(--colour-text-secondary); font-weight: var(--font-weight-medium); }
    .mg-item { padding: 1px 0.25rem; min-width: 0; z-index: var(--z-raised); }
    .mg-item.is-moving { opacity: 0.75; z-index: calc(var(--z-raised) + 1); }

</style>
