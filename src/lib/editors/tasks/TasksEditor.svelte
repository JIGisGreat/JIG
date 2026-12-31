<!-- The Tasks editor (docs/editors/tasks.md): to-do lists for the user and for agents. The lists on
     the left (T), the tasks in the middle as a list grouped by status or as a board with a column
     per status, and the selected task's fields in the sidebar (N). A filter in the header
     (`TaskFilters.svelte`) narrows them by status, assignee, due date, tag and text. Its state is a
     TasksView (`tasks-view.svelte.ts`), and its menus and keys are in `tasks-menus.ts`. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { onPhone } from '#lib/app/phone/phone.svelte.ts';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import { setView } from '#lib/app/interface.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { boxSelect } from '#lib/app/select-many.ts';
    import { refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
    import TaskBoard from './TaskBoard.svelte';
    import TaskFilters from './TaskFilters.svelte';
    import TaskListsPanel from './TaskListsPanel.svelte';
    import TaskIconDialog from './TaskIconDialog.svelte';
    import StatusesDialog from './StatusesDialog.svelte';
    import TaskRows from './TaskRows.svelte';
    import TaskSidebar from './TaskSidebar.svelte';
    import { keydown, listMenu, taskContext, taskMenu, viewMenu } from './tasks-menus.ts';
    import { NO_FILTER, TasksView, toggle } from './tasks-view.svelte.ts';
    import { ALL_LISTS, findList, INBOX, loadTasks, showTask, tasks } from './tasks.svelte.ts';
    import { syncList } from './task-lists.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const tv = new TasksView(area);
    const { space } = tv;

    void loadTasks();
    void refreshLibrary();

    // The task chosen here becomes the active one, which Task editors show (docs/editors/task.md).
    let chosen = space.selected;
    $effect(() => {
        const id = space.selected;
        if (id === chosen) return;
        chosen = id;
        if (id) layout.activeTask = id;
    });

    // A list synced with an account's calendar is synced as it's shown, quietly: what goes wrong
    // is on its row (docs/communication/calendar/tasks-over-caldav.md).
    // Only when which lists are shown changes, not as a sync reloads them.
    const synced = $derived((tv.all ? tv.scoped_lists : tv.current ? [tv.current] : []).filter((l) => l.account).map((l) => l.id).join(' '));
    $effect(() => {
        const ids = synced.split(' ').filter(Boolean);
        untrack(() => { for (const id of ids) void syncList(id, true); });
    });

    // Those done here are counted for the list and filter they were hidden from.
    $effect(() => {
        void space.list;
        void space.filter.status;
        untrack(() => tv.forgetDone());
    });

    // On a phone the list is tapped through: a task opens into the tab, with Back
    // (docs/editors/tasks.md#on-a-phone); the header keeps to what fits.
    const phone = $derived(onPhone());
    const choose = (id: string, e: MouseEvent) => (phone ? void showTask(id) : tv.click(e, id));

    const box = boxSelect('data-task', () => tv.pk.chosen, (ids) => tv.pk.choose(ids), () => tv.pk.selectAll(false));

    // The clock for "Today" and overdue moves on while the editor is open.
    $effect(() => {
        const tk = setInterval(() => { tv.now = new Date(); }, 60000);
        return () => clearInterval(tk);
    });

</script>

<svelte:window onkeydown={(e) => keydown(tv, e)} />

<AreaHeader {area} menus={() => [
    { id: 'task', label: t('Task'), items: () => taskMenu(tv) },
    { id: 'list', label: t('List'), items: () => listMenu(tv) },
    { id: 'view', label: t('View'), items: () => viewMenu(tv) }
]}>
    {#snippet left()}
        {#if phone}
            <Button size="xs" compact variant="ghost" icon="lucide:plus" aria_label={t('New')} tooltip={tip('New task')} onclick={() => void tv.newTask()} />
        {:else}
            <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('New task')} onclick={() => void tv.newTask()}>{t('New')}</Button>
        {/if}
    {/snippet}
    {#snippet centre()}
        <div class="te-tools" class:is-phone={phone}>
            <SearchInput compact aria_label={t('Search tasks')} bind:value={space.filter.query} />
            <TaskFilters {area} filter={space.filter} onfilter={(c) => Object.assign(space.filter, c)} statuses={tv.statuses} all_projects={!!space.all_projects} onprojects={(c) => { space.all_projects = c; }} board={tv.display === 'board'} onreset={() => { space.filter = { ...NO_FILTER, query: space.filter.query }; }} />
            {#if !phone}
                <!-- On a phone, in the View menu. -->
                <SegmentedControl
                    compact
                    options={[{ value: 'list', label: t('List') }, { value: 'board', label: t('Board') }]}
                    value={tv.display}
                    onchange={(v) => setView(area, 'display', v)}
                />
            {/if}
        </div>
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            toolbar={{ shown: space.lists, onclick: () => (space.lists = !space.lists), label: t('Lists'), tooltip: tip('Lists ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="te">
    {#if space.lists}
        <EditorToolbar {area} width="12rem" label={t('Lists')} onclose={() => (space.lists = false)}>
            <TaskListsPanel bind:this={tv.lists} lists={tv.scoped_lists} selected={tv.all ? ALL_LISTS : (tv.current?.id ?? INBOX)} onselect={(id) => { space.list = id; if (onPhone()) space.lists = false; }}
                chats_open={!!space.chats} onchats={(open) => (space.chats = open)} onicon={(id) => (tv.icon_for = { kind: 'list', id })}
                onstatuses={(id) => (tv.statuses_for = id)} />
        </EditorToolbar>
    {/if}
    <div class="te-main">
        {#if tv.display === 'list'}
            <div class="te-quick" bind:this={tv.quick}>
                <TextField compact aria_label={t('Add a task')} placeholder={t('Add a task to “{list}” ({key})', { list: tv.add_to?.name ?? t('Inbox'), key: t('Enter', null, 'key') })} onkeydown={(e) => void tv.quickAdd(e)} />
            </div>
            <div class="te-scroll" {@attach box}>
                <TaskRows
                    bind:this={tv.rows}
                    sections={tv.sections}
                    selected={space.selected}
                    marked={tv.pk.marked}
                    folded={space.folded}
                    closed={space.closed}
                    all={tv.all}
                    now={tv.now}
                    onselect={choose}
                    onopen={(id) => void showTask(id)}
                    onfold={(id) => { space.folded = toggle(space.folded, id); }}
                    onsection={(s) => { space.closed = toggle(space.closed, s); }}
                    oncontext={(tk, e) => taskContext(tv, tk, e)}
                    onticked={(tk, done) => tv.ticked(tk, done)}
                />
                {#if tv.hidden_done}
                    <div class="te-done">
                        <span>{t(['{n} done', '{n} done'], { n: tv.hidden_done })}</span>
                        <span aria-hidden="true">·</span>
                        <Button size="xs" compact variant="ghost" tooltip={tip('Show the done tasks too')} onclick={() => tv.showDone()}>{t('Show')}</Button>
                    </div>
                {/if}
                {#if tasks.loaded && !tv.sections.length}
                    <div class="te-empty">
                        {#if !tv.total}
                            <Icon icon="lucide:list-checks" size="2rem" colour="var(--colour-text-tertiary)" />
                            <div>{t('No tasks here yet.')}</div>
                            <div class="te-hint">{t('Type a title above and press Enter. Workflows add tasks with the Create Task node, and a task can name a workflow that does it.')}</div>
                        {:else}
                            <div class="te-hint">{t('No tasks match the filter.')}</div>
                        {/if}
                    </div>
                {/if}
            </div>
        {:else}
            <TaskBoard columns={tv.columns} selected={space.selected} marked={tv.pk.marked} all={tv.all} now={tv.now} onselect={choose} onstatus={(s) => tv.statusMany(s)} onopen={(id) => void showTask(id)} oncontext={(tk, e) => taskContext(tv, tk, e)} />
        {/if}
    </div>
    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'task', label: t('Task'), icon: 'lucide:square-check-big' }]} onclose={() => (space.sidebar = false)}>
            <TaskSidebar task={tv.selected} onselect={(id) => tv.select(id)} />
        </EditorSidebar>
    {/if}
</div>

{#if tv.icon_for}
    <TaskIconDialog kind={tv.icon_for.kind} id={tv.icon_for.id} onclose={() => (tv.icon_for = null)} />
{/if}
{#if tv.statuses_for}
    {@const list = findList(tv.statuses_for)}
    {#if list}
        <StatusesDialog {list} onclose={() => (tv.statuses_for = null)} />
    {/if}
{/if}

<style>

    .te {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .te-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .te-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

    /* On a phone the search takes what the header leaves, so New stays in reach. */
    .te-tools.is-phone { width: 100%; }
    .te-tools.is-phone :global(.si) { flex: 1; min-width: 0; width: auto; }

    .te-quick {
        flex-shrink: 0;
        padding:     var(--space-xs) var(--space-sm) 0;
    }

    .te-scroll {
        flex:       1;
        min-height: 0;
        overflow-y: auto;
    }

    .te-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      28rem;
        margin:         var(--space-xl) auto;
        padding-inline: var(--space-md);
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .te-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

    .te-done {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        padding:     var(--space-2xs) var(--space-sm);
        color:       var(--colour-text-tertiary);
        font-size:   var(--font-size-xs);
    }

</style>
