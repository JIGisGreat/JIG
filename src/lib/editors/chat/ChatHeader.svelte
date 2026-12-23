<!-- The Chat editor's header (docs/editors/chat/chat-editor.md): the chats' browser
     (`chatBrowser`), the chat's name, Keep Chat for a temporary one, Stop while a reply is written,
     and the Chat and View menus, with Delete's confirmation. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import { onPhone } from '#lib/app/phone/phone.svelte.ts';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { showWorkflow } from '#lib/graph/show-workflow.ts';
    import type { AgentInfo } from './agents.svelte.ts';
    import { chatBrowser } from './chat-browser.ts';
    import { chatItems } from './chat-menu.ts';
    import { latestSearch } from './latest-search.ts';
    import {
        changeChat, chatList, chatSpace, deleteChat, keepChat, listChats, regenerate, setChatPicture, stopTurn,
        type ChatMessage, type ChatSummary
    } from './chats.svelte.ts';
    import type { OpenChat } from './open-chat.svelte.ts';

    interface Props {
        area:      AreaLeaf;
        open:      OpenChat | null;
        chat:      ChatSummary | null;
        agent:     AgentInfo | undefined;
        busy:      boolean;
        lastReply: ChatMessage | undefined;
        /** Start a new chat here. */
        onstart:   (temporary: boolean) => void;
        /** Choose a chat's background picture. */
        onpicture: (chat: ChatSummary) => void;
    }

    let { area, open, chat, agent, busy, lastReply, onstart, onpicture }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = chatSpace(area);
    const phone = $derived(onPhone());

    // ── The chats, for the browser ──────────────────────────────────────────

    // Read when the browser first opens, then again as chats change, so it follows them.
    let listed = $state.raw<ChatSummary[]>([]);
    let browsed = false;
    async function loadChats() {
        browsed = true;
        listed = (await listChats({ limit: 1000 }))?.chats ?? [];
    }
    $effect(() => {
        void chatList.changes;
        if (browsed) void loadChats();
    });

    // The newest are listed; what's typed is searched in the engine, as typing settles, so an
    // older chat is found too, by its title or its messages, and the menu shows what it found.
    // Only the latest text's answer counts, and clearing it drops what was found.
    let found = $state.raw<ChatSummary[]>([]);
    let matched = $state.raw<{ query: string; ids: string[] } | null>(null);
    const searching = latestSearch(
        (q) => listChats({ search: q, limit: 100 }),
        (q, got) => {
            const have = new Set(listed.map((c) => c.id));
            found = [...found.filter((c) => !got.chats.some((m) => m.id === c.id)), ...got.chats].filter((c) => !have.has(c.id));
            matched = { query: q, ids: got.chats.map((c) => c.id) };
        },
        () => {
            found = [];
            matched = null;
        }
    );
    const search = searching.search;
    $effect(() => () => searching.stop());

    // ── Menus ───────────────────────────────────────────────────────────────

    // The chat Delete asks about: the one shown, or one right-clicked in the browser.
    let confirm_delete = $state<ChatSummary | null>(null);

    const browse_menu = () => ({
        ...chatBrowser([...listed, ...found], space.chat, (id) => { space.chat = id; }, (c) => chatItems(c, { remove: () => (confirm_delete = c) }), onstart),
        search,
        found: matched
    });

    const chat_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Chat'), icon: 'lucide:message-square-plus', onclick: () => onstart(false) },
        { id: 'new-temp', label: t('New Temporary Chat'), icon: 'lucide:message-square-dashed', onclick: () => onstart(true) },
        { id: 'keep', label: t('Keep Chat'), icon: 'lucide:bookmark', separator: true, disabled: !(chat ? chat.temporary : space.temporary), onclick: () => (chat ? void keepChat(chat) : (space.temporary = false)) },
        { id: 'picture', label: t('Background Picture…'), icon: 'lucide:image', separator: true, disabled: !chat, description: tip("Shown behind this chat, over its agent's"), onclick: () => chat && onpicture(chat) },
        { id: 'no-picture', label: t('Remove Background Picture'), icon: 'lucide:image-off', disabled: !chat?.background, onclick: () => chat && void setChatPicture(chat, null) },
        { id: 'pin', label: chat?.pinned ? t('Unpin') : t('Pin'), icon: 'lucide:pin', disabled: !chat || chat.temporary, onclick: () => chat && void changeChat(chat, { pinned: !chat.pinned }, chat.pinned ? t('Unpin Chat') : t('Pin Chat')) },
        { id: 'regen', label: t('Regenerate Reply'), icon: 'lucide:refresh-cw', disabled: !chat || busy || !lastReply, onclick: () => open && void regenerate(open) },
        { id: 'stop', label: t('Stop'), icon: 'lucide:square', keys: t('Esc', null, 'key'), disabled: !busy, onclick: () => open && void stopTurn(open) },
        { id: 'delete', label: t('Delete Chat'), icon: 'lucide:trash-2', separator: true, disabled: !chat, onclick: () => (confirm_delete = chat ?? null) }
    ];

    const view_items = (): MenuButtonItem[] => [
        { id: 'list', label: t('List'), keys: t('T', null, 'key'), checked: space.list, onclick: () => (space.list = !space.list) },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'read-aloud', label: t('Read Replies Aloud'), icon: 'lucide:volume-2', checked: !!space.read_aloud, description: tip("Each reply is read aloud in the agent's voice as it comes"), onclick: () => (space.read_aloud = !space.read_aloud) },
        { id: 'pin-area', label: t('Keep This Chat Here'), checked: space.pinned, description: tip('Choosing a chat in a Chats editor leaves this area as it is'), onclick: () => (space.pinned = !space.pinned) },
        ...(onWall() ? [] : [{ id: 'workflow', label: t('Open Behaviour'), icon: 'lucide:workflow', separator: true, disabled: !agent?.base.workflow, onclick: () => agent?.base.workflow && showWorkflow(agent.base.workflow.id) }]),
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    async function reallyDelete() {
        const id = confirm_delete?.id;
        confirm_delete = null;
        if (id && (await deleteChat(id))) {
            listed = listed.filter((c) => c.id !== id);
            found = found.filter((c) => c.id !== id);
            if (space.chat === id) space.chat = null;
        }
    }

