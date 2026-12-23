<!-- The Chats list (docs/editors/chat/chats-list.md), like Blender's Outliner for conversations:
     the Chats editor's body, and a Chat editor's toolbar (T). At the top, New Chat and Temporary
     Chat; then, each folding away, **Pinned** chats, pinned **Agents** (a click starts a chat with
     one), the user's **Folders** (nested; drag chats and folders onto them) and **Recent**, the
     rest newest first under Today, Yesterday and so on. Each chat shows once: pinned, else in its
     folder, else in Recent. Searching (titles and messages) shows the matches as one list.

     Clicking a chat shows it (`onshow`); double-click or F2 renames, X deletes (a chat asking
     first; a folder gives what it held to its parent, and undo puts it back), right-click for the
     rest. Chats are selected as the File Browser's files are (`app/select-many.ts`), the one
     shown among them (a click on empty space leaves it alone), and its actions and a drag take
     every one. Temporary chats aren't listed. Its state is the area's (`chatsSpace`), kept by a
     ChatListView (chat-list.svelte.ts). -->
<script lang="ts">

    import ProjectFilter from '#lib/app/ProjectFilter.svelte';
    import { onPhone } from '#lib/app/phone/phone.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { untrack } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import Select from '#lib/components/Select.svelte';
    import VirtualList from '#lib/components/VirtualList.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { boxSelect } from '#lib/app/select-many.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import AgentRow from '#lib/editors/agents/AgentRow.svelte';
    import { followLoaded } from '#lib/editors/agents/models.svelte.ts';
    import ChatFolderRow from './ChatFolderRow.svelte';
    import ChatRow from './ChatRow.svelte';
    import ChatSection from './ChatSection.svelte';
    import { agentItems, chatMenu, keydown, rowItems } from './chat-list-menus.ts';
    import { ChatListView, type Entry } from './chat-list.svelte.ts';
    import { agents, findAgent, loadAgents } from './agents.svelte.ts';
    import { chatFolders, chatList, loadFolders, onChatMade, showChat, type ChatSummary, type NewChat } from './chats.svelte.ts';

    interface Props {
        area:     AreaLeaf;
        /** In a Chat editor's toolbar: its own search and filter at the top, and its keys only
            while the pointer is over it, as Blender's regions take keys under the pointer. */
        toolbar?: boolean;
        /** The chat shown beside it (a Chat editor's), selected in the list. */
        current?: string | null;
        /** Show a chat: in the workspace's Chat editors from a Chats editor, in its own area from
            a Chat editor's toolbar. */
        onshow?:  (id: string) => void;
        /** Show a new chat, which its first message saves: as `onshow` shows one. */
        onnew?:   (chat: NewChat) => void;
    }

    let { area, toolbar = false, current = null, onshow = (id) => void showChat(id), onnew = (c) => void showChat(c) }: Props = $props();

    // svelte-ignore state_referenced_locally
    const cl = new ChatListView(area, () => ({ onshow, onnew }));
    // On a phone a tap opens the chat, the one shown too (after Back), and renaming is in its menu.
    const phone = $derived(onPhone());
    const { space } = cl;

    // The chat shown beside it is the one selected, and so is a new one started here once made.
    $effect(() => {
        if (current) space.selected = current;
    });
    $effect(() => onChatMade((c) => cl.made(c)));

    void loadAgents();
    if (!chatFolders.loaded) void loadFolders();
    // The loaded dot on each agent's avatar.
    $effect(followLoaded);

    $effect(() => {
        void chatList.changes;
        cl.loadChats();
    });

    let list: VirtualList<Entry> | undefined = $state();

    // The selected chat is brought into view (Up and Down, or shown from elsewhere).
    $effect(() => {
        const id = space.selected;
        if (id) untrack(() => list?.reveal(cl.entries.findIndex((e) => e.key === id)));
    });

    const box = boxSelect('data-chat', () => cl.pk.chosen, (ids) => cl.pk.choose(ids), () => cl.pk.selectAll(false));

    const filters = $derived([{ value: 'all', label: t('All Agents') }, ...agents.list.map((a) => ({ value: a.key, label: a.name }))]);

    /** The Chat menu's items: new chats and folders, pinned agents, and the selection's. */
    export const menu = () => chatMenu(cl);

    // The pointer is over the list: a toolbar's keys are only then.
    let inside = false;

</script>

<svelte:window onkeydown={(e) => keydown(cl, e, !toolbar || inside)} />

