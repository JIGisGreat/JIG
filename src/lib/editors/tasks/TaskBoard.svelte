<!-- The Tasks editor's board view (docs/editors/tasks.md#the-tasks): a column for each of the
     list's statuses, or in All Lists for each name (docs/editors/tasks.md#statuses), every status
     shown whatever the filter's status says. Drag a card to another column to change its
     status; its place in its list stays, and a selected card takes every one selected. Subtasks
     are cards of their own, saying whose they are. A column draws only the cards in view of its
     scroll, and the selected card is scrolled into view. -->
<script lang="ts">
    import { untrack } from 'svelte';

    import { missingText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { iconColour } from '#lib/app/appearance.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import KanbanCard from '#lib/components/KanbanCard.svelte';
    import KanbanColumn from '#lib/components/KanbanColumn.svelte';
    import { assigneeText, canRun, dueBucket, dueText, findList, findTask, isOpen, runTask, setStatus, statusFor, TASK_DRAG_TYPE, type StatusView, type Task } from './tasks.svelte.ts';

    interface Props {
        /** Each status and the tasks in it that pass the filter. */
        columns:   { status: StatusView; cards: Task[] }[];
        /** The task shown, brought into view. */
        selected:  string | null;
        /** Every task selected, the one shown among them. */
        marked:    ReadonlySet<string>;
        all:       boolean;
        now:       Date;
        onselect:  (id: string, e: MouseEvent) => void;
        /** Several cards dropped on a column: each of them given its status. */
        onstatus:  (status: StatusView) => void;
        /** Show it in a Task editor (double-click). */
        onopen:    (id: string) => void;
        oncontext: (tk: Task, e: MouseEvent) => void;
    }

    let { columns, selected, marked, all, now, onselect, onstatus, onopen, oncontext }: Props = $props();

    function context(tk: Task): string | undefined {
        const parent = tk.parent ? findTask(tk.parent) : undefined;
        const list = all ? findList(tk.list)?.name : undefined;
        if (parent) return list ? t('In “{parent}” · {list}', { parent: parent.title, list }) : t('In “{parent}”', { parent: parent.title });
        return list;
    }

    const shown: Record<string, KanbanColumn<Task> | undefined> = $state({});

    /** Where the selected task is: its column and its place there. */
    function placeOf(id: string | null): { key: string; index: number } | null {
        if (!id) return null;
        for (const c of columns) {
            const index = c.cards.findIndex((tk) => tk.id === id);
            if (index >= 0) return { key: c.status.key, index };
        }
        return null;
    }

    // The selected task is brought into view (Up and Down, a new one, or a link to it from
    // elsewhere): when it's chosen, or once it's on the board, not each time the board changes.
    const there = $derived(!!placeOf(selected));
    $effect(() => {
        const id = selected;
        if (!there) return;
        untrack(() => {
            const at = placeOf(id);
            if (at) shown[at.key]?.reveal(at.index);
        });
    });

    /** A card dropped on a column takes its own list's status of the column's name. */
    function dropped(status: StatusView, id: string) {
        const tk = findTask(id);
        if (tk && marked.size > 1 && marked.has(tk.id)) onstatus(status);
        else if (tk && statusFor(tk, status) !== tk.status) void setStatus(tk, statusFor(tk, status));
    }

</script>

<div class="tb nowheel">
    {#each columns as { status: s, cards } (s.key)}
        <KanbanColumn bind:this={shown[s.key]} compact title={s.label} count={cards.length} colour={s.colour} drag_type={TASK_DRAG_TYPE} ondrop={(id) => dropped(s, id)} items={cards} key={(tk) => tk.id}>
            {#snippet card(tk)}
                {@const due = tk.due && isOpen(tk) ? dueBucket(tk, now) : 'none'}
                <KanbanCard
                    compact
                    drag_type={TASK_DRAG_TYPE}
                    card={{
                        id: tk.id,
                        title: tk.title,
                        tags: tk.tags,
                        priority: tk.priority ?? undefined,
                        assignee: tk.assignee === 'user' ? undefined : assigneeText(tk.assignee),
                        due_date: tk.due ? dueText(tk.due, now) : undefined,
                        icon: tk.icon ?? undefined,
                        icon_colour: iconColour(tk.icon_colour)
                    }}
                    selected={marked.has(tk.id)}
                    muted={!isOpen(tk)}
                    context={context(tk)}
                    assignee_icon={tk.assignee ? 'lucide:bot' : 'lucide:user-x'}
                    due_tone={due === 'overdue' ? 'error' : due === 'today' ? 'warning' : 'normal'}
                    onclick={(e) => onselect(tk.id, e)}
                    ondblclick={() => onopen(tk.id)}
                    oncontextmenu={(e) => oncontext(tk, e)}
                >
                    {#snippet leading()}
                        <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
                        <div class="tb-check" onclick={(e) => e.stopPropagation()}>
                            <Checkbox compact round checked={tk.category === 'done'} aria_label={tk.category === 'done' ? t('Open it again') : t('Mark it done')} onchange={(v) => void setStatus(tk, v ? 'done' : 'open')} />
                        </div>
                    {/snippet}
                    {#snippet actions()}
                        {#if tk.run?.workflow || canRun(tk)}
                            <Button
                                size="xs" compact variant="ghost" icon="lucide:play"
                                disabled={!canRun(tk)}
                                tooltip={tk.target?.missing ? tip("It can't run: {why}", { why: missingText(tk.target) }) : tk.run?.workflow ? (tk.target?.name ? tip('Run “{name}”', { name: tk.target.name }) : tip('Run its workflow')) : tip('Send it to its agent')}
                                aria_label={t('Run')}
                                onclick={(e: MouseEvent) => { e.stopPropagation(); void runTask(tk.id); }}
                            />
                        {/if}
                    {/snippet}
                </KanbanCard>
            {/snippet}
        </KanbanColumn>
    {/each}
</div>

<style>

    .tb {
        display:    flex;
        gap:        var(--space-xs);
        height:     100%;
        box-sizing: border-box;
        padding:    var(--space-xs);
        overflow-x: auto;
    }

    .tb-check {
        display:    flex;
        padding-top: 2px;
    }

</style>
