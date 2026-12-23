<!-- The Calendar editor's sidebar (N, docs/editors/calendar.md#sidebar): the selected event's
     fields (`EventFields`), a repeating event's occurrence asking which; a task the Tasks
     editor's sidebar, an automation's run its automation, a birthday whose it is. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { findAutomation, summaryText } from '#lib/editors/automations/automations.svelte.ts';
    import TaskSidebar from '#lib/editors/tasks/TaskSidebar.svelte';
    import { findTask, showTask } from '#lib/editors/tasks/tasks.svelte.ts';
    import { showAutomation, type CalendarEvent } from './calendar.svelte.ts';
    import EventFields from './EventFields.svelte';
    import type { CalendarView } from './calendar-view.svelte.ts';

    interface Props {
        cv: CalendarView;
    }

    let { cv }: Props = $props();

    const item = $derived(cv.selected);
    const ev = $derived(item?.kind === 'event' ? (item as CalendarEvent) : undefined);
    const automation = $derived(item?.kind === 'automation' ? findAutomation(item.id) : undefined);

</script>

{#if item?.kind === 'task'}
    <TaskSidebar task={findTask(item.id)} onselect={(id) => void showTask(id)} />
{:else if item?.kind === 'birthday'}
    <div class="es">
        <div class="es-title" translate="no">{item.title}</div>
        <div class="es-hint">{item.age !== undefined ? t(['Turns {n} on this day', 'Turns {n} on this day'], { n: item.age }) : t('A birthday, from your contacts')}</div>
    </div>
{:else if item?.kind === 'automation'}
    <div class="es">
        <div class="es-title" translate="no">{item.title}</div>
        {#if automation}<div class="es-hint">{summaryText(automation.summary, automation.summary_said)}</div>{/if}
        {#if !onWall()}<Button size="xs" compact variant="solid" icon="lucide:square-arrow-out-up-right" onclick={() => void showAutomation(item.id)}>{t('Open')}</Button>{/if}
    </div>
{:else if ev}
    <EventFields {ev} onsave={(fields, name) => void cv.change(ev, fields, name)} />
{:else}
    <div class="es es-hint">{t('Select an event to see its details.')}</div>
{/if}

<style>

    .es {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding:        var(--space-sm);
    }

    .es-title { font-weight: var(--font-weight-medium); }
    .es-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
