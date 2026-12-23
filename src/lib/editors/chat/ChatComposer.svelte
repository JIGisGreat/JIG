<!-- The Chat editor's dock, under the conversation: questions from the chat's agent, which stay until
     they're answered, and the composer, a raised card with the agent selector; Enter sends. `/` in
     it lists the prompts, and a prompt with variables is filled in a small form above it
     (docs/editors/chat/composer.md). Pictures and other files pasted, dropped or attached go with
     the message, shown above it (docs/ai/models/replies-and-embeddings.md#images-in-messages,
     docs/editors/chat/composer.md#files), and the microphone dictates into it
     (docs/editors/window/status-bar.md#dictation). -->
<script lang="ts">

    import { line_start } from '#lib/utils/popup_style.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { tick } from 'svelte';
    import { ranked } from '#lib/utils/search.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import PopupMenu, { type PopupMenuItem } from '#lib/components/PopupMenu.svelte';
    import SuggestionList, { type SuggestionItem } from '#lib/components/SuggestionList.svelte';
    import TextArea from '#lib/components/TextArea.svelte';
    import DictateButton from '#lib/app/DictateButton.svelte';
    import { dictating } from '#lib/app/dictating.svelte.ts';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import AgentAvatar from '#lib/editors/agents/AgentAvatar.svelte';
    import { showAgent } from '#lib/editors/agents/show.ts';
    import { library, refreshLibrary, type PromptAsset } from '#lib/editors/assets/library.svelte.ts';
    import { fillPrompt } from '#lib/editors/prompts/prompts.svelte.ts';
    import ApprovalCard from './ApprovalCard.svelte';
    import PromptFill from './PromptFill.svelte';
    import { knownDefaults } from '#lib/graph/models.svelte.ts';
    import ComposerAttachments from './ComposerAttachments.svelte';
    import { agents, type AgentInfo } from './agents.svelte.ts';
    import { changeChat, chatSpace, stopTurn, type ChatSummary } from './chats.svelte.ts';
    import type { OpenChat } from './open-chat.svelte.ts';

    interface Props {
        area:    AreaLeaf;
        open:    OpenChat | null;
        chat:    ChatSummary | null;
        agent:   AgentInfo | undefined;
        busy:    boolean;
        sending: boolean;
        /** The conversation is far from its latest message: a button jumps there. */
        far:     boolean;
        onjump:  () => void;
        onsend:  () => void;
    }

    let { area, open, chat, agent, busy, sending, far, onjump, onsend }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = chatSpace(area);

    let composer: HTMLDivElement | undefined = $state();

    const field = () => composer?.querySelector('textarea') ?? null;

    /** Put the caret in the message. */
    export function focus() {
        field()?.focus();
    }

    function composerKeys(e: KeyboardEvent) {
        e.stopPropagation();
        if (slash && suggestions?.keydown(e)) return;
        // Esc stops a reply here too, where the caret is once a message is sent.
        if (e.key === 'Escape' && busy && open && !e.isComposing) {
            e.preventDefault();
            void stopTurn(open);
            return;
        }
        if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
            e.preventDefault();
            if (!listening) onsend();
        }
    }

    // ── Prompts (docs/editors/chat/composer.md) ─────────────────────────────

    // `/` at the start of a word, and what's typed after it up to the caret: which prompts to list.
    let slash = $state<{ start: number; end: number; query: string } | null>(null);
    // Escape closes the list until another `/` is typed.
    let dismissed = -1;
    let suggestions: SuggestionList | undefined = $state();
    // A prompt being filled in, and the `/…` it replaces.
    let filling = $state<{ prompt: PromptAsset; start: number; end: number; token: string } | null>(null);

    /** Look before the caret for a `/` that starts a word. */
    function findSlash() {
        const el = field();
        if (!el || el.selectionStart !== el.selectionEnd) return (slash = null);
        const end = el.selectionStart;
        const m = /(?:^|\s)\/([\w-]*)$/.exec(el.value.slice(0, end));
        const start = m ? end - m[1].length - 1 : -1;
        if (!m || start === dismissed) return (slash = null);
        dismissed = -1;
        if (!slash && !library.loaded) void refreshLibrary();
        slash = { start, end, query: m[1].toLowerCase() };
    }

    const promptItems = $derived.by((): SuggestionItem[] => {
        if (!slash) return [];
        const q = slash.query;
        const named = [...library.prompts].sort((a, b) => a.name.localeCompare(b.name));
        return ranked(named, q, (p) => [p.name, promptName(p), ...p.tags])
            .map((p) => ({
                id: p.key,
                label: p.name,
                icon: p.icon || 'lucide:message-square-quote',
                description: p.description || (p.variables.length ? p.variables.map((v) => v.name).join(', ') : undefined),
                hint: p.variables.length ? `${p.variables.length} variable${p.variables.length === 1 ? '' : 's'}` : undefined,
                warning: p.problem || undefined
            }));
    });

    /** A prompt's name as typed after `/`: its id. */
    const promptName = (p: PromptAsset) => p.key.slice(p.key.indexOf(':') + 1);

    async function pickPrompt(item: SuggestionItem) {
        const p = library.prompts.find((x) => x.key === item.id);
        if (!slash || !p) return;
        const { start, end } = slash;
        const token = space.draft.slice(start, end);
        slash = null;
        if (p.variables.length || p.problem) return void (filling = { prompt: p, start, end, token });
        const r = await fillPrompt(p.key, {});
        if ('text' in r) await place(r.text, start, end, token);
    }

    /** Put a prompt's text where its `/…` was (or at the end, if that was changed meanwhile). */
    async function place(text: string, start: number, end: number, token: string) {
        filling = null;
        const draft = space.draft;
        if (draft.slice(start, end) !== token) (start = draft.length), (end = draft.length);
        space.draft = draft.slice(0, start) + text + draft.slice(end);
        await tick();
        const el = field();
        if (!el) return;
        el.focus();
        el.setSelectionRange(start + text.length, start + text.length);
    }

    function cancelFill() {
        filling = null;
        void tick().then(() => field()?.focus());
    }

    /** The composer's Prompts button: types the `/` that lists them. */
    async function typeSlash() {
        const el = field();
        if (!el) return;
        const at = el.selectionStart ?? space.draft.length;
        const before = space.draft.slice(0, at);
        const slashText = before && !/\s$/.test(before) ? ' /' : '/';
        space.draft = before + slashText + space.draft.slice(el.selectionEnd ?? at);
        await tick();
        el.focus();
        el.setSelectionRange(at + slashText.length, at + slashText.length);
        dismissed = -1;
        findSlash();
    }

    // Pictures and files pasted, dropped or attached (`ComposerAttachments.svelte`).
    let pictureStrip: ComposerAttachments | undefined = $state();
    let adding = $state(0);
    const attached = $derived((space.pictures?.length ?? 0) + (space.files?.length ?? 0));

    // Dictation (docs/editors/window/status-bar.md#dictation) into the message holds it: Enter and
    // Send wait.
    const listening = $derived(!!dictating.field && !!composer?.contains(dictating.field));

    // ── The agent ───────────────────────────────────────────────────────────

    // The agent selector: changing it changes the chat's agent (or, before there's a chat, the
    // agent the next one starts with).
    let picking = $state<{ x: number; y: number } | null>(null);
    function openPicker(e: MouseEvent) {
        const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
        picking = picking ? null : { x: line_start(r), y: r.top };
    }
    const pickerItems = (): PopupMenuItem[] => [
        ...agents.list.map((a) => ({
            id: a.key,
            label: a.name,
            icon: a.icon || 'lucide:bot',
            hint: String(a.values.agent_model ?? '') || (knownDefaults().chat ? 'default model' : 'no model'),
            checked: a.key === agent?.key
        })),
        ...(onWall() ? [] : [{ id: '__edit', label: t('Edit Agent…'), icon: 'lucide:settings-2', separator: true, disabled: !agent }])
    ];
    function pickAgent(item: PopupMenuItem) {
        picking = null;
        if (item.id === '__edit') return agent && showAgent(agent.key);
        if (item.id === agent?.key) return;
        if (chat) void changeChat(chat, { agent: item.id }, t('Change Chat Agent'));
        else space.agent = item.id;
    }

</script>

{#if picking}
    <PopupMenu compact searchable title={t('Agent')} x={picking.x} y={picking.y} items={pickerItems()} onpick={pickAgent} onclose={() => (picking = null)} />
{/if}

<div class="ce-dock">
    {#if filling}
        <div class="ce-above">
            {#key filling.prompt.key}
                <PromptFill prompt={filling.prompt}
                    oninsert={(text) => filling && void place(text, filling.start, filling.end, filling.token)}
                    oncancel={cancelFill} />
            {/key}
        </div>
    {:else if slash}
        <div class="ce-above ce-above--list">
            <SuggestionList bind:this={suggestions} compact title={t('Prompts')} aria_label={t('Prompts')} items={promptItems}
                empty_label={library.prompts.length ? t('No prompts match.') : t('No prompts yet: make them in the Prompts editor.')}
                onpick={(item) => void pickPrompt(item)}
                onclose={() => { dismissed = slash?.start ?? -1; slash = null; }} />
        </div>
    {:else if far}
        <div class="ce-jump">
            <Button size="sm" variant="outline" round icon="lucide:arrow-down" tooltip={tip('Jump to the latest message')} onclick={onjump} />
        </div>
    {/if}
    <!-- Questions from this chat's agent stay here, above the message, until they're
         answered: the conversation can't scroll them away. -->
    {#if open?.approvals.length}
        <div class="ce-asks">
            {#each open.approvals as a (a.id)}
                <ApprovalCard approval={a} />
            {/each}
        </div>
    {/if}
    <!-- Caret moves (keys, clicks) open and close the prompt list too; a group, named so it can be
         found, whose handlers follow the text field's keys and pointer inside it. -->
    <!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
    <div class="ce-composer" bind:this={composer} role="group" aria-label={t('Message composer')}
        onkeyup={(e) => !['ArrowUp', 'ArrowDown', 'Enter', 'Tab', 'Escape'].includes(e.key) && findSlash()}
        onpointerup={() => findSlash()}
        onpaste={(e) => pictureStrip?.pasted(e)}
        ondragover={(e) => pictureStrip?.carriesFiles(e) && e.preventDefault()}
        ondrop={(e) => pictureStrip?.dropped(e)}>
        <ComposerAttachments bind:this={pictureStrip} bind:adding {area} />
        <TextArea
            compact
            bare
            aria_label={t('Message')}
            placeholder={agent ? t('Message {agent}…', { agent: agent.name }) : t('Message…')}
            value={space.draft}
            height="2.75rem"
            max_height="14rem"
            disabled={!!open && !chat}
            oninput={(e) => { space.draft = (e.currentTarget as HTMLTextAreaElement).value; findSlash(); }}
            onkeydown={composerKeys}
            onblur={() => (slash = null)}
        />
        <div class="ce-bar">
            <Button size="xs" compact variant="ghost" icon="lucide:paperclip" aria_label={t('Attach')} tooltip={tip('Attach files or pictures (or paste or drop them)')} disabled={!!open && !chat} onclick={() => pictureStrip?.attach()} />
            <Button size="xs" compact variant="ghost" icon="lucide:message-square-quote" aria_label={t('Prompts')} tooltip={tip('Insert a prompt (type /)')} disabled={!!open && !chat} onclick={() => void typeSlash()} />
            <DictateButton field={field} disabled={!!open && !chat} />
            <button type="button" class="ce-agent" class:is-open={!!picking} data-tooltip={tip('The agent answering this chat')} onclick={openPicker}>
                {#if agent}
                    <AgentAvatar {agent} size="1.25rem" />
                    <span class="ce-agent-name">{agent.name}</span>
                {:else}
                    <Icon icon="lucide:bot" size="0.9rem" colour="currentColor" />
                    <span class="ce-agent-name">{t('Choose an agent')}</span>
                {/if}
                <Icon icon="lucide:chevron-up" size="0.75rem" colour="currentColor" />
            </button>
            <div class="ce-bar-gap"></div>
            {#if busy && open}
                <Button size="sm" compact variant="outline" icon="lucide:square" tooltip={tip('Stop ({key})', { key: t('Esc', null, 'key') })} onclick={() => open && void stopTurn(open)}>{t('Stop')}</Button>
            {:else}
                <Button size="sm" compact variant="solid" icon="lucide:arrow-up" aria_label={t('Send')} tooltip={tip('Send (Enter; Shift+Enter for a new line)')} loading={sending} disabled={(!space.draft.trim() && !attached) || !!adding || listening || (!agent && !agents.list.length)} onclick={onsend} />
            {/if}
        </div>
    </div>
</div>

<style>

    .ce-dock {
        position:  relative;
        width:     100%;
        max-width: 48rem;
        margin:    0 auto;
        padding:   var(--space-xs) var(--space-md) var(--space-md);
    }

    /* The prompt list and a prompt's form sit just above the composer, over the conversation. */
    .ce-above {
        position: absolute;
        bottom:   100%;
        inset-inline-start:     var(--space-md);
        inset-inline-end:    var(--space-md);
        z-index:  var(--z-raised);
    }

    .ce-jump {
        position:  absolute;
        bottom:    calc(100% + var(--space-xs));
        left:      50%; /* physical: centred */
        z-index:   var(--z-raised);
        transform: translateX(-50%);
    }

    .ce-jump :global(.btn) {
        background:    var(--colour-bg-surface);
        box-shadow:    var(--shadow-md);
    }

    .ce-above--list { inset-inline-end: auto; width: min(24rem, calc(100% - 2 * var(--space-md))); }

    .ce-asks {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        max-height:     40vh;
        overflow-y:     auto;
        margin-bottom:  var(--space-xs);
    }

    /* The composer: a raised card that stands out from the conversation, as Open WebUI's. */
    .ce-composer {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        padding:        var(--space-xs);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
        background:     color-mix(in srgb, var(--colour-bg-surface), var(--colour-text-primary) 6%);
        box-shadow:     var(--shadow-lg);
        transition:     border-color var(--duration-fast) var(--ease-out);
    }

    .ce-composer:focus-within { border-color: var(--colour-border-focus); }

    .ce-composer :global(.field-textarea) { font-size: var(--font-size-sm); }

    .ce-bar {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .ce-bar-gap { flex: 1; }

    .ce-agent {
        display:       inline-flex;
        align-items:   center;
        gap:           var(--space-2xs);
        min-width:     0;
        max-width:     60%;
        padding-block:       var(--space-3xs);
        padding-inline:       var(--space-3xs) var(--space-xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-pill);
        background:    transparent;
        color:         var(--colour-text-secondary);
        font:          inherit;
        font-size:     var(--font-size-xs);
        cursor:        pointer;
    }

    .ce-agent:hover,
    .ce-agent.is-open     { color: var(--colour-text-primary); background: var(--colour-bg-subtle); }
    .ce-agent:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    /* On a phone: the composer's buttons big enough to tap, and the dock tighter to the screen's edges. */
    :global(:root[data-phone]) .ce-dock { padding: var(--space-2xs) var(--space-xs) var(--space-xs); }
    :global(:root[data-phone]) .ce-bar { --control-compact-height: 2.75rem; gap: 0; }
    :global(:root[data-phone]) .ce-bar :global(.btn) { min-width: 2.75rem; }
    :global(:root[data-phone]) .ce-agent { min-height: 2.25rem; }

    .ce-agent-name {
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-size:     var(--font-size-xs);
    }

</style>
