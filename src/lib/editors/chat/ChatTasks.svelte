<!-- The chat's working tasks in its sidebar (docs/editors/chat/chat-editor.md#sidebar-n): the list
     an agent keeps for the chat (docs/automation/tasks.md#chats-lists), each with its subtasks
     under it, ticked off here as in the Tasks editor. Double-click one to show it in a Task editor.
     Nothing is drawn until the chat has a list. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import { isOpen, loadTasks, setStatus, showTask, tasks, treeOf } from '#lib/editors/tasks/tasks.svelte.ts';

    interface Props {
        chat: string;
    }

    let { chat }: Props = $props();

    // The tasks store is loaded by whichever editor first needs it, then follows changes.
    $effect(() => {
        if (!tasks.loaded) void loadTasks();
    });

    const list = $derived(tasks.lists.find((l) => l.chat === chat));
    const rows = $derived(list ? treeOf(list) : []);
    const done = $derived(rows.filter((r) => r.task.category === 'done').length);

</script>

{#if list && rows.length}
    <div class="ct-head">
        <div class="ct-heading">{t('Tasks')}</div>
        <div class="ct-count">{t('{done} of {all} done', { done, all: rows.length })}</div>
    </div>
    <div class="ct-list">
        {#each rows as { task, depth } (task.id)}
            <!-- svelte-ignore a11y_no_static_element_interactions -->
            <div class="ct-row" class:is-finished={!isOpen(task)} style:padding-left="{depth * 1.1}rem" ondblclick={() => void showTask(task.id)}>
                <Checkbox
                    compact
                    round
                    checked={task.category === 'done'}
                    aria_label={task.category === 'done' ? t('Open it again') : t('Mark it done')}
                    onchange={(v) => void setStatus(task, v ? 'done' : 'open')}
                />
                <div class="ct-title" data-tooltip={tip('Double-click to show it in a Task editor')}>{task.title}</div>
            </div>
        {/each}
    </div>
    <div class="ct-rule"></div>
{/if}

<style>

    .ct-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .ct-heading {
        flex:        1;
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .ct-count { color: var(--colour-text-tertiary); font-variant-numeric: tabular-nums; }

    .ct-list {
        display:        flex;
        flex-direction: column;
        gap:            1px;
    }

    .ct-row {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-height:  var(--control-compact-height);
        min-width:   0;
    }

    .ct-title {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .ct-row.is-finished .ct-title {
        color:           var(--colour-text-tertiary);
        text-decoration: line-through;
    }

    .ct-rule { border-top: var(--border-width-sm) solid var(--colour-border-default); margin-block: var(--space-2xs); }

</style>