</script>

<AreaHeader {area} menus={() => [
    { id: 'chat', label: t('Chat'), items: chat_items },
    { id: 'view', label: t('View'), items: view_items }
]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:messages-square"
            noun={t('chat')}
            heading={t('Chats')}
            browser={browse_menu}
            onbrowse={() => void loadChats()}
            name={chat?.title}
            placeholder={t('New chat')}
            onrename={(title) => chat && void changeChat(chat, { title }, t('Rename Chat'))}
            onnew={phone ? undefined : () => onstart(false)}
            pin={phone ? undefined : { pinned: !!space.pinned, onclick: () => (space.pinned = !space.pinned), label: t('Keep this chat here'), tooltip: space.pinned ? tip('Kept here: choosing a chat in Chats leaves this area') : tip('Keep this chat here') }}
        >
            {#snippet extra()}
                {#if chat ? chat.temporary : space.temporary}
                    <!-- Blender's fake user: kept, it isn't deleted when nothing shows it. A new
                         chat not sent to yet is kept by starting it as an ordinary one. -->
                    <span class="ce-temp" data-tooltip={tip('Not listed, and deleted when you leave it')}>{t('Temporary')}</span>
                    <Button size="xs" compact variant="outline" icon="lucide:bookmark" tooltip={tip('Keep this chat: it becomes an ordinary one')} onclick={() => (chat ? void keepChat(chat) : (space.temporary = false))}>{t('Keep Chat')}</Button>
                {/if}
            {/snippet}
        </DataBlockSelector>
    {/snippet}
    {#snippet right()}
        {#if busy && open}
            <Button size="xs" compact variant="outline" icon="lucide:square" tooltip={tip('Stop the reply ({key})', { key: t('Esc', null, 'key') })} onclick={() => void stopTurn(open)}>{t('Stop')}</Button>
        {/if}
        <!-- On a phone these and the pin are in the View menu, so the header fits; the list is Back. -->
        {#if !phone}
            <Button size="xs" compact variant={space.read_aloud ? 'solid' : 'ghost'} icon="lucide:volume-2" aria_label={t('Read Replies Aloud')} tooltip={tip("Read replies aloud in the agent's voice as they come")} onclick={() => (space.read_aloud = !space.read_aloud)} />
        {/if}
        <HeaderToggles
            toolbar={phone ? undefined : { shown: space.list, onclick: () => (space.list = !space.list), label: t('List'), tooltip: tip('List ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

{#if confirm_delete}
    <ConfirmDialog
        open
        title={t('Delete “{name}”?', { name: confirm_delete.title || t('New chat') })}
        description={t("Its messages go with it. This can't be undone.")}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void reallyDelete()}
        oncancel={() => (confirm_delete = null)}
        onclose={() => (confirm_delete = null)}
    />
{/if}

<style>

    .ce-temp {
        padding:       0 var(--space-xs);
        border:        var(--border-width-sm) dashed var(--colour-border-strong, var(--colour-border-default));
        border-radius: var(--radius-pill);
        color:         var(--colour-text-secondary);
        font-size:     var(--font-size-xs);
        white-space:   nowrap;
    }

</style>
