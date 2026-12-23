<!-- Where a model came from (docs/ai/models/model-store.md#where-a-model-came-from): its source
     with a link to its page, the day, its licence and what it restricts (LicenceDetails,
     docs/architecture/safeguards/generated-media.md#licences), and its model card's base model,
     trigger words and description. In a model's details (ModelDetails) and the Agents editor's
     sidebar. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import LicenceDetails from './LicenceDetails.svelte';
    import { originDay, originText } from './origin.ts';
    import type { ModelOrigin } from './store.svelte.ts';

    interface Props {
        origin: ModelOrigin;
    }

    let { origin }: Props = $props();

    const card = $derived(origin.card);

</script>

<div class="od">
    <div class="od-from">
        {#if origin.link}
            <a href={origin.link} target="_blank" rel="noopener noreferrer" data-tooltip={tip('Open its page')}>{originText(origin)}</a>
        {:else}
            {originText(origin)}
        {/if}
        <span class="od-dim">{t('on {day}', { day: originDay(origin) })}</span>
    </div>
    {#if origin.terms}<LicenceDetails terms={origin.terms} />{/if}
    {#if card?.base_model || card?.trigger_words.length}
        <div class="od-grid">
            {#if card.base_model}<div class="od-k">{t('Base model')}</div><div>{card.base_model}</div>{/if}
            {#if card.trigger_words.length}<div class="od-k">{t('Trigger words')}</div><div>{card.trigger_words.join(', ')}</div>{/if}
        </div>
    {/if}
    {#if card?.description}<div class="od-dim">{card.description}</div>{/if}
</div>

<style>

    .od {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        font-size:      var(--font-size-sm);
        color:          var(--colour-text-primary);
        overflow-wrap:  anywhere;
    }

    .od a { color: var(--colour-text-link); text-decoration: underline; }

    .od-dim { color: var(--colour-text-secondary); }

    .od-grid {
        display:               grid;
        grid-template-columns: auto minmax(0, 1fr);
        gap:                   var(--space-2xs) var(--space-md);
        line-height:           var(--font-leading-normal);
    }

    .od-k { color: var(--colour-text-secondary); }

</style>
