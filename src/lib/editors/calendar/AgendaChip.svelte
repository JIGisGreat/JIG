<!-- One thing on the calendar (docs/editors/calendar.md#layout): an event in its calendar's colour,
     struck through when cancelled; a task with its check box and its list's icon; an
     automation's run faded, with its icon. A `block` among the hours, a `line` in a row of days,
     a `row` in Schedule and search. What it does when pressed is its view's, found by `data-key`. -->
<script lang="ts">

    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { iconColour } from '#lib/app/appearance.svelte.ts';
    import { findList, listIcon } from '#lib/editors/tasks/tasks.svelte.ts';
    import { calendarColour, findCalendar, wall, type AgendaItem } from './calendar.svelte.ts';
    import { keyOf } from './calendar-view.svelte.ts';

    interface Props {
        item:      AgendaItem;
        variant:   'block' | 'line' | 'row';
        selected?: boolean;
        ontoggle?: (id: string) => void;
    }

    let { item, variant, selected = false, ontoggle }: Props = $props();

    const colour = $derived(item.kind === 'event' ? calendarColour(findCalendar(item.calendar)) : item.kind === 'task' ? 'var(--colour-text-secondary)' : 'var(--colour-text-tertiary)');
    const hm = $derived(new Intl.DateTimeFormat(locale(), { timeStyle: 'short' }));
    const time = $derived.by(() => {
        if (item.all_day) return variant === 'row' ? t('All day') : '';
        const a = hm.format(wall(item.start_at));
        return item.kind === 'event' && variant !== 'line' ? `${a} – ${hm.format(wall(item.end_at))}` : a;
    });
    const list = $derived(item.kind === 'task' ? findList(item.list) : undefined);
    const done = $derived(item.kind === 'task' && item.done);

</script>

<div
    class="ac ac-{variant} ac-{item.kind}"
    class:is-selected={selected}
    class:is-filled={item.kind === 'event' && (variant === 'block' || item.all_day)}
    class:is-cancelled={item.kind === 'event' && item.status === 'cancelled'}
    class:is-done={done}
    style:--ac-colour={colour}
    data-key={keyOf(item)}
    role="button"
    tabindex="-1"
    aria-pressed={selected}
>
    {#if item.kind === 'task'}
        <div class="ac-check">
            <Checkbox compact round checked={done} aria_label={done ? t('Open again') : t('Mark done')} onchange={() => ontoggle?.(item.id)} />
        </div>
        {#if list}<Icon icon={listIcon(list)} size="0.75rem" colour={iconColour(list.icon_colour)} />{/if}
    {:else if item.kind === 'automation'}
        <Icon icon="lucide:alarm-clock" size="0.75rem" colour="currentColor" />
    {:else if item.kind === 'birthday'}
        <Icon icon="lucide:cake" size="0.75rem" colour="currentColor" />
    {:else if variant !== 'block' && !item.all_day}
        <div class="ac-dot"></div>
    {/if}
    <div class="ac-text">
        <div class="ac-title" translate="no">{item.title || t('(No title)')}</div>
        {#if time}<div class="ac-time">{time}</div>{/if}
        {#if variant !== 'line' && item.kind === 'event' && item.location}<div class="ac-where" translate="no">{item.location}</div>{/if}
    </div>
    {#if item.kind === 'event' && item.repeating && variant !== 'block'}<Icon icon="lucide:repeat" size="0.7rem" colour="currentColor" />{/if}
</div>

<style>

    .ac {
        display:       flex;
        align-items:   flex-start;
        gap:           var(--space-2xs);
        min-width:     0;
        padding:       0.1rem var(--space-xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-primary);
        font-size:     var(--font-size-xs);
        line-height:   1.25;
        cursor:        pointer;
        user-select:   none;
        overflow:      hidden;
        outline:       none;
    }

    .ac:hover { background: var(--colour-state-hover); }

    .ac.is-filled {
        background: color-mix(in srgb, var(--ac-colour) 82%, transparent);
        color:      var(--colour-text-inverse);
    }

    .ac.is-filled:hover { background: var(--ac-colour); }
    .ac-block { height: 100%; flex-direction: row; border-inline-start: 3px solid var(--ac-colour); }
    .ac-block.ac-task, .ac-block.ac-automation { background: var(--colour-bg-surface); border: 1px solid var(--colour-border-default); }
    .ac-line { align-items: center; white-space: nowrap; }
    .ac-row { align-items: center; padding: var(--space-xs); font-size: var(--font-size-sm); }
    .ac-automation { opacity: 0.6; }
    .ac.is-selected { box-shadow: inset 0 0 0 2px var(--colour-primary); }
    .ac.is-cancelled .ac-title, .ac.is-done .ac-title { text-decoration: line-through; opacity: 0.75; }

    .ac-dot {
        flex-shrink:   0;
        width:         0.5rem;
        height:        0.5rem;
        margin-top:    0.3rem;
        border-radius: 50%;
        background:    var(--ac-colour);
    }

    .ac-line .ac-dot { margin-top: 0; }
    .ac-check { display: flex; flex-shrink: 0; }

    .ac-text {
        display:        flex;
        flex-direction: column;
        min-width:      0;
        flex:           1;
    }

    .ac-line .ac-text, .ac-row .ac-text { flex-direction: row; gap: var(--space-xs); align-items: baseline; }

    /* A block too short for two lines (a task due at a time, a short event) puts its time beside
       its title, as a line does, rather than cutting it off. */
    .ac-block { container-type: size; }

    @container (max-height: 2.2rem) {
        .ac-text { flex-direction: row; gap: var(--space-xs); align-items: baseline; }
    }
    .ac-row .ac-time { order: -1; }

    .ac-title, .ac-time, .ac-where {
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        font-size:     inherit;
    }

    .ac-title { font-weight: var(--font-weight-medium); }
    .ac-time, .ac-where { opacity: 0.8; }
    .ac-row .ac-time { min-width: 9rem; flex-shrink: 0; }

</style>
