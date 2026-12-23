<!-- The Tasks editor's lists (T, docs/editors/tasks.md#layout): All Lists, the Inbox, then the
     user's lists by name, with how many open tasks each has, then chats' lists under a folded
     Chats section (docs/automation/tasks.md#chats-lists), named after their chats. Double-click or F2 to rename; drag a
     task onto a list to move it there; right-click for New, Rename, Icon, Edit Statuses and Delete, as catalogues
     are in the Asset Browser. Each shows its icon in its colour. One synced with an account's
     calendar (docs/communication/calendar.md#tasks-over-caldav) marks what went wrong, changes not
     yet sent or that it can only be read, and offers Sync Now and Remove from JIG. -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';

    import { newName, t, tip } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import TreeArrow from '#lib/components/TreeArrow.svelte';
    import { iconColour } from '#lib/app/appearance.svelte.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { collectionItems } from '#lib/app/collections.svelte.ts';
    import { showChat } from '#lib/editors/chat/chats.svelte.ts';
    import { tick } from 'svelte';
    import { ALL_LISTS, findList, findTask, INBOX, listIcon, TASK_DRAG_TYPE, tasks, updateTask, type TaskListInfo } from './tasks.svelte.ts';
    import { createList, deleteList, renameList, syncList } from './task-lists.svelte.ts';

    interface Props {
        /** The lists, as the editor scopes them to the window's project. */
        lists:    TaskListInfo[];
        /** `all` or a list id. */
        selected: string;
        onselect: (id: string) => void;
        /** The Chats section is open. */
        chats_open: boolean;
        onchats: (open: boolean) => void;
        /** Choose a list's icon. */
        onicon:  (id: string) => void;
        /** Edit a list's statuses. */
        onstatuses: (id: string) => void;
    }

    let { lists, selected, onselect, chats_open, onchats, onicon, onstatuses }: Props = $props();

    const all_open = $derived(lists.reduce((n, l) => n + l.open, 0));
    const mine = $derived(lists.filter((l) => !l.chat));
    const chats = $derived(lists.filter((l) => l.chat));
    const chats_count = $derived(chats.reduce((n, l) => n + l.open, 0));

    // ── Renaming ─────────────────────────────────────────────────────────────

    let renaming = $state<string | null>(null);
    let panel: HTMLDivElement | undefined = $state();

    export async function rename(id: string) {
        if (findList(id)?.chat) return; // named after its chat
        renaming = id;
        await tick();
        const input = panel?.querySelector<HTMLInputElement>('.tl-rename input');
        input?.focus();
        input?.select();
    }

    function finish(e: Event) {
        const id = renaming;
        renaming = null;
        if (id) void renameList(id, (e.currentTarget as HTMLInputElement).value);
    }

    function rename_keys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') renaming = null;
    }

    export async function add() {
        const made = await createList(newName('List'));
        if (!made) return;
        onselect(made.id);
        void rename(made.id);
    }

    function remove(id: string) {
        if (selected === id) onselect(INBOX);
        void deleteList(id);
    }

    function menu(e: MouseEvent, id: string | null) {
        e.preventDefault();
        const list = id ? tasks.lists.find((l) => l.id === id) : undefined;
        const deletable = !!list && list.id !== INBOX;
        const chat = list?.chat;
        openContextMenu(e.clientX, e.clientY, [
            { id: 'new', label: t('New List'), icon: 'lucide:plus', onclick: () => void add() },
            ...(chat && !onWall() ? [{ id: 'chat', label: t('Show Chat'), icon: 'lucide:message-square', onclick: () => void showChat(chat) }] : []),
            ...(list?.account ? [{ id: 'sync', label: t('Sync Now'), icon: 'lucide:refresh-cw', description: tip('Send its changes to {account}’s server and take the server’s', { account: list.account_name ?? '' }), onclick: () => void syncList(list.id) }] : []),
            { id: 'rename', label: t('Rename'), icon: 'lucide:pencil', keys: t('F2', null, 'key'), disabled: !list || !!chat, description: chat ? tip('Named after its chat: rename the chat') : undefined, onclick: () => list && void rename(list.id) },
            { id: 'icon', label: t('Icon…'), icon: 'lucide:smile-plus', disabled: !list, onclick: () => list && onicon(list.id) },
            { id: 'statuses', label: t('Edit Statuses…'), icon: 'lucide:list-todo', disabled: !list, onclick: () => list && onstatuses(list.id) },
            ...(list ? collectionItems([`task_list:${list.id}`], []) : []),
            list?.account
                ? { id: 'delete', label: t('Remove from JIG'), icon: 'lucide:trash-2', separator: true, description: tip('Its tasks stay on the server, and it isn’t added again; Preferences › Connections › Accounts brings it back'), onclick: () => remove(list.id) }
                : { id: 'delete', label: t('Delete'), icon: 'lucide:trash-2', separator: true, disabled: !deletable, description: list?.count ? tip(['Deletes its {n} task too', 'Deletes its {n} tasks too'], { n: list.count }) : undefined, onclick: () => list && remove(list.id) }
        ], list?.name);
    }

    // ── Dropping tasks ───────────────────────────────────────────────────────

    let over = $state<string | null>(null);

    function dragover(e: DragEvent, id: string) {
        if (!e.dataTransfer?.types.includes(TASK_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'move';
        over = id;
    }

    function drop(e: DragEvent, id: string) {
        over = null;
        const task = findTask(e.dataTransfer?.getData(TASK_DRAG_TYPE));
        if (!task || task.list === id) return;
        e.preventDefault();
        void updateTask(task.id, { list: id }, t('Move Task'));
    }

    function keydown(e: KeyboardEvent, id: string) {
        if (e.key === 'F2' && id !== ALL_LISTS) {
            e.preventDefault();
            e.stopPropagation();
            void rename(id);
        } else if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            onselect(id);
        }
    }

</script>

{#snippet list_row(l: TaskListInfo)}
    <div
        class="tl-row"
        class:is-selected={selected === l.id}
        class:is-over={over === l.id}
        role="button"
        tabindex="0"
        data-tooltip={l.id === INBOX ? tip('Where new tasks go unless they name a list') : l.chat ? tip('This chat’s working tasks, named after it') : l.account ? tip('Synced with a calendar of {account}’s', { account: l.account_name ?? '' }) : undefined}
        onclick={() => onselect(l.id)}
        ondblclick={() => void rename(l.id)}
        onkeydown={(e) => keydown(e, l.id)}
        oncontextmenu={(e) => { e.stopPropagation(); onselect(l.id); menu(e, l.id); }}
        ondragover={(e) => dragover(e, l.id)}
        ondragleave={() => (over = over === l.id ? null : over)}
        ondrop={(e) => drop(e, l.id)}
    >
        <Icon icon={listIcon(l)} size="0.9rem" colour={iconColour(l.icon_colour)} />
        {#if renaming === l.id}
            <div class="tl-rename">
                <TextField compact aria_label={t('List name')} value={l.name} onblur={finish} onkeydown={rename_keys} />
            </div>
        {:else}
            <div class="tl-name">{l.name}</div>
        {/if}
        {#if l.error}
            <span class="tl-mark" role="img" aria-label={t('Not synced')} data-tooltip={errorText(l)}><Icon icon="lucide:cloud-alert" size="0.8rem" colour="var(--colour-feedback-warning)" /></span>
        {:else if l.unsent}
            <span class="tl-mark" role="img" aria-label={t('Not synced')} data-tooltip={tip(['{n} change not yet sent to its server', '{n} changes not yet sent to its server'], { n: l.unsent })}><Icon icon="lucide:cloud-off" size="0.8rem" colour="currentColor" /></span>
        {:else if l.read_only}
            <span class="tl-mark" role="img" aria-label={t('Only read')} data-tooltip={tip('Its server lets this list only be read')}><Icon icon="lucide:lock" size="0.8rem" colour="currentColor" /></span>
        {/if}
        <div class="tl-count">{l.open || ''}</div>
    </div>
{/snippet}

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="tl nowheel" bind:this={panel} oncontextmenu={(e) => menu(e, null)}>
    <div
        class="tl-row"
        class:is-selected={selected === ALL_LISTS}
        role="button"
        tabindex="0"
        onclick={() => onselect(ALL_LISTS)}
        onkeydown={(e) => keydown(e, ALL_LISTS)}
    >
        <Icon icon="lucide:layers" size="0.9rem" colour="currentColor" />
        <div class="tl-name">{t('All Lists')}</div>
        <div class="tl-count">{all_open || ''}</div>
    </div>
    {#each mine as l (l.id)}
        {@render list_row(l)}
    {/each}
    {#if chats.length}
        <div
            class="tl-row tl-section"
            role="button"
            tabindex="0"
            aria-expanded={chats_open}
            onclick={() => onchats(!chats_open)}
            onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onchats(!chats_open); } }}
        >
            <TreeArrow open={chats_open} />
            <div class="tl-name">{t('Chats')}</div>
            <div class="tl-count">{chats_open ? '' : chats_count || ''}</div>
        </div>
        {#if chats_open}
            {#each chats as l (l.id)}
                {@render list_row(l)}
            {/each}
        {/if}
    {/if}
    {#each tasks.broken as b (b.id)}
        <div class="tl-row is-broken" data-tooltip={errorText(b)}>
            <Icon icon="lucide:triangle-alert" size="0.9rem" colour="currentColor" />
            <div class="tl-name">{b.id}</div>
        </div>
    {/each}
    <div class="tl-add">
        <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => void add()}>{t('New List')}</Button>
    </div>
</div>

<style>

    .tl {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        overflow-y:     auto;
        padding:        var(--space-xs);
    }

    .tl-row {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        min-height:    var(--control-compact-height);
        padding:       0 var(--space-xs);
        border-radius: var(--radius-sm);
        color:         var(--colour-text-secondary);
        cursor:        pointer;
        outline:       none;
    }

    .tl-row:hover { background: var(--colour-state-hover); }
    .tl-row:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .tl-row.is-selected {
        background: var(--colour-state-highlight);
        color:      var(--colour-text-primary);
    }

    .tl-row.is-over { box-shadow: inset 0 0 0 1px var(--colour-primary); }
    .tl-row.is-broken { color: var(--colour-feedback-error); cursor: default; }
    .tl-section { margin-top: var(--space-xs); }

    .tl-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .tl-rename { flex: 1; min-width: 0; }

    .tl-count {
        color:                var(--colour-text-tertiary);
        font-variant-numeric: tabular-nums;
    }

    .tl-mark { display: inline-flex; color: var(--colour-text-tertiary); }

    .tl-add { margin-top: var(--space-xs); }

</style>
