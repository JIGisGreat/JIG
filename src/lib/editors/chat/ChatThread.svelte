<!-- The Chat editor's conversation (docs/editors/chat/chat-editor.md#conversation): the messages,
     the reply being written, and a new chat's greeting (`ChatGreeting.svelte`), in boxes as View ›
     Message Boxes says. A long chat draws its latest messages and more as the reader scrolls up; it
     follows the conversation down while it grows, unless the reader scrolled up (`ThreadScroll`).
     -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { tick, untrack } from 'svelte';
    import BidiText from '#lib/components/BidiText.svelte';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import { viewFor } from '#lib/app/interface.svelte.ts';
    import { readAloud, reading } from '#lib/app/reading.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import AgentAvatar from '#lib/editors/agents/AgentAvatar.svelte';
    import AnswerLine from './AnswerLine.svelte';
    import ChatGreeting from './ChatGreeting.svelte';
    import DefaultModelOffer from './DefaultModelOffer.svelte';
    import { defaultsRead, knownDefaults } from '#lib/graph/models.svelte.ts';
    import { answersIn } from './chat-widgets.svelte.ts';
    import MessageFiles from './MessageFiles.svelte';
    import MessagePictures from './MessagePictures.svelte';
    import MessageVersions from './MessageVersions.svelte';
    import MessageWidget from './MessageWidget.svelte';
    import SummaryLine from './SummaryLine.svelte';
    import TurnActivity from './TurnActivity.svelte';
    import type { AgentInfo } from './agents.svelte.ts';
    import { chatSpace, regenerate, sendMessage, type ChatMessage, type ChatSummary, type Turn } from './chats.svelte.ts';
    import type { OpenChat } from './open-chat.svelte.ts';
    import type { ThreadScroll } from './thread-scroll.svelte.ts';
    import { PacedText } from './paced-text.svelte.ts';
    import { environment, loadEnvironment } from '#lib/editors/preferences/environment.svelte.ts';

    interface Props {
        area:      AreaLeaf;
        open:      OpenChat | null;
        chat:      ChatSummary | null;
        agent:     AgentInfo | undefined;
        busy:      boolean;
        /** The messages a person reads. */
        shown:     ChatMessage[];
        /** The reply being written, until it's saved. */
        live:      Turn | null;
        lastReply: ChatMessage | undefined;
        /** The turn the sidebar shows. */
        shownTurn: string | undefined;
        onturn:    (key: string) => void;
        /** What's drawn and where the view is. */
        scroll:    ThreadScroll;
    }

    let { area, open, chat, agent, busy, shown, live, lastReply, shownTurn, onturn, scroll }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = chatSpace(area);
    // No model of the agent's own and no default: a failed reply offers one (DefaultModelOffer).
    const noModel = $derived(!!agent && !agent.values.agent_model && defaultsRead() && !knownDefaults().chat);
    // How the messages' boxes look (View › Message Boxes).
    const view = $derived(viewFor(area));
    const answers = $derived(answersIn(shown));

    // Editing a message sent earlier sends a new version of it, the old one kept beside it
    // for Keep Old Branches (docs/ai/context.md#branches). Its pictures and files go again with it.
    let editing = $state<{ id: string; text: string; images: string[]; files: string[] } | null>(null);

    async function edit(m: ChatMessage) {
        editing = { id: m.id, text: m.content, images: m.images ?? [], files: m.files ?? [] };
        if (!environment.loaded) void loadEnvironment();
        // The caret goes in it, at the end, so typing edits it rather than pressing the area's keys.
        await tick();
        const box = scroll.el?.querySelector<HTMLTextAreaElement>('.ce-edit textarea');
        box?.focus();
        box?.setSelectionRange(box.value.length, box.value.length);
    }

    const keptFor = $derived.by(() => {
        const set = environment.variables.find((v) => v.name === 'JIG_KEEP_BRANCHES')?.value;
        const days = set && Number.isFinite(Number(set)) ? Math.max(0, Number(set)) : 30;
        if (!days) return tip('The old version is kept until the chat is deleted.');
        return tip(['The old version is kept for {n} day.', 'The old version is kept for {n} days.'], { n: days });
    });

    async function resend() {
        if (!editing || !open) return;
        const { id, text, images, files } = editing;
        editing = null;
        if (text.trim() || images.length || files.length) await sendMessage(open, text.trim(), id, images, files);
    }

    // The reply as it streams, drawn at a pace that leaves the page free (`paced-text.svelte.ts`).
    const paced = new PacedText();
    $effect(() => {
        const text = live?.text ?? '';
        untrack(() => paced.set(text));
    });
    $effect(() => () => paced.stop());

    // What's drawn and where the view is follow the conversation (`thread-scroll.svelte.ts`).
    $effect(() => scroll.pin());
    $effect(() => {
        void shown.length;
        void paced.value.length;
        void live?.steps.length;
        void open?.approvals.length;
        scroll.grew();
    });
    $effect(() => {
        void space.chat;
        scroll.reset();
    });

    async function loadEarlier() {
        await open?.earlier();
        await scroll.drawEarlier();
    }

    const copy = (text: string) => void navigator.clipboard.writeText(text);

    const roleName = (m: ChatMessage) => (m.role === 'system' ? t('Note') : agent?.name ?? chat?.agent_name ?? t('Agent'));

