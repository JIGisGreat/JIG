<!-- A model's licence and what it restricts (docs/architecture/safeguards/generated-media.md#licences):
     its name, or Civitai's permissions, each restriction a line, or that it isn't known, in the
     engine's words (licence-words.ts). Where a model's file is chosen: Add Model's listing, and a
     model's details (OriginDetails). -->
<script lang="ts">

    import Icon from '#lib/components/Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { licenceTip, restrictionWords, type LicenceTerms } from './licence-words.ts';

    interface Props {
        terms: LicenceTerms;
    }

    let { terms }: Props = $props();

    const said = $derived(restrictionWords(terms));

</script>

<div class="ld" role="group" aria-label={t('Licence')}>
    {#if !terms.known}
        <div class="ld-line ld-unknown">
            <Icon icon="lucide:circle-help" size="0.875rem" colour="var(--colour-feedback-warning)" />
            <span translate="no">{licenceTip(terms)}</span>
        </div>
    {:else}
        <div class="ld-line">
            <span class="ld-k">{t('Licence')}</span>
            {#if terms.licence}<span translate="no">{terms.licence}</span>{:else}{t('Permissions given on its page')}{/if}
        </div>
        {#if said.length}
            <div class="ld-list" role="list">
                {#each said as line (line)}<div class="ld-item" role="listitem" translate="no">{line}</div>{/each}
            </div>
        {:else}
            <div class="ld-dim">{t('No restrictions beyond keeping its notice.')}</div>
        {/if}
    {/if}
</div>

<style>

    .ld {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        font-size:      var(--font-size-sm);
        color:          var(--colour-text-primary);
        overflow-wrap:  anywhere;
    }

    .ld-line {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .ld-k, .ld-dim { color: var(--colour-text-secondary); }

    .ld-unknown { color: var(--colour-text-secondary); }

    /* The engine's words for a restriction are a phrase ("not for commercial use"), a line here. */
    .ld-item::first-letter { text-transform: uppercase; }

    .ld-list {
        display:              flex;
        flex-direction:       column;
        gap:                  var(--space-3xs);
        padding-inline-start: var(--space-sm);
        border-inline-start:  var(--border-width-md) solid var(--colour-feedback-warning);
    }

</style>
