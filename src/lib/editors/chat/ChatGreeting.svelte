<!-- A new chat's greeting (docs/editors/chat/chat-editor.md): the agent's picture and name, its
     greeting, and while it has no model a model to use as the default and a way to its settings. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Markdown from '#lib/components/Markdown.svelte';
    import AgentAvatar from '#lib/editors/agents/AgentAvatar.svelte';
    import { showAgent } from '#lib/editors/agents/show.ts';
    import { defaultsRead, knownDefaults } from '#lib/graph/models.svelte.ts';
    import type { AgentInfo } from './agents.svelte.ts';
    import DefaultModelOffer from './DefaultModelOffer.svelte';

    interface Props {
        agent: AgentInfo | undefined;
    }

    let { agent }: Props = $props();

</script>

<div class="ce-greeting">
    {#if agent}
        <AgentAvatar {agent} size="3.5rem" />
        <div class="ce-greeting-name">{agent.name}</div>
    {/if}
    {#if agent?.greeting}
        <Markdown compact source={agent.greeting} />
    {:else}
        <div class="ce-hint">{agent ? t('Start a conversation with {agent}.', { agent: agent.name }) : t('Start a conversation.')}</div>
    {/if}
    {#if agent && !agent.values.agent_model && defaultsRead() && !knownDefaults().chat}
        <div class="ce-warn">{t('{agent} has no model yet: choose one in the Agents editor, or set a default chat model in Preferences › AI.', { agent: agent.name })}</div>
        {#if !onWall()}
            <DefaultModelOffer />
            <Button size="xs" compact variant="ghost" icon="lucide:bot" onclick={() => showAgent(agent.key)}>{t('Edit Agent')}</Button>
        {/if}
    {/if}
</div>

<style>

    .ce-greeting {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        margin:         0 auto;
        max-width:      32rem;
        text-align:     center;
        color:          var(--colour-text-secondary);
    }

    .ce-greeting-name {
        color:       var(--colour-text-primary);
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
    }

    .ce-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }
    /* On a ground of its own, as a chat's picture can be any colour behind it. */
    .ce-warn {
        padding:       0 var(--space-xs);
        border-radius: var(--radius-sm);
        background:    color-mix(in srgb, var(--colour-bg-surface) 88%, transparent);
        color:         var(--colour-feedback-warning-text);
        font-size:     var(--font-size-xs);
    }

</style>
