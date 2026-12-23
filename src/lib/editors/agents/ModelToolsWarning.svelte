<!-- Under an agent's Model (docs/editors/agents.md#body): a warning while it has no model and
     there's no default chat model, or when the model it will use, its own or the default chat
     model, says it can't use tools, so the agent can only talk. Its details are read once per
     model; one that says nothing of tools isn't warned about. Nothing shows before the defaults
     are read. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { defaultsRead, knownDefaults } from '#lib/graph/models.svelte.ts';
    import { modelInfo } from './models.svelte.ts';

    interface Props {
        /** The agent's model value; empty for the default chat model. */
        model: string;
    }

    let { model }: Props = $props();

    const used = $derived(model.trim() || (knownDefaults().chat ?? ''));
    let noTools = $state<string | null>(null);

    $effect(() => {
        const m = used;
        noTools = null;
        if (!m) return;
        let stop = false;
        void modelInfo(m).then((info) => {
            if (stop || 'error' in info || !info.capabilities?.length) return;
            if (!info.capabilities.includes('tools')) noTools = info.model;
        });
        return () => {
            stop = true;
        };
    });

</script>

{#if !used && defaultsRead()}
    <div class="mtw">{t('Choose a model that can use tools, such as qwen3 or llama3.1, or set a default chat model in Preferences › AI.')}</div>
{:else if noTools}
    <div class="mtw" role="status">{t('{model} can’t use tools: this agent can only talk. Choose a model that can, such as qwen3 or llama3.1.', { model: noTools })}</div>
{/if}

<style>

    .mtw { color: var(--colour-feedback-warning); }

</style>
