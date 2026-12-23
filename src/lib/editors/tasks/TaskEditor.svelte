<!-- The Task editor (docs/editors/task.md), editor type `task`: one task, with what the Tasks
     editor's sidebar can't show: its notes as Markdown, its subtasks, the chats and runs that did
     it or changed it, and its history. It shows the active task, as Blender's Properties editor
     shows the active object, unless it keeps its own (the pin); its sidebar is the Tasks
     editor's, for the task's settings. Its sections are `TaskNotes`, `TaskSubtasks` and `TaskWork`. -->
<script lang="ts">

    import { newName, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';

    import AreaHeader from '#lib/app/AreaHeader.svelte';

    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import { onPhone } from '#lib/app/phone/phone.svelte.ts';
    import { iconColour } from '#lib/app/appearance.svelte.ts';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { editInSidebar } from '#lib/app/edit-in-sidebar.ts';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import { relative, exact } from '#lib/app/when.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import CollapsibleSection from '#lib/components/CollapsibleSection.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import type { BrowserEntry, BrowserMenu } from '#lib/components/data-block-browser.ts';
    import { latest, savedAt } from '#lib/app/browser-entries.ts';
    import Icon from '#lib/components/Icon.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Timeline, { type TimelineItem } from '#lib/components/Timeline.svelte';
    import { findAgent, loadAgents } from '#lib/editors/chat/agents.svelte.ts';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import { regionLook } from '#lib/app/interface.svelte.ts';
    import TaskNotes from './TaskNotes.svelte';
    import TaskSidebar from './TaskSidebar.svelte';
    import TaskSubtasks from './TaskSubtasks.svelte';
    import TaskWork from './TaskWork.svelte';
    import { statusItems, taskItems } from './task-menu.ts';
    import { runState } from './task-work.ts';
    import {
        assigneeText, changeText, createTask, deleteTask, dueBucket, dueText, findList, findTask, INBOX, isOpen, listIcon, loadTasks,
        canRun, PRIORITIES, runTask, setSection, setStatus, statusOf, taskShown, taskSpace, tasks, treeOf, updateTask,
        type Task
    } from './tasks.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = taskSpace(area);
    const phone = $derived(onPhone());

    void loadTasks();
    void loadAgents();

    const tk = $derived(taskShown(area));
    const list = $derived(tk ? findList(tk.list) : undefined);
    /** What the page shows, clicked, is edited in the sidebar; a read-only list's assignee and icon too. */
    const locked = $derived(!!list?.read_only);
    const edit = editInSidebar(() => area, () => (space.sidebar = true));

    /** Show another task here: the pinned one changes, or the active one does. */
    function go(id: string | null) {
        if (space.pinned) space.task = id;
        else layout.activeTask = id;
    }

    function pin() {
        const shown = tk?.id ?? null;
        space.pinned = !space.pinned;
        space.task = space.pinned ? shown : null;
    }

    // ── What's around it ─────────────────────────────────────────────────────

    /** Its list, then its parents, outermost first. */
    const parents = $derived.by(() => {
        const out: Task[] = [];
        const seen = new Set<string>();
        let p = findTask(tk?.parent);
        while (p && !seen.has(p.id)) {
            seen.add(p.id);
            out.unshift(p);
            p = findTask(p.parent);
        }
        return out;
    });

    const status = (x: Task) => statusOf(x) ?? { icon: 'lucide:circle', colour: 'var(--colour-text-tertiary)', label: x.status_name };
    const priority = $derived(PRIORITIES.find((p) => p.value === tk?.priority));
    const assignee = (a: string | null) => (a?.startsWith('agent:') ? (findAgent(a)?.name ?? t('An agent that’s gone')) : assigneeText(a));

    // The sections the menus reach into.
    let notes: TaskNotes | undefined = $state();
    let subtasks: TaskSubtasks | undefined = $state();

    // ── History ──────────────────────────────────────────────────────────────

    const who = (by?: { kind?: string; text?: string }) => (by?.text === 'you' ? t('You') : (by?.text ?? 'JIG'));

    const history = $derived<TimelineItem[]>(
        (tk?.history ?? []).map((h) => ({
            title: changeText(h),
            date: t('{who} · {when}', { who: who(h.by), when: relative(h.at) }),
            description: exact(h.at),
            icon: h.run ? runState(h.status).icon : h.by?.kind === 'run' ? 'lucide:workflow' : 'lucide:user',
            variant: h.status === 'failed' ? 'error' : h.status === 'succeeded' ? 'success' : 'default'
        }))
    );

    // ── Header ───────────────────────────────────────────────────────────────

    /** Blender's ID browser, as a mega menu: New Task; Recent, the last changed; All under their
        lists, each list's in its order with subtasks under theirs; and a tab per list. */
    function browse_menu(): BrowserMenu {
        const all = tasks.lists.flatMap((l) =>
            treeOf(l).map(({ task: x, depth }): BrowserEntry => ({
                id: x.id,
                label: `${'  '.repeat(depth)}${x.title}`,
                icon: status(x).icon,
                checked: x.id === tk?.id,
                kind: l.id,
                group: l.name,
                saved: savedAt(x.updated),
                onclick: () => go(x.id),
                context: () => taskItems(x, { remove, show: false })
            }))
        );
        const byId = new Map(all.map((e) => [e.id, e]));
        return {
            create: [{ id: 'new', label: t('New Task'), icon: 'lucide:plus', description: tip('In the list of the one shown'), onclick: () => void newTask() }],
            recent: latest(tasks.lists.flatMap((l) => l.tasks), (x) => x.updated).map((x) => byId.get(x.id)).filter((e) => !!e),
            all,
            kinds: tasks.lists.map((l) => ({ id: l.id, label: l.name, name: l.name, icon: l.icon || 'lucide:list-todo' }))
        };
    }

    async function newTask() {
        const made = await createTask({ title: newName('Task'), list: tk?.list ?? INBOX });
        if (made) go(made.id);
    }

    function remove(x: Task | undefined = tk) {
        if (!x) return;
        // Its subtasks go with it: one of them shown, its parent is shown instead, once the
        // delete goes ahead (a Cancel keeps it).
        const shown = tk;
        void deleteTask(x.id, () => {
            for (let at = shown; at; at = at.parent ? findTask(at.parent) : undefined) {
                if (at.id === x.id) { go(x.parent); break; }
            }
        });
    }

    const runnable = $derived(canRun(tk));

    const task_menu = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Task'), icon: 'lucide:plus', onclick: () => void newTask() },
        {
            id: 'status', label: t('Status'), icon: 'lucide:circle-dot', separator: true, disabled: !tk,
            children: statusItems(tk)
        },
        { id: 'run', label: t('Run'), icon: 'lucide:play', disabled: !runnable, description: tip('Run the workflow that does it, or send it to its agent'), onclick: () => tk && void runTask(tk.id) },
        ...(onWall() ? [] : [{ id: 'open', label: t('Open Workflow'), icon: 'lucide:external-link', disabled: !tk?.target?.workflow, onclick: () => tk?.target?.workflow && void showWorkflow(tk.target.workflow.id) }]),
        { id: 'subtask', label: t('Add Subtask'), icon: 'lucide:list-plus', separator: true, disabled: !tk, onclick: () => void subtasks?.focusAdder() },
        { id: 'notes', label: t('Edit Notes'), icon: 'lucide:pencil', disabled: !tk, onclick: () => void notes?.edit() },
        { id: 'picture', label: t('Insert Picture…'), icon: 'lucide:image-plus', disabled: !tk, description: tip('In the notes, at the caret: a file’s path or a resource’s reference'), onclick: () => notes?.insertPicture() },
        { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: !tk, description: tip('With its subtasks'), onclick: () => remove() }
    ];

    const view_menu = (): MenuButtonItem[] => [
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'pin', label: t('Keep This Task Here'), icon: 'lucide:pin', checked: space.pinned, disabled: !tk && !space.pinned, description: tip('Choosing a task in a Tasks editor leaves this area as it is'), onclick: pin },
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', separator: true, onclick: () => void loadTasks() },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
        if (e.key.toLowerCase() !== 'n') return;
        space.sidebar = !space.sidebar;
        e.preventDefault();
    }

    const toggle = (open: boolean) => {
        setSection(space, 'history', open);
    };

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [
    { id: 'task', label: t('Task'), items: task_menu },
    { id: 'view', label: t('View'), items: view_menu }
]}>
    {#snippet centre()}
        <DataBlockSelector
            icon={tk ? status(tk).icon : 'lucide:square-check-big'}
            noun={t('task')}
            heading={t('Tasks')}
            browser={browse_menu}
            onbrowse={() => void loadTasks()}
            name={tk?.title}
            placeholder={t('No task')}
            onrename={(name) => tk && void updateTask(tk.id, { title: name }, t('Rename Task'))}
            onnew={phone ? undefined : () => void newTask()}
            pin={phone ? undefined : { pinned: !!space.pinned, disabled: !tk && !space.pinned, onclick: pin, label: t('Keep this task here'), tooltip: space.pinned ? tip('Kept here: choosing a task in a Tasks editor leaves this area') : tip('Keep this task here, whatever task is chosen elsewhere') }}
        />
    {/snippet}
    {#snippet right()}
        <!-- On a phone, Run is its icon and Keep This Task Here is in the View menu, so the header fits. -->
        {#if tk}
            {@const tooltip = tk.run?.workflow ? tip('Run the workflow that does it') : runnable ? tip('Send it to its agent; the reply goes to a chat') : tip('Choose a workflow in the sidebar, or assign it to an agent')}
            {#if phone}
                <Button size="xs" compact variant="ghost" icon="lucide:play" disabled={!runnable} aria_label={t('Run')} {tooltip} onclick={() => void runTask(tk.id)} />
            {:else}
                <Button size="xs" compact variant="ghost" icon="lucide:play" disabled={!runnable} {tooltip} onclick={() => void runTask(tk.id)}>{t('Run')}</Button>
            {/if}
        {/if}
        <HeaderToggles
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar), tooltip: tip('Sidebar: its settings ({key})', { key: t('N', null, 'key') }) }}
        />
    {/snippet}
</AreaHeader>

<div class="tk" style={regionLook(area)}>
    <div class="tk-main nowheel" role="region" aria-label={t('Task')}>
        {#if tk}
            <div class="tk-page">
                <div class="tk-path">
                    <Icon icon={list ? listIcon(list) : 'lucide:list'} size="0.85rem" colour={iconColour(list?.icon_colour)} />
                    <div {@attach edit('list', locked)}>{list?.name ?? t('A list')}</div>
                    {#each parents as p (p.id)}
                        <Icon icon="lucide:chevron-right" size="0.75rem" colour="currentColor" />
                        <button type="button" class="tk-link" onclick={() => go(p.id)}>{p.title}</button>
                    {/each}
                </div>

                <div class="tk-head">
                    <Checkbox round checked={tk.category === 'done'} aria_label={tk.category === 'done' ? t('Open it again') : t('Mark it done')} onchange={(v) => tk && void setStatus(tk, v ? 'done' : 'open')} />
                    {#if tk.icon}
                        <div class="tk-icon" role="img" aria-label={t('Icon')} {@attach edit('icon')}><Icon icon={tk.icon} size="1.2rem" colour={iconColour(tk.icon_colour)} /></div>
                    {/if}
                    <div class="tk-title" class:is-finished={!isOpen(tk)} role="heading" aria-level="2"><span {@attach edit('title', locked)}>{tk.title}</span></div>
                </div>

                <div class="tk-facts">
                    <div class="tk-fact" style="color: {status(tk).colour}" {@attach edit('status', locked)}><Icon icon={status(tk).icon} size="0.85rem" colour="currentColor" />{status(tk).label}</div>
                    {#if priority}
                        <div class="tk-fact" style="color: {priority.colour}" {@attach edit('priority', locked)}><Icon icon={priority.icon} size="0.85rem" colour="currentColor" />{priority.label}</div>
                    {/if}
                    {#if tk.due}
                        {@const due = dueBucket(tk)}
                        <div class="tk-fact" class:is-overdue={due === 'overdue' && isOpen(tk)} class:is-today={due === 'today' && isOpen(tk)} {@attach edit('due', locked)}>
                            <Icon icon="lucide:calendar" size="0.85rem" colour="currentColor" />{dueText(tk.due)}
                        </div>
                    {/if}
                    <div class="tk-fact" {@attach edit('assignee')}><Icon icon={tk.assignee?.startsWith('agent:') ? 'lucide:bot' : 'lucide:user'} size="0.85rem" colour="currentColor" />{assignee(tk.assignee)}</div>
                    {#each tk.tags as tag (tag)}<div class="tk-fact tk-tag" {@attach edit('tags', locked)}>#{tag}</div>{/each}
                </div>

                <TaskNotes bind:this={notes} {area} task={tk} />

                <TaskSubtasks bind:this={subtasks} {area} task={tk} ongo={go} />

                <TaskWork {area} task={tk} />

                <CollapsibleSection title={t('History')} description={tip('The last 30 changes: who changed what')}
                    open={!space.closed.includes('history')} ontoggle={toggle}>
                    <Timeline compact items={history} />
                </CollapsibleSection>
            </div>
        {:else if tasks.loaded}
            <div class="tk-empty">
                <Icon icon="lucide:square-check-big" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{space.pinned ? t('The task kept here is gone.') : t('No task chosen.')}</div>
                <div class="tk-hint">{t('Choose a task in a Tasks editor and it shows here, or double-click one to open it. Its notes, subtasks, chats, runs and history are here, its settings in the sidebar.')}</div>
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'task', label: t('Task'), icon: 'lucide:square-check-big' }]} onclose={() => (space.sidebar = false)}>
            {#if tk}
                <TaskSidebar task={tk} full={false} onselect={go} />
            {:else}
                <div class="esb-empty">{t('No task chosen.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

<style>

    .tk {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .tk-main {
        flex:       1;
        min-width:  0;
        overflow-y: auto;
        padding:    var(--space-md);
    }

    .tk-page {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
        width:          100%;
        max-width:      46rem;
        margin:         0 auto;
        padding:        var(--space-md);
        min-width:      0;
        border-radius:  var(--radius-md);
        background:     color-mix(in srgb, var(--colour-bg-surface) var(--region-opacity), transparent);
        backdrop-filter: blur(var(--region-blur));
        font-size:      var(--font-size-xs);
    }

    .tk-path {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-2xs);
        color:       var(--colour-text-tertiary);
    }

    .tk-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        margin-top:  calc(-1 * var(--space-xs));
    }

    .tk-title {
        min-width:   0;
        font-size:   var(--font-size-lg);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        overflow-wrap: anywhere;
    }

    .tk-icon { display: flex; }

    .tk-title.is-finished { color: var(--colour-text-tertiary); text-decoration: line-through; }

    .tk-facts {
        display:   flex;
        flex-wrap: wrap;
        gap:       var(--space-xs) var(--space-md);
        color:     var(--colour-text-secondary);
    }

    .tk-fact {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .tk-fact.is-overdue { color: var(--colour-feedback-error); }
    .tk-fact.is-today { color: var(--colour-feedback-warning); }
    .tk-tag { color: var(--colour-text-tertiary); }

    .tk-link {
        all:           unset;
        border-radius: var(--radius-sm);
        cursor:        pointer;
    }

    .tk-link:hover { text-decoration: underline; }
    .tk-link:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .tk-hint {
        flex-shrink: 0;
        color:       var(--colour-text-tertiary);
    }

    .tk-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      28rem;
        margin:         var(--space-xl) auto;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .tk-empty .tk-hint { font-size: var(--font-size-xs); flex-shrink: 1; }

</style>
