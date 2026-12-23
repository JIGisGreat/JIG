<!-- The card (docs/editors/calendar.md#making-and-changing): for a new event, its title and
     calendar, with More Options, which makes it and shows it in the sidebar; for something
     clicked, what it is and when, with Edit (the sidebar), Delete, or Open. Drawn at the pointer,
     kept inside the window, closed by Escape or a click outside. -->
<script lang="ts">

    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { findList } from '#lib/editors/tasks/tasks.svelte.ts';
    import { calendarColour, findCalendar, whenText, writable, type AgendaItem } from './calendar.svelte.ts';
    import { movable, openLabel, type CalendarView } from './calendar-view.svelte.ts';

    interface Props {
        cv: CalendarView;
    }

    let { cv }: Props = $props();

    const card = $derived(cv.card!);
    const item = $derived(card.key ? cv.by_key.get(card.key) : undefined);
    const draft = $derived(card.draft);

    let title = $state('');
    // svelte-ignore state_referenced_locally
    let calendar = $state(writable()[0]?.id ?? '');
    const options = $derived(writable().map((c) => ({ value: c.id, label: c.name, icon: 'lucide:circle', icon_colour: calendarColour(c) })));

    let el: HTMLDivElement | undefined = $state();
    let w = $state(320);
    let h = $state(200);
    const left = $derived(Math.max(8, Math.min(card.x + 8, window.innerWidth - w - 8)));
    const top = $derived(Math.max(8, Math.min(card.y + 8, window.innerHeight - h - 8)));

    $effect(() => {
        el?.querySelector<HTMLInputElement>('input')?.focus();
    });

    const when = (i: Parameters<typeof whenText>[0]) => whenText(i, locale());

    function save(more = false) {
        if (!draft) return;
        void cv.make({ title: title.trim(), start: draft.start, end: draft.end, ...(calendar ? { calendar } : {}) }, more);
    }

    function keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Escape') cv.card = null;
        if (e.key === 'Enter' && draft && (e.target as HTMLElement).tagName === 'INPUT') save();
    }

    function outside(e: PointerEvent) {
        if (el && !clickedIn(e, el) && !(e.target as HTMLElement).closest?.('.picker-panel')) cv.card = null;
    }

    const where = (i: AgendaItem) => (i.kind === 'event' ? findCalendar(i.calendar)?.name : i.kind === 'task' ? findList(i.list)?.name : i.kind === 'birthday' ? t('Birthdays') : t('Automations'));
    const icons = { event: 'lucide:calendar', task: 'lucide:list-checks', automation: 'lucide:alarm-clock', birthday: 'lucide:cake' };

</script>

<svelte:window onpointerdown={outside} />

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="ec win-chrome" use:portal bind:this={el} bind:clientWidth={w} bind:clientHeight={h} style:left="{left}px" style:top="{top}px"
    role="dialog" aria-label={draft ? t('New event') : (item?.title ?? t('Event'))} tabindex="-1" onkeydown={keys}>
    {#if draft}
        <TextField compact aria_label={t('Title')} placeholder={t('Add a title')} bind:value={title} />
        <div class="ec-when"><Icon icon="lucide:clock" size="0.9rem" colour="currentColor" />{when(draft)}</div>
        {#if options.length}
            <Select compact label={t('Calendar')} {options} bind:value={calendar} />
        {/if}
        <div class="ec-actions">
            <Button size="xs" compact variant="ghost" onclick={() => save(true)}>{t('More Options')}</Button>
            <Button size="xs" compact variant="solid" onclick={() => save()}>{t('Save')}</Button>
        </div>
    {:else if item}
        <div class="ec-head">
            <div class="ec-swatch" style:background={item.kind === 'event' ? calendarColour(findCalendar(item.calendar)) : 'var(--colour-text-tertiary)'}></div>
            <div class="ec-title" class:is-struck={item.kind === 'event' && item.status === 'cancelled'} translate="no">{item.title || t('(No title)')}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:x" tooltip={t('Close')} onclick={() => (cv.card = null)} />
        </div>
        <div class="ec-when"><Icon icon="lucide:clock" size="0.9rem" colour="currentColor" />{when(item)}</div>
        {#if item.kind === 'event' && item.repeating}
            <div class="ec-line"><Icon icon="lucide:repeat" size="0.9rem" colour="currentColor" />{t('Repeats')}</div>
        {/if}
        {#if item.kind === 'event' && item.location}
            <div class="ec-line"><Icon icon="lucide:map-pin" size="0.9rem" colour="currentColor" /><div translate="no">{item.location}</div></div>
        {/if}
        <div class="ec-line"><Icon icon={icons[item.kind]} size="0.9rem" colour="currentColor" /><div translate="no">{where(item) ?? ''}</div></div>
        {#if item.kind === 'birthday' && item.age !== undefined}
            <div class="ec-line"><Icon icon="lucide:cake" size="0.9rem" colour="currentColor" />{t(['Turns {n}', 'Turns {n}'], { n: item.age })}</div>
        {/if}
        {#if item.kind === 'event' && item.description}
            <div class="ec-description" translate="no">{item.description}</div>
        {/if}
        <div class="ec-actions">
            {#if movable(item)}
                <Button size="xs" compact variant="ghost" icon="lucide:trash-2" onclick={() => void cv.remove([item])}>{t('Delete')}</Button>
            {/if}
            {#if item.kind === 'event'}
                <Button size="xs" compact variant="ghost" icon="lucide:panel-right" aria_label={t('Show in Sidebar')} tooltip={tip('Show it in the sidebar, to change its fields')} onclick={() => cv.edit(item)} />
            {/if}
            {#if !onWall()}<Button size="xs" compact variant="solid" icon="lucide:square-arrow-out-up-right" onclick={() => cv.open(item)}>{openLabel(item)}</Button>{/if}
        </div>
    {/if}
</div>

<style>

    .ec {
        position:       fixed;
        z-index:        var(--z-popup);
        width:          20rem;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
        border:         1px solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        background:     var(--colour-bg-surface-raised);
        box-shadow:     var(--shadow-md);
        color:          var(--colour-text-primary);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-sm);
        outline:        none;
    }

    .ec-head { display: flex; align-items: center; gap: var(--space-xs); }
    .ec-swatch { flex-shrink: 0; width: 0.75rem; height: 0.75rem; border-radius: var(--radius-sm); }
    .ec-title { flex: 1; min-width: 0; font-size: var(--font-size-md); font-weight: var(--font-weight-medium); overflow-wrap: anywhere; }
    .ec-title.is-struck { text-decoration: line-through; }
    .ec-when, .ec-line { display: flex; align-items: center; gap: var(--space-xs); color: var(--colour-text-secondary); }

    .ec-description {
        max-height:  6rem;
        overflow:    auto;
        white-space: pre-wrap;
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
    }

    .ec-actions { display: flex; justify-content: flex-end; gap: var(--space-xs); margin-top: var(--space-xs); }

</style>
