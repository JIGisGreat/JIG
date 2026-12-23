<!-- The Chat editor (docs/editors/chat/chat-editor.md): one conversation with an agent, over its
     own picture or its agent's, drawn as the area's background. The header (`ChatHeader.svelte`)
     picks the chat (with New Chat and New Temporary Chat), names it, marks a temporary one with
     Keep Chat, and has Stop while a reply is written. The conversation is `ChatThread.svelte`:
     Markdown messages, above each reply its status line, which shows the turn's thinking and tool
     calls in the sidebar (N). Under it, `ChatComposer.svelte`: questions waiting for approval, and
     the composer with the agent selector and `/` for prompts. The Chats list is its toolbar (T,
     `ChatList.svelte`), showing chats here.

     Sending is a run of the agent's behaviour (docs/ai/agents/chats.md): the reply streams in from
     the run's events and is saved by the engine. With Read Replies Aloud on, a reply this area saw
     written is read aloud once it's saved (docs/editors/chat/composer.md#reading-aloud). A
     temporary chat is deleted when the last Chat editor in the window showing it moves on. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onPhone } from '#lib/app/phone/phone.svelte.ts';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { tick, untrack } from 'svelte';
    import { readAloud } from '#lib/app/reading.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import { listDefaults, restoreDefault } from '#lib/app/defaults.ts';
    import { offerActions } from '#lib/app/editor-sockets.ts';
    import { followLoaded } from '#lib/editors/agents/models.svelte.ts';
    import ChatComposer from './ChatComposer.svelte';
    import ChatHeader from './ChatHeader.svelte';
    import ChatList from './ChatList.svelte';
    import ChatSidebar from './ChatSidebar.svelte';
    import ChatThread from './ChatThread.svelte';
    import { showsPicture, type ShownPicture } from '#lib/app/appearance.svelte.ts';
    import { choosePicture as pickPicture } from '#lib/editors/files/file-dialog.svelte.ts';
    import { agentBackground, agents, findAgent, loadAgents } from './agents.svelte.ts';
    import {
        chatFor, chatPictureUrl, chatSpace, newChat, released, sendMessage, setChatPicture, stopTurn, type ChatSummary, type TurnView
    } from './chats.svelte.ts';
    import { ThreadScroll } from './thread-scroll.svelte.ts';
    import { leftChat } from './approvals.svelte.ts';
    import { overlayOpen } from '#lib/utils/overlay_open.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = chatSpace(area);

    void loadAgents();
    // The loaded dot on the agent's avatar.
    $effect(followLoaded);

    const open = $derived(space.chat ? chatFor(space.chat) : null);
    const chat = $derived(open?.chat ?? null);
    // Before there's a chat, the agent a new one would start with.
    const agent = $derived(chat ? findAgent(chat.agent) : (findAgent(space.agent) ?? agents.list[0]));
    const turn = $derived(open?.turn ?? null);
    // From sending until the reply is saved and shown, not only while the run runs.
    const busy = $derived(!!open?.busy);

    // A temporary chat is deleted once no Chat editor in the window shows it, and a question
    // waiting in a chat that's left is offered for Review.
    $effect(() => {
        const id = space.chat;
        return () => queueMicrotask(() => {
            released(id);
            leftChat(id);
        });
    });

    // ── Starting chats ──────────────────────────────────────────────────────

    /** The agent new chats here start with: this area's last, else the first there is. */
    const startAgent = () => findAgent(space.agent)?.key ?? agent?.key ?? agents.list[0]?.key ?? '';

    /** A new chat: shown with its agent, and saved only once its first message is sent, so one
        left empty leaves nothing behind (docs/editors/chat/chat-editor.md). */
    async function start(temporary = false, with_agent = startAgent()) {
        space.chat = null;
        space.agent = with_agent || space.agent;
        space.temporary = temporary;
        await tick();
        composer?.focus();
    }

    // A chat shown isn't a new one waiting to be made.
    $effect(() => {
        if (space.chat && space.temporary) space.temporary = false;
    });

    // No agents yet: JIG's default one can be brought back.
    let adding = $state(false);
    async function addDefaultAgent() {
        adding = true;
        const listed = await listDefaults().catch(() => []);
        for (const d of listed.filter((d) => d.kind === 'agent' && d.status !== 'unchanged')) await restoreDefault(d.id, d.name);
        for (const d of listed.filter((d) => d.kind === 'workflow' && d.status !== 'unchanged' && d.status !== 'changed')) await restoreDefault(d.id, d.name);
        await loadAgents();
        adding = false;
    }

    // ── Sending ─────────────────────────────────────────────────────────────

    let composer: ChatComposer | undefined = $state();
    let sending = $state(false);

    async function send() {
        const text = space.draft.trim();
        const pictures = space.pictures ?? [];
        const files = space.files ?? [];
        if ((!text && !pictures.length && !files.length) || busy || sending) return;
        // Held from the first: a second Enter while the chat is made would make another.
        sending = true;
        let id = space.chat;
        if (!id) {
            const made = await newChat(startAgent(), !!space.temporary);
            if (!made) return void (sending = false);
            id = made.id;
            // Shown here unless another chat was picked meanwhile; a temporary one made for an
            // area that's moved on is let go, and the message stays to be sent again.
            if (space.chat) {
                sending = false;
                if (made.temporary) return released(id, made);
            } else {
                space.chat = id;
                space.agent = made.agent || space.agent;
            }
        }
        // The message goes to the chat it was written in, whatever's shown by the time it's sent;
        // the composer is cleared only if it's still that chat's.
        const ok = await sendMessage(chatFor(id), text, undefined, pictures, files);
        sending = false;
        if (ok && space.chat === id) {
            space.draft = '';
            space.pictures = [];
            space.files = [];
            space.turn = null;
        }
        scroll.follow();
    }

    // A dashboard's wires can ask it to send (docs/editors/dashboard/wiring.md#wires).
    $effect(() => offerActions(area.id, { send: () => void send() }));

    // ── What's shown ────────────────────────────────────────────────────────

    /** Messages a person reads: what was said, not the tool traffic in between (the calls, with
        anything the model wrote alongside them, are in the activity of the reply they led to). */
    const shown = $derived(
        (open?.messages ?? []).filter(
            (m) => m.role === 'user' || m.role === 'system' || (m.role === 'assistant' && !m.tool_calls?.length)
        )
    );
    const lastReply = $derived([...shown].reverse().find((m) => m.role === 'assistant'));
    // The turn's reply is saved when its run ends; until it's here, the live one shows.
    const live = $derived(turn && !(open?.messages ?? []).some((m) => m.run === turn.run) ? turn : null);
    // What the conversation draws and where its view is.
    const scroll = new ThreadScroll(() => shown);

    // Each turn for the sidebar: the saved replies, then the one being written.
    const turns = $derived<TurnView[]>([
        ...shown
            .filter((m) => m.role === 'assistant')
            .map((m) => ({ key: m.id, at: m.at, steps: m.activity?.steps ?? [], run: m.run, running: false, thinking: m.thinking ?? '', written: m.written ?? '', outputs: m.outputs ?? [] })),
        ...(live ? [{ key: live.run, steps: live.steps, run: live.run, running: live.status === 'queued' || live.status === 'running', thinking: live.thinking, written: live.written, outputs: [] }] : [])
    ]);
    const shownTurn = $derived(space.turn && turns.some((t) => t.key === space.turn) ? space.turn : turns.at(-1)?.key);

    /** Show a turn's steps in the sidebar; the latest one follows new turns. */
    function showTurn(key: string) {
        space.turn = key === turns.at(-1)?.key ? null : key;
        space.sidebar = true;
    }

    // ── Reading replies aloud ───────────────────────────────────────────────

    // The run of the turn this area saw being written, until its reply is saved.
    let awaited: string | null = null;
    $effect(() => {
        if (busy && turn?.run) awaited = turn.run;
    });
    $effect(() => {
        const m = lastReply;
        if (!m || !awaited || m.run !== awaited) return;
        awaited = null;
        if (space.read_aloud && m.content && m.status !== 'failed') untrack(() => void readAloud(m.id, m.content, agent?.voice));
    });

    // ── The agent ───────────────────────────────────────────────────────────

    // Behind the chat: its own picture, else its agent's, else the area's background's
    // (docs/editors/chat/chat-editor.md), each dimmed and blurred as it says. The area draws it.
    showsPicture(() => area.id, (): ShownPicture | undefined => {
        const own = chatPictureUrl(chat);
        if (own && chat) return { picture: own, dim: chat.background_dim ?? 50, blur: chat.background_blur ?? 0 };
        return agentBackground(agent);
    });

    function choosePicture(c: ChatSummary) {
        pickPicture({
            title: t('Background for “{name}”', { name: c.title || t('New chat') }),
            action: t('Use Picture'),
            action_icon: 'lucide:image',
            onpick: (path) => void setChatPicture(c, path)
        });
    }

    // ── Keys ────────────────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || e.ctrlKey || e.metaKey || e.altKey) return;
        if (e.key === 'Escape' && busy && open && !overlayOpen()) {
            void stopTurn(open);
            e.preventDefault();
            return;
        }
        if (typing(e)) return;
        const key = e.key.toLowerCase();
        if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
        else if (key === 't' && !e.shiftKey) space.list = !space.list;
        else return;
        e.preventDefault();
    }

