<!-- The Calendar editor's toolbar (T, docs/editors/calendar.md#layout): a small month, whose days
     go to that day and whose shading shows the days in view; the calendars, under My Calendars,
     each account's name and Subscribed, each with its colour and a box that shows or hides it in
     this area; and Other, each task list's tasks, the automations' runs and contacts' birthdays,
     hidden the same way. The sections and rows are one Tab stop, the arrows going between them,
     a click,
     Enter or Space showing or hiding a row's and the context-menu key opening a calendar's menu
     (docs/editors/window/forms.md#keyboard). -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import { tick } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import CalendarMonth from '#lib/components/CalendarMonth.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import ProjectFilter from '#lib/app/ProjectFilter.svelte';
    import { iconColour } from '#lib/app/appearance.svelte.ts';
    import { oneTabStop } from '#lib/utils/one_tab_stop.ts';
    import { listIcon, tasks } from '#lib/editors/tasks/tasks.svelte.ts';
    import { addDays, calendarColour, calendars, updateCalendar, type CalendarInfo } from './calendar.svelte.ts';
    import { calendarContext, newCalendar } from './calendar-menus.ts';
    import type { CalendarView } from './calendar-view.svelte.ts';

    interface Props {
        cv: CalendarView;
    }

    let { cv }: Props = $props();

    // The small month follows the day shown, and its arrows look at others without going there.
    let year = $state(0);
    let month = $state(0);
    $effect(() => {
        year = cv.day.getFullYear();
        month = cv.day.getMonth();
    });

    const mine = $derived(cv.scoped.filter((c) => c.kind === 'local'));
    const subscribed = $derived(cv.scoped.filter((c) => c.kind === 'subscribed'));
    // Accounts' calendars, under each account's name.
    const by_account = $derived.by(() => {
        const out = new Map<string, CalendarInfo[]>();
        for (const c of cv.scoped) if (c.kind === 'account') out.set(c.account ?? '', [...(out.get(c.account ?? '') ?? []), c]);
        return [...out.entries()].map(([id, list]) => ({ id, name: list[0].account_name ?? id, list }));
    });
    let closed = $state<string[]>([]);
    const toggle = (s: string) => (closed = closed.includes(s) ? closed.filter((x) => x !== s) : [...closed, s]);

    let panel: HTMLDivElement | undefined = $state();

    // Renaming: a new calendar's name is typed at once, as a new list's is.
    $effect(() => {
        if (!cv.renaming) return;
        void tick().then(() => {
            const input = panel?.querySelector<HTMLInputElement>('.cp-rename input');
            input?.focus();
            input?.select();
        });
    });

    function finish(e: Event) {
        const id = cv.renaming;
        cv.renaming = null;
        const name = (e.currentTarget as HTMLInputElement).value.trim();
        if (id && name) void updateCalendar(id, { name }, t('Rename Calendar'));
    }

    /** A row's Enter or Space shows or hides what it lists, as its box does. */
    function row_keys(e: KeyboardEvent, id: string) {
        if (e.target !== e.currentTarget || (e.key !== 'Enter' && e.key !== ' ')) return;
        e.preventDefault();
        cv.toggleHidden(id);
    }

    // A double-click renames a calendar, so a click on its row waits this long for a second one
    // before showing or hiding it, or it would hide it and show it again.
    const DOUBLE_MS = 250;
    let waiting: { timer: ReturnType<typeof setTimeout>; done: boolean } | undefined;

    /** A click anywhere on a row shows or hides it too; on its box, the box does. */
    function row_click(e: MouseEvent, id: string, renames = false) {
        if ((e.target as Element).closest('.cp-box, .cp-rename')) return;
        if (!renames || !e.detail) { cv.toggleHidden(id); return; }
        if (e.detail > 1) {
            clearTimeout(waiting?.timer);
            if (waiting?.done) cv.toggleHidden(id); // too slow a double-click: put back
            waiting = undefined;
            return;
        }
        const click = { done: false, timer: setTimeout(() => { click.done = true; cv.toggleHidden(id); }, DOUBLE_MS) };
        waiting = click;
    }

    function rename_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') cv.renaming = null;
    }

</script>

{#snippet section(id: string, label: string)}
    <div class="cp-row cp-section" role="button" tabindex="0" aria-expanded={!closed.includes(id)}
        onclick={() => toggle(id)}
        onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); toggle(id); } }}>
        <TreeArrow open={!closed.includes(id)} />
        <div class="cp-name">{label}</div>
    </div>
{/snippet}

