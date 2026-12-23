<!-- The Chat editor's sidebar (N, docs/editors/chat/chat-editor.md#sidebar-n): the chat's agent,
     with Edit Agent (its settings are in the Agents editor, docs/editors/agents.md), the chat's own
     background picture with its Dim and Blur (`PictureFields`, as the area's), its working tasks
     (`ChatTasks.svelte`), then one turn in full: its thinking, tool calls and results
     (`TurnSteps.svelte`), and the behaviour's own outputs. It shows the latest turn, or the one
     whose status line was clicked; the arrows step through the chat's turns. -->
<script lang="ts">

    import ProjectField from '#lib/app/ProjectField.svelte';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import PictureFields from '#lib/app/PictureFields.svelte';
    import Button from '#lib/components/Button.svelte';
    import AgentRow from '#lib/editors/agents/AgentRow.svelte';
    import ValueView from '#lib/graph/ValueView.svelte';
    import { followLoaded } from '#lib/editors/agents/models.svelte.ts';
    import { showAgent } from '#lib/editors/agents/show.ts';
    import ChatTasks from './ChatTasks.svelte';
    import TurnSteps from './TurnSteps.svelte';
    import { agents, findAgent, pictureUrl } from './agents.svelte.ts';
    import { changeChat, chatPictureUrl, setChatPicture, type ChatSummary, type TurnView } from './chats.svelte.ts';
    import { timeOfDay } from '#lib/app/when.ts';

    interface Props {
        chat:      ChatSummary | null;
        /** The agent a new chat would start with, when there's no chat. */
        agent_key: string | null;
        turns:     TurnView[];
        /** The turn shown, by key; null for the latest. */
        turn:      string | null;
        onturn:    (key: string | null) => void;
        /** Choose the chat's own picture (the Chat menu's Background Picture…). */
        onpicture: (chat: ChatSummary) => void;
    }

    let { chat, agent_key, turns, turn, onturn, onpicture }: Props = $props();

    const picture = $derived(chatPictureUrl(chat));

    const agent = $derived(findAgent(chat ? chat.agent : agent_key));

    // The loaded dot beside its agent.
    $effect(followLoaded);

    const index = $derived(Math.max(0, turn ? turns.findIndex((x) => x.key === turn) : turns.length - 1));
    const shown = $derived(turns[index]);
    const latest = $derived(index === turns.length - 1);

    const time = (iso?: string) => (iso ? timeOfDay(new Date(iso)) : '');
    const step = (by: number) => {
        const next = turns[index + by];
        if (next) onturn(index + by === turns.length - 1 ? null : next.key);
    };

</script>

<div class="cs nowheel" role="complementary" aria-label={t('Chat details')}>
    <div class="cs-heading">{t('Agent')}</div>
    {#if !agent}
        <div class="cs-warn">{agents.loaded ? (chat ? t('This chat’s agent is missing: choose another under the message box.') : t('No agent yet.')) : t('Loading…')}</div>
    {:else}
        <AgentRow {agent} onclick={() => !onWall() && showAgent(agent.key)} />
        <div class="cs-row">
            {#if !onWall()}<Button size="xs" compact variant="outline" icon="lucide:bot" onclick={() => showAgent(agent.key)}>{t('Edit Agent')}</Button>{/if}
            <div class="cs-hint">{t('Its settings apply to every chat with it.')}</div>
        </div>
    {/if}

    {#if chat}
        <div class="cs-rule"></div>
        <div class="cs-heading">{t('Background')}</div>
        <div class="cs-row">
            {#if picture}
                <img class="cs-thumb" src={picture} alt="" />
            {/if}
            <div class="cs-picture" class:cs-hint={!picture}>{picture ? t('This chat’s picture') : agent && pictureUrl(agent, 'background') ? t('Its agent’s picture') : t('The area’s')}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:image" tooltip={tip('Choose a picture to show behind this chat, over its agent’s')} onclick={() => onpicture(chat)}>{picture ? t('Change') : t('Choose')}</Button>
            {#if picture}
                <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Remove Background Picture')} tooltip={tip('Remove this chat’s picture: show its agent’s')} onclick={() => void setChatPicture(chat, null)} />
            {/if}
        </div>
        {#if picture}
            <PictureFields dim={chat.background_dim ?? 50} blur={chat.background_blur ?? 0}
                onchange={(c) => void changeChat(chat, { ...(c.dim !== undefined ? { background_dim: c.dim } : {}), ...(c.blur !== undefined ? { background_blur: c.blur } : {}) }, t('Change Chat Background'))} />
        {/if}
    {/if}

    {#if chat}
        <div class="cs-rule"></div>
        <div class="cs-heading">{t('Project')}</div>
        <ProjectField value={chat.project} onchange={(p) => void changeChat(chat, { project: p }, t('Change Project'))} />
    {/if}

    <div class="cs-rule"></div>

    {#if chat}
        <ChatTasks chat={chat.id} />
    {/if}

    <div class="cs-turn-head">
        <div class="cs-heading">
            {#if !shown}{t('Steps')}{:else if shown.running}{t('This Turn')}{:else if latest}{t('Latest Reply')}{:else}{t('Reply at {time}', { time: time(shown.at) })}{/if}
        </div>
        {#if turns.length > 1}
            <div class="cs-count">{t('{n} of {all}', { n: index + 1, all: turns.length })}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:chevron-left" aria_label={t('Earlier turn')} tooltip={tip('Earlier turn')} disabled={index === 0} onclick={() => step(-1)} />
            <Button size="xs" compact variant="ghost" icon="lucide:chevron-right" aria_label={t('Later turn')} tooltip={tip('Later turn')} disabled={latest} onclick={() => step(1)} />
        {/if}
    </div>
    {#if shown}
        {#key shown.key}
            <TurnSteps steps={shown.steps} run={shown.run} running={shown.running} thinking={shown.thinking} written={shown.written} />
            {#if shown.outputs.length}
                <!-- What the behaviour gave besides the reply (docs/ai/agents/behaviours.md). -->
                <div class="cs-heading">{t('Other Outputs')}</div>
                {#each shown.outputs as o (o.id)}
                    <div class="cs-output">
                        <div class="cs-name">{o.name}</div>
                        <ValueView value={o.value} type={o.type ?? undefined} />
                    </div>
                {/each}
            {/if}
        {/key}
    {:else}
        <div class="cs-hint">{t('What the agent thinks and the tools it uses show here, for each reply.')}</div>
    {/if}
</div>

<style>

    .cs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .cs-heading {
        color:       var(--colour-text-secondary);
        font-weight: var(--font-weight-semibold);
    }

    .cs-row,
    .cs-turn-head {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .cs-turn-head .cs-heading { flex: 1; }

    .cs-rule  { border-top: var(--border-width-sm) solid var(--colour-border-default); margin-block: var(--space-2xs); }
    .cs-count { color: var(--colour-text-tertiary); font-variant-numeric: tabular-nums; }
    .cs-hint  { color: var(--colour-text-tertiary); }
    .cs-name  { color: var(--colour-text-secondary); }

    .cs-output {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        min-width:      0;
    }
    .cs-warn  { color: var(--colour-feedback-warning); }

    .cs-thumb {
        width:         2.5rem;
        height:        1.5rem;
        object-fit:    cover;
        border-radius: var(--radius-sm);
        flex-shrink:   0;
    }

    .cs-picture {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

</style>
