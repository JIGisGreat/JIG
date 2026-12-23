<!-- The Tasks editor's list view (docs/editors/tasks.md#the-tasks): tasks grouped by status, each
     with its subtasks indented under it. A group is the status of the top-level task, so a subtask
     stays under its parent whatever its own status. Click the check box to complete a task;
     double-click to show it in a Task editor; F2 renames it; drag a task onto the top or bottom of
     another to put it there, or onto its middle to make it a subtask. Click, Ctrl+click and
     Shift+click select tasks as a list's rows are (`marked`, the TasksView's `Picking`). -->
<script lang="ts">
    import { missingText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import { dropZone, type DropZone } from '#lib/utils/drop_zone.ts';
    import { iconColour } from '#lib/app/appearance.svelte.ts';
    import { tick, untrack } from 'svelte';
    import {
        assigneeText, canRun, dueBucket, dueText, findList, findTask, isOpen, listIcon, plainStatus, PRIORITIES, runTask, setStatus, statusOf,
        subtreeOf, TASK_DRAG_TYPE, updateTask, placeOf, type StatusView, type Task, type TaskRow
    } from './tasks.svelte.ts';

    interface Props {
        sections:  { status: StatusView; rows: TaskRow[] }[];
        selected:  string | null;
        /** Every task selected, the one shown among them. */
        marked:    ReadonlySet<string>;
        /** Tasks whose subtasks are hidden. */
        folded:    string[];
        /** Status groups that are closed, by their keys. */
        closed:    string[];
        /** Every list is shown: say which each task is in. */
        all:       boolean;
        now:       Date;
        onselect:  (id: string, e: MouseEvent) => void;
        /** Show it in a Task editor (double-click). */
        onopen:    (id: string) => void;
        onfold:    (id: string) => void;
        onsection: (status: string) => void;
        oncontext: (tk: Task, e: MouseEvent) => void;
        /** Ticked off (`done`) or opened again with its check box, before it's saved. */
        onticked?: (tk: Task, done: boolean) => void;
    }

    let { sections, selected, marked, folded, closed, all, now, onselect, onopen, onfold, onsection, oncontext, onticked }: Props = $props();

    const priority = (tk: Task) => PRIORITIES.find((p) => p.value === tk.priority);

    // The sections and their rows as one list, drawn only where it's in view once it's long.
    type Entry = { key: string; section?: Props['sections'][number]; row?: TaskRow };
    const entries = $derived.by(() => {
        const out: Entry[] = [];
        for (const s of sections) {
            out.push({ key: `section:${s.status.key}`, section: s });
            if (!closed.includes(s.status.key)) for (const r of s.rows) out.push({ key: r.task.id, row: r });
        }
        return out;
    });
    let list: VirtualList<Entry> | undefined = $state();

    // The selected task is brought into view (Up and Down, or a link to it from elsewhere).
    $effect(() => {
        const id = selected;
        if (id) untrack(() => list?.reveal(entries.findIndex((e) => e.key === id)));
    });

    // ── Renaming ─────────────────────────────────────────────────────────────

    let renaming = $state<string | null>(null);
    let root: HTMLDivElement | undefined = $state();

    export async function rename(id: string) {
        renaming = id;
        list?.reveal(entries.findIndex((e) => e.key === id));
        await tick();
        const input = root?.querySelector<HTMLInputElement>('.tr-rename input');
        input?.focus();
        input?.select();
    }

    function finish(tk: Task, e: Event) {
        if (renaming !== tk.id) return;
        renaming = null;
        const title = (e.currentTarget as HTMLInputElement).value.trim();
        if (title && title !== tk.title) void updateTask(tk.id, { title }, t('Rename Task'));
    }

    function rename_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') renaming = null;
    }

    // ── Dragging ─────────────────────────────────────────────────────────────

    let drop = $state<{ id: string; zone: DropZone } | null>(null);
    let dragging: string | null = null;

    function dragstart(e: DragEvent, tk: Task) {
        if (renaming === tk.id) return e.preventDefault();
        dragging = tk.id;
        e.dataTransfer?.setData(TASK_DRAG_TYPE, tk.id);
        if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
    }

    /** The dragged task can't go into its own subtasks. */
    function allowed(target: Task): boolean {
        const moving = findTask(dragging);
        const list = moving && findList(moving.list);
        if (!moving || !list) return true;
        return !subtreeOf(list, moving.id).some((x) => x.id === target.id);
    }

    function dragover(e: DragEvent, tk: Task) {
        if (!e.dataTransfer?.types.includes(TASK_DRAG_TYPE) || !allowed(tk)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        drop = { id: tk.id, zone: dropZone(e, true) };
    }

    function dropped(e: DragEvent, target: Task) {
        const zone = drop?.zone;
        drop = null;
        const tk = findTask(e.dataTransfer?.getData(TASK_DRAG_TYPE));
        if (!tk || !zone || tk.id === target.id) return;
        e.preventDefault();
        if (zone === 'inside') {
            void updateTask(tk.id, { list: target.list, parent: target.id }, t('Make Subtask'));
        } else if (zone === 'before') {
            void updateTask(tk.id, { list: target.list, parent: target.parent, before: target.id }, t('Move Task'));
        } else {
            // After it and its subtasks: before whatever follows them.
            const next = placeOf(target.id)?.before ?? null;
            if (next === tk.id) return;
            void updateTask(tk.id, { list: target.list, parent: target.parent, before: next }, t('Move Task'));
        }
    }

    function dragend() {
        dragging = null;
        drop = null;
    }

</script>

<div class="tr" bind:this={root} role="tree" aria-label={t('Tasks')}>
    <VirtualList bind:this={list} items={entries} key={(e) => e.key}>
        {#snippet children(e)}
            {#if e.section}
                {@const s = e.section}
                {@const info = s.status}
                {@const open = !closed.includes(info.key)}
                <button type="button" class="tr-section" onclick={() => onsection(info.key)} aria-expanded={open}>
                    <TreeArrow {open} />
                    <Icon icon={info.icon} size="0.8rem" colour={info.colour} />
                    <div>{info.label}</div>
                    <div class="tr-count">{s.rows.length}</div>
                </button>
            {:else if e.row}
                {@const r = e.row}
                {@const tk = r.task}
                {@const p = priority(tk)}
                {@const due = tk.due ? dueBucket(tk, now) : 'none'}
                {@const finished = !isOpen(tk)}
                <!-- svelte-ignore a11y_click_events_have_key_events -->
                <div
                    class="tr-row"
                    class:is-selected={marked.has(tk.id)}
                    class:is-dim={r.dim}
                    class:is-fading={r.fading}
                    class:is-finished={finished}
                    class:drop-before={drop?.id === tk.id && drop.zone === 'before'}
                    class:drop-after={drop?.id === tk.id && drop.zone === 'after'}
                    class:drop-inside={drop?.id === tk.id && drop.zone === 'inside'}
                    style="--depth: {r.depth}"
                    role="treeitem"
                    aria-selected={marked.has(tk.id)}
                    data-task={tk.id}
                    aria-level={r.depth + 1}
                    aria-expanded={r.children ? !folded.includes(tk.id) : undefined}
                    tabindex="-1"
                    draggable="true"
                    onclick={(e) => onselect(tk.id, e)}
                    ondblclick={() => onopen(tk.id)}
                    oncontextmenu={(e) => oncontext(tk, e)}
                    ondragstart={(e) => dragstart(e, tk)}
                    ondragover={(e) => dragover(e, tk)}
                    ondragleave={() => (drop = drop?.id === tk.id ? null : drop)}
                    ondrop={(e) => dropped(e, tk)}
                    ondragend={dragend}
                >
                    <TreeArrow
                        open={!folded.includes(tk.id)}
                        leaf={!r.children}
                        size="0.75rem"
                        box="0.9rem"
                        ontoggle={() => onfold(tk.id)}
                    />
                    <!-- svelte-ignore a11y_no_static_element_interactions -->
                    <div class="tr-check" onclick={(e) => e.stopPropagation()}>
                        <Checkbox
                            compact
                            round
                            checked={tk.category === 'done'}
                            aria_label={tk.category === 'done' ? t('Open it again') : t('Mark it done')}
                            onchange={(v) => { onticked?.(tk, v); void setStatus(tk, v ? 'done' : 'open'); }}
                        />
                    </div>
                    {#if !plainStatus(tk)}
                        {@const st = statusOf(tk)}
                        {#if st}
                            <div class="tr-icon" role="img" aria-label={st.label} data-tooltip={st.label}><Icon icon={st.icon} size="0.8rem" colour={st.colour} /></div>
                        {/if}
                    {/if}
                    {#if p}
                        <div class="tr-icon" role="img" aria-label={t('{priority} priority', { priority: p.label })} data-tooltip={tip('{priority} priority', { priority: p.label })}><Icon icon={p.icon} size="0.8rem" colour={p.colour} /></div>
                    {/if}
                    {#if tk.icon}
                        <div class="tr-icon tr-own"><Icon icon={tk.icon} size="0.85rem" colour={iconColour(tk.icon_colour)} /></div>
                    {/if}
                    {#if renaming === tk.id}
                        <div class="tr-rename">
                            <TextField compact aria_label={t('Title')} value={tk.title} onblur={(e) => finish(tk, e)} onkeydown={rename_keys} />
                        </div>
                    {:else}
                        <div class="tr-title" translate="no">{tk.title}</div>
                    {/if}
                    {#if r.children && folded.includes(tk.id)}
                        <div class="tr-meta">{t(['{n} subtask', '{n} subtasks'], { n: r.children })}</div>
                    {/if}
                    {#if tk.notes.trim()}
                        <div class="tr-icon tr-meta" role="img" aria-label={t('Has notes')} data-tooltip={tip('Has notes')}><Icon icon="lucide:sticky-note" size="0.75rem" colour="currentColor" /></div>
                    {/if}
                    <div class="tr-end">
                        {#each tk.tags as tag (tag)}
                            <div class="tr-tag">{tag}</div>
                        {/each}
                        {#if all}
                            {@const in_list = findList(tk.list)}
                            {#if in_list}
                                <div class="tr-meta"><Icon icon={listIcon(in_list)} size="0.75rem" colour={iconColour(in_list.icon_colour)} />{in_list.name}</div>
                            {/if}
                        {/if}
                        {#if tk.due}
                            <div class="tr-due tr-due-{finished ? 'none' : due}" data-tooltip={tip('Due {when}', { when: tk.due.replace('T', ' ') })}>
                                <Icon icon="lucide:calendar" size="0.75rem" colour="currentColor" />
                                {dueText(tk.due, now)}
                            </div>
                        {/if}
                        {#if tk.assignee !== 'user'}
                            <div class="tr-meta" role="img" aria-label={t('Assigned to {who}', { who: assigneeText(tk.assignee) })} data-tooltip={tip('Assigned to {who}', { who: assigneeText(tk.assignee) })}>
                                <Icon icon={tk.assignee ? 'lucide:bot' : 'lucide:user-x'} size="0.8rem" colour="currentColor" />
                            </div>
                        {/if}
                        {#if tk.run?.workflow || canRun(tk)}
                            <Button
                                size="xs" compact variant="ghost" icon="lucide:play"
                                disabled={!canRun(tk)}
                                tooltip={tk.target?.missing ? tip("It can't run: {why}", { why: missingText(tk.target) }) : tk.run?.workflow ? (tk.target?.name ? tip('Run “{name}”', { name: tk.target.name }) : tip('Run its workflow')) : tip('Send it to its agent')}
                                aria_label={t('Run')}
                                onclick={(e: MouseEvent) => { e.stopPropagation(); void runTask(tk.id); }}
                            />
                        {/if}
                    </div>
                </div>
            {/if}
        {/snippet}
    </VirtualList>
</div>

<style>

    .tr {
        display:        flex;
        flex-direction: column;
        padding-bottom: var(--space-md);
        font-size:      var(--font-size-xs);
    }

    .tr-section {
        all:         unset;
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        margin-top:  var(--space-xs);
        padding:     var(--space-2xs) var(--space-sm);
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
        cursor:      pointer;
    }

    .tr-section:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .tr-count {
        color:                var(--colour-text-tertiary);
        font-weight:          var(--font-weight-regular);
        font-variant-numeric: tabular-nums;
    }

    .tr-row {
        position:     relative;
        display:      flex;
        align-items:  center;
        gap:          var(--space-xs);
        min-height:   calc(var(--control-compact-height) + 2px);
        padding-block:      0;
        padding-inline:      calc(var(--space-xs) + var(--depth) * 1.25rem) var(--space-sm);
        border-top:   1px solid transparent;
        cursor:       default;
        outline:      none;
    }

    .tr-row:hover { background: var(--colour-state-hover); }
    .tr-row.is-selected { background: var(--colour-state-highlight); }
    .tr-row.is-dim { opacity: 0.55; }
    .tr-row.is-fading { animation: tr-fade 1.5s ease-in forwards; }
    @keyframes tr-fade { to { opacity: 0.25; } }
    :global(:root[data-motion='reduce']) .tr-row.is-fading { animation: none; opacity: 0.4; }
    .tr-row.is-finished .tr-title { color: var(--colour-text-tertiary); text-decoration: line-through; }

    .tr-row.drop-before { box-shadow: inset 0 2px 0 var(--colour-primary); }
    .tr-row.drop-after  { box-shadow: inset 0 -2px 0 var(--colour-primary); }
    .tr-row.drop-inside { box-shadow: inset 0 0 0 1px var(--colour-primary); }


    .tr-check {
        display:     flex;
        flex-shrink: 0;
    }

    .tr-icon {
        display:     flex;
        flex-shrink: 0;
    }

    .tr-title {
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-primary);
    }

    .tr-rename {
        flex:      1;
        min-width: 8rem;
    }

    .tr-end {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        margin-inline-start: auto;
        flex-shrink: 0;
    }

    .tr-meta {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        color:       var(--colour-text-tertiary);
        white-space: nowrap;
    }

    .tr-tag {
        padding:       0 var(--space-xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-pill);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-2xs);
        white-space:   nowrap;
    }

    .tr-due {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        color:       var(--colour-text-secondary);
        white-space: nowrap;
    }

    .tr-due-overdue { color: var(--colour-feedback-error); }
    .tr-due-today   { color: var(--colour-feedback-warning); }

</style>
