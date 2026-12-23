<!-- With no default chat model and none of the agent's own, the chat says so and offers the first
     model that can use tools as the default (docs/editors/chat/chat-editor.md#no-model-yet), where
     a new chat greets and where a reply fails for want of one. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import { setDefaultModel } from '#lib/graph/models.svelte.ts';
    import { offer, offeredModel } from './default-offer.svelte.ts';

    const model = $derived(offeredModel());
    let setting = $state(false);

    async function use(value: string) {
        setting = true;
        try {
            await setDefaultModel('chat', value);
        } finally {
            setting = false;
        }
    }

</script>

{#if model}
    <div class="dmo">
        <div class="dmo-text">{t('Use {model} as the default chat model?', { model: model.name })}</div>
        <Button size="xs" compact variant="outline" icon="lucide:check" loading={setting} onclick={() => void use(model.value)}>{t('Use {model}', { model: model.name })}</Button>
    </div>
{:else if offer.looked}
    <div class="dmo-text">{t('No model that can use tools yet: add one in Preferences › AI.')}</div>
{/if}

<style>

    .dmo {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
    }

    .dmo-text { color: var(--colour-text-secondary); font-size: var(--font-size-xs); }

</style>
