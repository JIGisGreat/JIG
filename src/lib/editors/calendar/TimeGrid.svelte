<!-- Day, Week and Days (docs/editors/calendar.md#layout): the days' names, an all-day row with
     all-day events, tasks due on a day at no time and anything a day long or more, then the
     hours, with a line at now; it opens scrolled to the morning. Events at the same time sit side
     by side (`placeTimed`). Dragging is a `Gesture`'s. -->
<script lang="ts">

    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { iso_day } from '#lib/utils/calendar.ts';
    import AgendaChip from './AgendaChip.svelte';
    import { lanes, placeTimed, sameDay } from './calendar.svelte.ts';
    import { itemContext } from './calendar-menus.ts';
    import type { CalendarView } from './calendar-view.svelte.ts';
    import { Gesture } from './gesture.svelte.ts';

    interface Props {
        cv: CalendarView;
    }

    let { cv }: Props = $props();

    let root: HTMLDivElement | undefined = $state();
    let scroller: HTMLDivElement | undefined = $state();
    // svelte-ignore state_referenced_locally
    const g = new Gesture(cv, () => root);

    const days = $derived(cv.range.days);
    const timed = $derived(placeTimed(cv.spans, days));
    const laid = $derived(lanes(cv.spans, days));
    const lane_count = $derived(Math.max(1, ...laid.map((l) => l.lane + 1)));
    const weekday = $derived(new Intl.DateTimeFormat(locale(), { weekday: 'short' }));
    const hour = $derived(new Intl.DateTimeFormat(locale(), { hour: 'numeric' }));
    const now_minute = $derived(cv.now.getHours() * 60 + cv.now.getMinutes());

    // Opens scrolled to the morning.
    $effect(() => {
        if (scroller) scroller.scrollTop = (scroller.scrollHeight / 24) * 7;
    });

    /** Where a piece is drawn while it's dragged: moved, or with its end moved. */
    function shift(key: string, day: number): { top: number; bottom: number; day: number } | null {
        if (!g.moving.has(key)) return null;
        const resize = g.active?.kind === 'resize';
        return { top: resize ? 0 : g.minutes, bottom: g.minutes, day: resize ? day : day + g.days };
    }

    function dblclick(e: MouseEvent) {
        const key = (e.target as HTMLElement).closest<HTMLElement>('[data-key]')?.dataset.key;
        const item = key && cv.by_key.get(key);
        if (item) return cv.open(item);
        const col = (e.target as HTMLElement).closest<HTMLElement>('[data-day]');
        if (!col) return;
        const day = col.dataset.day!;
        if (col.dataset.timed === undefined) return cv.draft({ start: day, end: day, all_day: true }, e.clientX, e.clientY);
        const r = col.getBoundingClientRect();
        const m = Math.floor((((e.clientY - r.top) / r.height) * 1440) / 30) * 30;
        const at = (n: number) => `${day}T${String(Math.floor(n / 60) % 24).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`;
        cv.draft({ start: at(m), end: m + 60 >= 1440 ? `${day}T23:59` : at(m + 60), all_day: false }, e.clientX, e.clientY);
    }

    function context(e: MouseEvent) {
        const key = (e.target as HTMLElement).closest<HTMLElement>('[data-key]')?.dataset.key;
        const item = key && cv.by_key.get(key);
        if (item) itemContext(cv, item, e);
    }

</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
    class="tg"
    class:is-dragging={!!g.active?.moved}
    style:--tg-days={days.length}
    bind:this={root}
    onpointerdown={(e) => g.down(e)}
    onpointermove={(e) => g.move(e)}
    onpointerup={(e) => g.up(e)}
    onpointercancel={() => g.cancel()}
    ondblclick={dblclick}
    oncontextmenu={context}
>
    <div class="tg-row tg-head">
        <div class="tg-gutter"></div>
        {#each days as d (iso_day(d))}
            <div class="tg-day-name" class:is-today={sameDay(d, cv.now)}>
                <div class="tg-weekday">{weekday.format(d)}</div>
                <button type="button" class="tg-date" data-no-press onclick={() => cv.setDisplay('day', d)}>{d.getDate()}</button>
            </div>
        {/each}
    </div>
    <div class="tg-row tg-allday">
        <div class="tg-gutter tg-allday-label">{t('All day')}</div>
        <div class="tg-allday-days" style:--tg-lanes={lane_count}>
            {#each days as d, i (iso_day(d))}
                <div class="tg-allday-cell" data-day={iso_day(d)} style:grid-column={i + 1}></div>
            {/each}
            {#each laid as l (l.key)}
                {@const item = cv.by_key.get(l.key)}
                {@const by = g.moving.has(l.key) && g.active?.kind === 'move' ? g.days : 0}
                {#if item}
                    <div class="tg-allday-item" data-key={l.key} class:is-moving={by !== 0} style:grid-column="{Math.max(1, Math.min(days.length, l.first + 1 + by))} / {Math.max(2, Math.min(days.length + 1, l.last + 2 + by))}" style:grid-row={l.lane + 1}>
                        <AgendaChip {item} variant="line" selected={cv.pk.marked.has(l.key)} ontoggle={(id) => void cv.toggleTask(id)} />
                    </div>
                {/if}
            {/each}
        </div>
    </div>
    <div class="tg-scroll" bind:this={scroller}>
        <div class="tg-body">
            <div class="tg-gutter tg-hours">
                {#each { length: 23 } as _, h (h)}
                    <div class="tg-hour-label" style:top="{((h + 1) / 24) * 100}%">{hour.format(new Date(2026, 0, 1, h + 1))}</div>
                {/each}
            </div>
            {#each days as d, i (iso_day(d))}
                <div class="tg-col" data-day={iso_day(d)} data-timed>
                    {#if sameDay(d, cv.now)}
                        <div class="tg-now" style:top="{(now_minute / 1440) * 100}%"></div>
                    {/if}
                    {#if g.active?.kind === 'create' && g.active.moved && g.active.from.minute !== null && g.active.to.minute !== null && g.active.from.day === iso_day(d)}
                        {@const a = Math.min(g.active.from.minute, g.active.to.minute)}
                        {@const b = Math.max(g.active.from.minute, g.active.to.minute, a + 15)}
                        <div class="tg-ghost" style:top="{(a / 1440) * 100}%" style:height="{((b - a) / 1440) * 100}%"></div>
                    {/if}
                </div>
            {/each}
            <div class="tg-items">
                {#each timed as p (`${p.key}@${p.day}`)}
                    {@const item = cv.by_key.get(p.key)}
                    {@const s = shift(p.key, p.day)}
                    {@const day = s ? Math.max(0, Math.min(days.length - 1, s.day)) : p.day}
                    {@const top = p.top + (s?.top ?? 0)}
                    {@const bottom = Math.max(top + 15, p.bottom + (s?.bottom ?? 0))}
                    {#if item}
                        <div
                            class="tg-item"
                            data-key={p.key}
                            class:is-moving={!!s}
                            style:top="{(top / 1440) * 100}%"
                            style:height="{((bottom - top) / 1440) * 100}%"
                            style:inset-inline-start="calc({day} * 100% / var(--tg-days) + {p.col} * (100% / var(--tg-days) - 0.5rem) / {p.cols})"
                            style:width="calc((100% / var(--tg-days) - 0.5rem) / {p.cols})"
                        >
                            <AgendaChip {item} variant="block" selected={cv.pk.marked.has(p.key)} ontoggle={(id) => void cv.toggleTask(id)} />
                            {#if item.kind === 'event' && !item.all_day}<div class="cg-resize"></div>{/if}
                        </div>
                    {/if}
                {/each}
            </div>
        </div>
    </div>
</div>

<style>

    .tg {
        --tg-hour:      3rem;
        --tg-gutter:    3.5rem;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
        user-select:    none;
    }

    .tg.is-dragging { cursor: grabbing; }
    :global(.cg-pointing [data-key]) { pointer-events: none !important; }

    .tg-row { display: flex; flex-shrink: 0; border-bottom: 1px solid var(--colour-border-default); }
    .tg-gutter { flex: 0 0 var(--tg-gutter); }

    .tg-day-name {
        flex:           1;
        min-width:      0;
        display:        flex;
        flex-direction: column;
        align-items:    center;
        padding:        var(--space-xs) 0;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-xs);
    }

    .tg-date {
        min-width:     1.9rem;
        height:        1.9rem;
        border:        none;
        border-radius: 50%;
        background:    transparent;
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-lg);
        cursor:        pointer;
    }

    .tg-date:hover { background: var(--colour-state-hover); }
    .tg-date:focus-visible { box-shadow: var(--shadow-focus-ring); outline: none; }
    .tg-day-name.is-today { color: var(--colour-primary); }
    .tg-day-name.is-today .tg-date { background: var(--colour-primary); color: var(--colour-text-on-primary); }

    .tg-allday-label {
        align-self: center;
        color:      var(--colour-text-tertiary);
        font-size:  var(--font-size-xs);
        text-align: center;
    }

    .tg-allday-days {
        flex:                  1;
        display:               grid;
        grid-template-columns: repeat(var(--tg-days), minmax(0, 1fr));
        grid-template-rows:    repeat(var(--tg-lanes), 1.4rem);
        padding-bottom:        var(--space-xs);
        max-height:            8rem;
        overflow-y:            auto;
        position:              relative;
    }

    .tg-allday-cell { grid-row: 1 / -1; border-inline-start: 1px solid var(--colour-border-default); min-height: 1.6rem; }
    .tg-allday-item { padding: 1px 0.25rem; min-width: 0; z-index: var(--z-raised); }
    .tg-allday-item.is-moving, .tg-item.is-moving { opacity: 0.75; z-index: calc(var(--z-raised) + 2); }

    .tg-scroll { flex: 1; min-height: 0; overflow-y: auto; position: relative; }

    .tg-body {
        position:   relative;
        display:    flex;
        height:     calc(24 * var(--tg-hour));
        background: repeating-linear-gradient(to bottom, var(--colour-border-default) 0 1px, transparent 1px var(--tg-hour));
    }

    .tg-hours { position: relative; background: var(--colour-bg-base); }

    .tg-hour-label {
        position:   absolute;
        inset-inline-end:      var(--space-xs);
        transform:  translateY(-50%);
        color:      var(--colour-text-tertiary);
        font-size:  var(--font-size-xs);
    }

    .tg-col { flex: 1; min-width: 0; position: relative; border-inline-start: 1px solid var(--colour-border-default); }

    .tg-items {
        position: absolute;
        inset-block:    0;
        inset-inline:    var(--tg-gutter) 0;
        pointer-events: none;
    }

    .tg-item { position: absolute; padding: 1px; pointer-events: auto; min-height: 1rem; }

    .cg-resize {
        position: absolute;
        inset-inline-start:     0;
        inset-inline-end:    0;
        bottom:   0;
        height:   0.4rem;
        cursor:   ns-resize;
    }

    .tg-now {
        position:   absolute;
        inset-inline-start:       0;
        inset-inline-end:      0;
        height:     2px;
        background: var(--colour-feedback-error);
        z-index:    calc(var(--z-raised) + 1); /* over the items, under one moving */
        pointer-events: none;
    }

    .tg-now::before {
        content:       '';
        position:      absolute;
        inset-inline-start:          -0.3rem;
        top:           -0.25rem;
        width:         0.6rem;
        height:        0.6rem;
        border-radius: 50%;
        background:    var(--colour-feedback-error);
    }

    .tg-ghost {
        position:      absolute;
        inset-inline-start:          2px;
        inset-inline-end:         0.5rem;
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-primary) 35%, transparent);
        border:        1px solid var(--colour-primary);
        pointer-events: none;
    }

</style>
