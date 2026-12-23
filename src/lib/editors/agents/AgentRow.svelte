<!-- One agent in a list (docs/editors/agents.md#list-t): its avatar with the loaded dot, its name,
     the start of its description and its model. The Agents editor's list (`bare`, inside its
     `FolderTree` row), and the Chats editor's agents. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { AgentInfo } from '#lib/editors/chat/agents.svelte.ts';
    import { knownDefaults } from '#lib/graph/models.svelte.ts';
    import AgentAvatar from './AgentAvatar.svelte';

    interface Props {
        agent:          AgentInfo;
        selected?:      boolean;
        /** Leave the model out (where every row has the same one, or it's shown elsewhere). */
        no_model?:      boolean;
        /** Just what's in it, for a row drawn by a list that handles the clicks (`FolderTree`). */
        bare?:          boolean;
        onclick?:       (e: MouseEvent) => void;
        ondblclick?:    (e: MouseEvent) => void;
        oncontextmenu?: (e: MouseEvent) => void;
    }

    let { agent, selected = false, no_model = false, bare = false, onclick, ondblclick, oncontextmenu }: Props = $props();

    // Empty, it uses the default chat model (docs/ai/models/connections.md#the-model-value).
    const model = $derived(String(agent.values.agent_model ?? ''));
    const fallback = $derived(model ? '' : (knownDefaults().chat ?? ''));

</script>

{#snippet inside()}
    <AgentAvatar {agent} />
    <div class="ar-text">
        <div class="ar-top">
            <div class="ar-name">{agent.name}</div>
            {#if !no_model}
                <div class="ar-model" class:is-missing={!model && !fallback} data-tooltip={fallback ? tip('The default chat model, {model}', { model: fallback }) : undefined}>{model || (fallback ? t('Default') : t('No model'))}</div>
            {/if}
        </div>
        <div class="ar-desc">{agent.description || agent.greeting || ' '}</div>
    </div>
{/snippet}

{#if bare}
    <div class="ar is-bare">{@render inside()}</div>
{:else}
    <button type="button" class="ar" class:is-selected={selected} {onclick} {ondblclick} {oncontextmenu} aria-pressed={selected}>
        {@render inside()}
    </button>
{/if}

<style>

    .ar {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        width:         100%;
        padding:       var(--space-2xs) var(--space-xs);
        border:        none;
        border-radius: calc(var(--radius-sm) * var(--list-item-roundness));
        background:    transparent;
        color:         var(--colour-text-primary);
        font:          inherit;
        font-size:     var(--font-size-xs);
        text-align:    start;
        cursor:        pointer;
    }

    .ar:hover       { background: var(--colour-state-hover); }
    .ar.is-selected { background: var(--colour-list-item-inner-selected); color: var(--colour-list-item-text-selected); }
    .ar:focus-visible { outline: none; box-shadow: var(--shadow-focus-ring); }

    .ar.is-bare {
        flex:       1;
        min-width:  0;
        padding:    0;
        background: none;
        cursor:     inherit;
    }

    .ar-text {
        display:        flex;
        flex-direction: column;
        min-width:      0;
        flex:           1;
    }

    .ar-top {
        display:     flex;
        align-items: baseline;
        gap:         var(--space-xs);
        min-width:   0;
    }

    .ar-name {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        font-weight:   var(--font-weight-semibold);
    }

    .ar-model {
        flex-shrink:   1;
        max-width:     50%;
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-tertiary);
        font-family:   var(--font-family-mono);
        font-size:     0.92em;
    }

    .ar-model.is-missing { color: var(--colour-feedback-warning); font-family: inherit; }

    .ar-desc {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
        color:         var(--colour-text-secondary);
    }

</style>