</script>

<svelte:window onkeydown={keydown} />

<ChatHeader {area} {open} {chat} {agent} {busy} {lastReply} onstart={(temporary) => void start(temporary)} onpicture={choosePicture} />


<div class="ce">
    {#if space.list}
        <EditorToolbar {area} width="17rem" label={t('Chats')} onclose={() => (space.list = false)}>
            <ChatList {area} toolbar current={space.chat} onshow={(id) => { space.chat = id; if (onPhone()) space.list = false; }}
                onnew={(c) => { void start(!!c.temporary, c.agent); if (onPhone()) space.list = false; }} />
        </EditorToolbar>
    {/if}
    <div class="ce-main">
        {#if !agents.loaded}
            <div class="ce-empty"></div>
        {:else if !agents.list.length && !open}
            <div class="ce-empty">
                <Icon icon="lucide:bot" size="2rem" colour="var(--colour-text-tertiary)" />
                <div>{t('No agents yet.')}</div>
                <div class="ce-hint">{t('An agent is a model with a system prompt and tools, running a behaviour. JIG ships an Assistant; make your own in the Agents editor.')}</div>
                <Button size="xs" compact variant="outline" icon="lucide:sparkles" loading={adding} onclick={() => void addDefaultAgent()}>{t("Add JIG's Assistant")}</Button>
            </div>
        {:else if open?.error && !chat}
            <div class="ce-empty">
                <div>{open.error}</div>
                <Button size="xs" compact variant="ghost" icon="lucide:message-square-plus" onclick={() => void start(false)}>{t('New Chat')}</Button>
            </div>
        {:else}
            <ChatThread {area} {open} {chat} {agent} {busy} {shown} {live} {lastReply} {shownTurn} onturn={showTurn} {scroll} />
            <ChatComposer bind:this={composer} {area} {open} {chat} {agent} {busy} {sending} far={scroll.far} onjump={() => scroll.jumpToLatest()} onsend={() => void send()} />
        {/if}
    </div>
    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'chat', label: t('Chat'), icon: 'lucide:message-square' }]} onclose={() => (space.sidebar = false)} width="24rem">
            <ChatSidebar {chat} agent_key={agent?.key ?? null} {turns} turn={space.turn} onturn={(k) => (space.turn = k)} onpicture={choosePicture} />
        </EditorSidebar>
    {/if}
</div>

<style>

    .ce {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .ce-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .ce-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      30rem;
        margin:         var(--space-xl) auto;
        padding-inline: var(--space-md);
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .ce-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