{#snippet chatRow(c: ChatSummary, depth: number)}
    <ChatRow
        chat={c}
        {depth}
        selected={cl.pk.marked.has(c.id)}
        renaming={cl.renaming === c.id}
        onrename={(t) => cl.renamed(c, t)}
        onclick={(e) => (phone ? cl.select(c) : cl.clicked(e, c))}
        ondblclick={() => { if (!phone) cl.renaming = c.id; }}
        ondragstart={(e) => cl.dragChat(e, c)}
        oncontextmenu={(e) => {
            e.preventDefault();
            e.stopPropagation();
            if (!cl.pk.marked.has(c.id)) { space.picked = [c.id]; space.selected = c.id; }
            openContextMenu(e.clientX, e.clientY, rowItems(cl, c), cl.pk.many ? t(['{n} chat', '{n} chats'], { n: cl.pk.chosen.length }) : c.title || t('New chat'));
        }}
    />
{/snippet}

{#snippet long()}
    <VirtualList bind:this={list} items={cl.entries} key={(e) => e.key}>
        {#snippet children(e)}
            {#if e.chat}{@render chatRow(e.chat, 0)}{:else}<div class="cl-heading">{e.heading}</div>{/if}
        {/snippet}
    </VirtualList>
{/snippet}

<div class="cl nowheel" class:is-toolbar={toolbar} role="listbox" aria-label={t('Chats')} aria-multiselectable="true" tabindex="-1" {@attach box}
    onpointerenter={() => (inside = true)} onpointerleave={() => (inside = false)}>
    {#if toolbar}
        <div class="cl-search">
            <!-- The engine searches, once typing settles. -->
            <SearchInput compact fill aria_label={t('Search chats')} settle={200} bind:value={space.search} />
            <FilterButton active={space.filter !== 'all'} label={filters.find((f) => f.value === space.filter)?.label} onreset={() => (space.filter = 'all')}>
                <Select compact label={t('Agent')} value={space.filter} options={filters} onchange={(o) => { if (o) space.filter = o.value; }} />
                <ProjectFilter checked={!!space.all_projects} onchange={(c) => (space.all_projects = c)} />
            </FilterButton>
        </div>
    {/if}
    <div class="cl-start">
        <Button size="sm" compact variant="outline" icon="lucide:message-square-plus" tooltip={findAgent(cl.startAgent()) ? tip('A new chat with {agent}', { agent: findAgent(cl.startAgent())!.name }) : tip('A new chat with the first agent')} onclick={() => void cl.start(false)}>{t('New Chat')}</Button>
        <Button size="sm" compact variant="ghost" icon="lucide:message-square-dashed" tooltip={tip('Not listed, and deleted when you leave it')} onclick={() => void cl.start(true)}>{t('Temporary Chat')}</Button>
    </div>

    {#if chatList.error}
        <div class="cl-empty">
            <Icon icon="lucide:database-zap" size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{t("Chats can't be read: {error}", { error: chatList.error })}</div>
            <div class="cl-hint">{t('Chats are kept in the database (Preferences › Database).')}</div>
        </div>
    {:else if cl.searching}
        {#if cl.chats.length}
            <div class="cl-heading">{t('Results')}</div>
            {@render long()}
        {:else}
            <div class="cl-empty"><div>{t('No chats match.')}</div></div>
        {/if}
    {:else}
        {#if cl.pinnedChats.length}
            <ChatSection {cl} id="pinned" label={t('Pinned')} icon="lucide:pin" count={cl.pinnedChats.length} drop_target />
            {#if !cl.isClosed('pinned')}
                {#each cl.pinnedChats as c (c.id)}{@render chatRow(c, 0)}{/each}
            {/if}
        {/if}

        {#if cl.pinnedAgents.length}
            <ChatSection {cl} id="agents" label={t('Agents')} icon="lucide:bot" />
            {#if !cl.isClosed('agents')}
                {#each cl.pinnedAgents as a (a.key)}
                    <AgentRow agent={a} no_model
                        onclick={() => void cl.start(false, a.key)}
                        oncontextmenu={(e) => { e.preventDefault(); e.stopPropagation(); openContextMenu(e.clientX, e.clientY, agentItems(cl, a), a.name); }} />
                {/each}
            {/if}
        {/if}

        <ChatSection {cl} id="folders" label={t('Folders')} icon="lucide:folders" drop_target add={{ title: t('New Folder'), onclick: () => void cl.addFolder(null) }} />
        {#if !cl.isClosed('folders')}
            {#each cl.tree as r (r.kind === 'folder' ? `f:${r.folder.id}` : r.chat.id)}
                {#if r.kind === 'chat'}
                    {@render chatRow(r.chat, r.depth)}
                {:else}
                    <ChatFolderRow {cl} folder={r.folder} depth={r.depth} count={r.count} has={r.has} />
                {/if}
            {:else}
                <div class="cl-hint cl-indent">{t('Drag chats onto a folder to file them.')}</div>
            {/each}
        {/if}

        <ChatSection {cl} id="recent" label={t('Recent')} icon="lucide:history" drop_target />
        {#if !cl.isClosed('recent')}
            {#if cl.entries.length}
                {@render long()}
            {:else}
                <div class="cl-hint cl-indent">{space.filter !== 'all' ? t('No other chats with this agent.') : cl.chats.length ? t('Every chat is pinned or in a folder.') : t('No chats yet.')}</div>
            {/if}
        {/if}
    {/if}
</div>

{#if cl.confirm_many.length}
    <ConfirmDialog
        open
        title={t(['Delete {n} chat?', 'Delete {n} chats?'], { n: cl.confirm_many.length })}
        description={t("Their messages go with them. This can't be undone; Export as Markdown first to keep a copy.")}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void cl.reallyDeleteMany()}
        oncancel={() => (cl.confirm_many = [])}
        onclose={() => (cl.confirm_many = [])}
    />
{/if}

{#if cl.confirm}
    <ConfirmDialog
        open
        title={t('Delete “{name}”?', { name: cl.confirm.title || t('New chat') })}
        description={t("Its messages go with it. This can't be undone; Export as Markdown first to keep a copy.")}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void cl.reallyDelete()}
        oncancel={() => (cl.confirm = null)}
        onclose={() => (cl.confirm = null)}
    />
{/if}

<style>

    .cl {
        display:        flex;
        flex-direction: column;
        gap:            1px;
        flex:           1;
        min-height:     0;
        overflow-y:     auto;
        padding:        var(--space-xs);
    }

    .cl-search {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
        min-width:   0;
        margin-bottom: var(--space-xs);
    }

    .cl-start {
        display:       flex;
        flex-wrap:     wrap;
        gap:           var(--space-xs);
        margin-bottom: var(--space-xs);
    }

    .cl-heading {
        padding:   var(--space-2xs) var(--space-xs) 0;
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-2xs, 0.7rem);
    }

    .cl-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        margin:         var(--space-xl) auto;
        max-width:      24rem;
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .cl-hint   { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }
    .cl-indent { padding: var(--space-2xs) var(--space-md); }

</style>
