<!-- An account's calendars in its card in Preferences › Connections › Accounts
     (docs/communication/calendar.md#syncing): those found on its server, each with a switch that
     shows it in JIG or leaves it out. Off is Remove from JIG, an undo step: kept on the server and
     not added again; on adds it back, synced from the server. Its calendars of tasks are task
     lists, switched the same way (#tasks-over-caldav); one of events too starts switched off. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import FieldHint from '#lib/components/FieldHint.svelte';
    import Switch from '#lib/components/Switch.svelte';
    import { calendars, createCalendar, deleteCalendar, loadCalendars } from '#lib/editors/calendar/calendar.svelte.ts';
    import { loadTasks, tasks } from '#lib/editors/tasks/tasks.svelte.ts';
    import { createList, deleteList } from '#lib/editors/tasks/task-lists.svelte.ts';
    import type { Account } from './accounts.svelte.ts';

    interface Props {
        account: Account;
    }

    let { account }: Props = $props();

    $effect(() => {
        if (!calendars.loaded) void loadCalendars();
        if (!tasks.loaded) void loadTasks();
    });

    const shown = $derived(calendars.list.filter((c) => c.kind === 'account' && c.account === account.id));
    const left = $derived((account.left_out ?? []).filter((x) => !x.what && !shown.some((c) => c.url === x.url)));
    const lists = $derived(tasks.lists.filter((l) => l.account === account.id));
    const lists_left = $derived((account.left_out ?? []).filter((x) => x.what === 'tasks' && !lists.some((l) => l.url === x.url)));

</script>

<div class="acc" role="group" aria-label={t('Calendars in JIG')}>
    <div class="acc-label">{t('Calendars in JIG')}</div>
    {#each shown as c (c.id)}
        <Switch compact label={c.name} checked onchange={() => void deleteCalendar(c.id)} />
    {/each}
    {#each left as x (x.url)}
        <Switch compact label={x.name || x.url} checked={false} onchange={() => void createCalendar({ kind: 'account', account: account.id, url: x.url, name: x.name })} />
    {/each}
    <FieldHint>
        {shown.length || left.length
            ? t('Found on its server and synced both ways every five minutes. One switched off stays on the server.')
            : t('Its calendars are added once it connects: set its password, then Test Account.')}
    </FieldHint>
</div>
{#if lists.length || lists_left.length}
    <div class="acc" role="group" aria-label={t('Task lists in JIG')}>
        <div class="acc-label">{t('Task lists in JIG')}</div>
        {#each lists as l (l.id)}
            <Switch compact label={l.name} checked onchange={() => void deleteList(l.id)} />
        {/each}
        {#each lists_left as x (x.url)}
            <Switch compact label={x.name || x.url} checked={false} onchange={() => void createList(x.name || x.url, { account: account.id, url: x.url })} />
        {/each}
        <FieldHint>{t('Its calendars of tasks, as lists in the Tasks editor. One of events too starts switched off.')}</FieldHint>
    </div>
{/if}

<style>

    .acc {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .acc-label { color: var(--colour-text-secondary); font-size: var(--font-size-sm); }

</style>