{#snippet shown_box(id: string, label: string, colour: string)}
    <div class="cp-box" style:--colour-primary={colour}>
        <Checkbox compact tabindex={-1} checked={!cv.space.hidden.includes(id)} aria_label={t('Show “{name}”', { name: label })} onchange={() => cv.toggleHidden(id)} />
    </div>
{/snippet}

{#snippet calendar_row(c: CalendarInfo)}
    <!-- A big calendar's deletion takes seconds: it's shown going, and left alone, until it's done. -->
    {@const going = calendars.deleting.includes(c.id)}
    <div class="cp-row" class:is-deleting={going} aria-busy={going} data-calendar={c.id} role="button" tabindex="0" aria-pressed={!cv.space.hidden.includes(c.id)}
        onclick={(e) => { if (!going) row_click(e, c.id, true); }} onkeydown={(e) => row_keys(e, c.id)} oncontextmenu={(e) => (going ? e.preventDefault() : calendarContext(cv, c, e))} ondblclick={() => { if (!going) cv.renaming = c.id; }}
        data-tooltip={going ? tip('Deleting…') : c.error ? (c.kind === 'account' ? tip('Couldn’t sync it last time: {error}', { error: errorText(c) }) : tip('Couldn’t fetch it last time: {error}', { error: errorText(c) })) : c.unsent ? tip('Deletions not yet sent to its server') : undefined}>
        {@render shown_box(c.id, c.name, calendarColour(c))}
        {#if c.icon}<Icon icon={c.icon} size="0.85rem" colour={calendarColour(c)} />{/if}
        {#if cv.renaming === c.id}
            <div class="cp-rename">
                <TextField compact aria_label={t('Calendar name')} value={c.name} onblur={finish} onkeydown={rename_keys} />
            </div>
        {:else}
            <div class="cp-name" translate="no">{c.name}</div>
        {/if}
        {#if going}<Spinner size="0.7rem" />{/if}
        {#if c.error}<Icon icon="lucide:triangle-alert" size="0.8rem" colour="var(--colour-feedback-warning)" />{/if}
        {#if c.kind === 'subscribed'}<Icon icon="lucide:rss" size="0.75rem" colour="var(--colour-text-tertiary)" />
        {:else if c.read_only}<Icon icon="lucide:lock" size="0.75rem" colour="var(--colour-text-tertiary)" />{/if}
    </div>
{/snippet}

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="cp nowheel" bind:this={panel}>
    <div class="cp-month">
        <CalendarMonth compact bind:year bind:month range from={cv.range.start} to={addDays(cv.range.end, -1)} onpick={(d) => cv.goTo(d)} />
    </div>
    <ProjectFilter checked={!!cv.space.all_projects} onchange={(c) => (cv.space.all_projects = c)} />

    <div class="cp-list" role="group" aria-label={t('Calendars')} {@attach oneTabStop(() => ({ items: '.cp-row[tabindex="0"]' }))}>
    {@render section('mine', t('My Calendars'))}
    {#if !closed.includes('mine')}
        {#each mine as c (c.id)}{@render calendar_row(c)}{/each}
        {#if !mine.length}<div class="cp-hint">{t('A calendar is made with your first event.')}</div>{/if}
    {/if}

    {#each by_account as a (a.id)}
        {@render section(`account:${a.id}`, a.name)}
        {#if !closed.includes(`account:${a.id}`)}
            {#each a.list as c (c.id)}{@render calendar_row(c)}{/each}
        {/if}
    {/each}

    {#if subscribed.length}
        {@render section('subscribed', t('Subscribed'))}
        {#if !closed.includes('subscribed')}
            {#each subscribed as c (c.id)}{@render calendar_row(c)}{/each}
        {/if}
    {/if}

    {@render section('other', t('Other'))}
    {#if !closed.includes('other')}
        {#each tasks.lists as l (l.id)}
            <div class="cp-row" role="button" tabindex="0" aria-pressed={!cv.space.hidden.includes(`list:${l.id}`)} onclick={(e) => row_click(e, `list:${l.id}`)} onkeydown={(e) => row_keys(e, `list:${l.id}`)}>
                {@render shown_box(`list:${l.id}`, l.name, 'var(--colour-text-secondary)')}
                <Icon icon={listIcon(l)} size="0.85rem" colour={iconColour(l.icon_colour)} />
                <div class="cp-name" translate="no">{l.name}</div>
            </div>
        {/each}
        <div class="cp-row" role="button" tabindex="0" aria-pressed={!cv.space.hidden.includes('automations')} onclick={(e) => row_click(e, 'automations')} onkeydown={(e) => row_keys(e, 'automations')}>
            {@render shown_box('automations', t('Automations'), 'var(--colour-text-secondary)')}
            <Icon icon="lucide:alarm-clock" size="0.85rem" colour="currentColor" />
            <div class="cp-name">{t('Automations')}</div>
        </div>
        <div class="cp-row" role="button" tabindex="0" aria-pressed={!cv.space.hidden.includes('birthdays')} onclick={(e) => row_click(e, 'birthdays')} onkeydown={(e) => row_keys(e, 'birthdays')}>
            {@render shown_box('birthdays', t('Birthdays'), 'var(--colour-text-secondary)')}
            <Icon icon="lucide:cake" size="0.85rem" colour="currentColor" />
            <div class="cp-name">{t('Birthdays')}</div>
        </div>
    {/if}
    </div>

    <div class="cp-add">
        <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => void newCalendar(cv)}>{t('New Calendar')}</Button>
    </div>
</div>

<style>

    .cp {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        overflow-y:     auto;
        padding:        var(--space-xs);
    }

    .cp-month { margin-bottom: var(--space-xs); }
    .cp-list { display: flex; flex-direction: column; gap: 1px; }

    .cp-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        min-height:    var(--control-compact-height);
        padding:       0 var(--space-xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-secondary);
        outline:       none;
    }

    .cp-row:hover { background: var(--colour-state-hover); }
    .cp-row.is-deleting { opacity: 0.6; }
    .cp-row:focus-visible { box-shadow: var(--shadow-focus-ring); }
    .cp-section { margin-top: var(--space-xs); cursor: pointer; color: var(--colour-text-primary); }
    .cp-box { display: flex; }

    .cp-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .cp-rename { flex: 1; min-width: 0; }

    .cp-hint {
        padding-block:   0 var(--space-xs);
        padding-inline:   var(--space-lg) var(--space-xs);
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

    .cp-add { margin-top: var(--space-xs); }

</style>