</script>

<div class="ce-scroll nowheel" class:is-see-through={view.box_overlap} class:is-outlined={view.box_outline}
     style="--box-opacity: {view.box_opacity}%; --box-blur: {view.box_blur}px;" bind:this={scroll.el} onscroll={() => scroll.scrolled()}>
    <div class="ce-thread" class:is-empty={!shown.length && !live}>
        {#if open?.more && !scroll.from}
            <div class="ce-centre"><Button size="xs" compact variant="ghost" onclick={() => void loadEarlier()}>{t('Earlier messages')}</Button></div>
        {/if}
        {#if !shown.length && !live}
            <ChatGreeting {agent} />
        {/if}
        {#each scroll.drawn as m (m.id)}
            {#if m.summary}
                <SummaryLine>
                    <div class="ce-box ce-box--summary"><Markdown compact source={m.content} /></div>
                </SummaryLine>
            {:else if m.answer && open}
                <AnswerLine {open} message={m} {busy} />
            {:else if m.role === 'user'}
                <div class="ce-msg ce-msg--user">
                    {#if editing?.id === m.id}
                        <div class="ce-edit">
                            <TextArea compact aria_label={t('Edit message')} value={editing.text} height="5rem"
                                oninput={(e) => editing && (editing.text = (e.currentTarget as HTMLTextAreaElement).value)}
                                onkeydown={(e) => { e.stopPropagation(); if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); void resend(); } if (e.key === 'Escape') editing = null; }} />
                            <div class="ce-edit-foot">
                                <div class="ce-hint">{keptFor}</div>
                                <div class="ce-actions ce-actions--show">
                                    <Button size="xs" compact variant="ghost" onclick={() => (editing = null)}>{t('Cancel')}</Button>
                                    <Button size="xs" compact variant="solid" icon="lucide:send" tooltip={tip('Sends this as a new version, beside the old one')} onclick={() => void resend()}>{t('Send')}</Button>
                                </div>
                            </div>
                        </div>
                    {:else}
                        {#if m.images?.length && open}<MessagePictures chat={open.id} images={m.images} />{/if}
                        {#if m.files?.length}<MessageFiles files={m.files} />{/if}
                        {#if m.content}
                            <div class="ce-box ce-box--user"><BidiText text={m.content} /></div>
                        {/if}
                        <div class="ce-foot">
                            {#if open}<MessageVersions {open} message={m} {busy} />{/if}
                            <div class="ce-actions">
                                <Button size="xs" compact variant="ghost" icon="lucide:copy" aria_label={t('Copy')} tooltip={tip('Copy')} onclick={() => copy(m.content)} />
                                <Button size="xs" compact variant="ghost" icon="lucide:pencil" aria_label={t('Edit')} tooltip={tip('Edit and send again, as a new version')} disabled={busy} onclick={() => void edit(m)} />
                            </div>
                        </div>
                    {/if}
                </div>
            {:else}
                <div class="ce-msg ce-msg--agent">
                    <div class="ce-who">
                        {#if m.role === 'system' || !agent}
                            <Icon icon={m.role === 'system' ? 'lucide:info' : 'lucide:bot'} size="0.85rem" colour="var(--colour-text-secondary)" />
                        {:else}
                            <AgentAvatar {agent} size="1.4rem" dot={false} />
                        {/if}
                        <span class="ce-who-name">{roleName(m)}</span>
                    </div>
                    <div class="ce-box">
                        {#if m.activity && (m.activity.steps.length || m.activity.thinking || m.thinking)}
                            <TurnActivity
                                steps={m.activity.steps}
                                duration_ms={m.activity.duration_ms}
                                thought={!!(m.activity.thinking || m.thinking)}
                                shown={space.sidebar && shownTurn === m.id}
                                onshow={() => onturn(m.id)}
                            />
                        {/if}
                        {#if m.content}
                            <Markdown compact source={m.content} />
                        {/if}
                        {#each (open && m.widgets) || [] as w (w.id)}
                            {#if open}<MessageWidget {open} message={m.id} item={w} answer={answers.get(`${m.id}/${w.id}`)} {busy} />{/if}
                        {/each}
                        {#if m.status === 'failed'}
                            <div class="ce-error" role="alert">{errorText(m) || t('The agent failed.')}</div>
                            {#if m === lastReply && noModel}<DefaultModelOffer />{/if}
                        {:else if m.status === 'cancelled'}
                            <div class="ce-hint">{t('Stopped.')}</div>
                        {/if}
                    </div>
                    <div class="ce-foot">
                        {#if open}<MessageVersions {open} message={m} {busy} />{/if}
                        <div class="ce-actions" class:ce-actions--show={reading.id === m.id}>
                            {#if m.content}
                                <Button size="xs" compact variant="ghost" icon="lucide:copy" aria_label={t('Copy')} tooltip={tip('Copy')} onclick={() => copy(m.content)} />
                                {#if m.role === 'assistant'}
                                    {#if reading.id === m.id}
                                        <Button size="xs" compact variant="ghost" icon="lucide:square" aria_label={t('Stop Reading')} tooltip={tip('Stop reading aloud')} loading={reading.phase === 'starting'} onclick={() => void readAloud(m.id, m.content)} />
                                    {:else}
                                        <Button size="xs" compact variant="ghost" icon="lucide:volume-2" aria_label={t('Read Aloud')} tooltip={tip("Read aloud in the agent's voice")} onclick={() => void readAloud(m.id, m.content, agent?.voice)} />
                                    {/if}
                                {/if}
                            {/if}
                            {#if m === lastReply && open}
                                <Button size="xs" compact variant="ghost" icon="lucide:refresh-cw" aria_label={t('Regenerate')} tooltip={tip('Answer again, the old reply kept as a version')} disabled={busy} onclick={() => open && void regenerate(open)} />
                            {/if}
                        </div>
                    </div>
                </div>
            {/if}
        {/each}
        {#if live}
            <div class="ce-msg ce-msg--agent">
                <div class="ce-who">
                    {#if agent}
                        <AgentAvatar {agent} size="1.4rem" dot={false} />
                    {:else}
                        <Icon icon="lucide:bot" size="0.85rem" colour="var(--colour-text-secondary)" />
                    {/if}
                    <span class="ce-who-name">{agent?.name ?? t('Agent')}</span>
                </div>
                <div class="ce-box">
                    <TurnActivity
                        steps={live.steps}
                        running={live.status === 'queued' || live.status === 'running'}
                        current={live.current}
                        started={live.started}
                        thought={!!live.thinking}
                        shown={space.sidebar && shownTurn === live.run}
                        onshow={() => live && onturn(live.run)}
                    />
                    {#if paced.value}
                        <Markdown compact source={paced.value} />
                    {/if}
                    {#if live.error && live.status === 'failed'}
                        <div class="ce-error" role="alert">{live.error}</div>
                        {#if noModel}<DefaultModelOffer />{/if}
                    {/if}
                </div>
            </div>
        {/if}
    </div>
</div>

<style>

    /* Messages drawn above keep the view where it is by themselves (`drawEarlier`), so the
       browser's own scroll anchoring would move it twice. */
    .ce-scroll {
        display:         flex;
        flex-direction:  column;
        flex:            1;
        min-height:      0;
        overflow-y:      auto;
        overflow-anchor: none;
    }

    /* The thread fills the height it's given, so a new chat's greeting can sit a third of the way
       down it: the space above it is half the space below. */
    .ce-thread {
        display:        flex;
        flex-direction: column;
        flex:           1 0 auto;
        gap:            var(--space-md);
        width:          100%;
        max-width:      48rem;
        margin:         0 auto;
        padding:        var(--space-md);
    }

    .ce-thread.is-empty::before { content: ''; flex: 1; }
    .ce-thread.is-empty::after  { content: ''; flex: 2; }

    .ce-msg {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        min-width:      0;
    }

    .ce-msg--user { align-items: flex-end; }

    /* Each message in a box styled as the toolbar and sidebar are, the user's tinted with the
       primary colour. See-through (View › Message Boxes), it shows the background blurred, at the
       area's own Opacity and Blur, as an overlapping toolbar does; View › Message Outlines draws
       their edge around it. */
    .ce-box {
        --ce-box-colour: var(--colour-bg-surface);
        display:         flex;
        flex-direction:  column;
        gap:             var(--space-2xs);
        min-width:       0;
        padding:         var(--space-xs) var(--space-sm);
        border:          var(--border-width-sm) solid transparent;
        border-radius:   var(--radius-lg);
        background:      var(--ce-box-colour);
        color:           var(--colour-text-primary);
    }

    .ce-box--user {
        --ce-box-colour: color-mix(in srgb, var(--colour-primary) 16%, var(--colour-bg-surface));
        display:         block;
        max-width:       85%;
        font-size:       var(--font-size-sm);
        white-space:     pre-wrap;
        overflow-wrap:   anywhere;
    }

    .is-outlined .ce-box { border-color: var(--colour-border-default); }

    .is-see-through .ce-box {
        background:      color-mix(in srgb, var(--ce-box-colour) var(--box-opacity), transparent);
        backdrop-filter: blur(var(--box-blur));
    }

    .ce-edit {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          min(100%, 36rem);
    }

    .ce-edit-foot {
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-xs);
    }

    /* A message's versions stay shown; its actions show on hover. */
    .ce-foot {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .ce-who {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .ce-who-name {
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
    }

    /* Message actions show on hover, as in most chat apps. */
    .ce-actions {
        display:    flex;
        gap:        var(--space-3xs);
        opacity:    0;
        transition: opacity var(--duration-fast) var(--ease-out);
    }

    .ce-msg:hover .ce-actions,
    .ce-actions:focus-within,
    .ce-actions--show { opacity: 1; }

    .ce-centre { display: flex; justify-content: center; }

    .ce-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }
    .ce-box--summary { color: var(--colour-text-secondary); }

    .ce-error {
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-md);
        background:    color-mix(in srgb, var(--colour-feedback-error) 10%, transparent);
        color:         var(--colour-feedback-error-text);
        font-size:     var(--font-size-xs);
        white-space:   pre-wrap;
    }

</style>
