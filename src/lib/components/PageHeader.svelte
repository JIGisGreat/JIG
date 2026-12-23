<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        title:        string;
        description?: string;
        breadcrumb?:  Snippet;
        actions?:     Snippet;
        tabs?:        Snippet;
    }

    let {
        title,
        description,
        breadcrumb,
        actions,
        tabs,
    }: Props = $props();

</script>

<header class="ph-root">
    {#if breadcrumb}
        <nav class="ph-breadcrumb" aria-label={t('Breadcrumb')}>
            {@render breadcrumb()}
        </nav>
    {/if}

    <div class="ph-main">
        <div class="ph-text">
            <h1 class="ph-title">{title}</h1>
            {#if description}
                <p class="ph-description">{description}</p>
            {/if}
        </div>
        {#if actions}
            <div class="ph-actions" role="group" aria-label={t('Page actions')}>
                {@render actions()}
            </div>
        {/if}
    </div>

    {#if tabs}
        <div class="ph-tabs">
            {@render tabs()}
        </div>
    {/if}
</header>

<style>

    .ph-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
        width:          100%;
        padding-bottom: var(--space-lg);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .ph-breadcrumb {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        color:       var(--colour-text-secondary);
    }

    .ph-main {
        display:         flex;
        align-items:     flex-start;
        justify-content: space-between;
        gap:             var(--space-md);
        flex-wrap:       wrap;
    }

    .ph-text {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .ph-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-2xl);
        font-weight: var(--font-weight-bold);
        color:       var(--colour-text-primary);
        margin:      0;
        line-height: var(--font-leading-tight);
    }

    .ph-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        margin:      0;
        line-height: var(--font-leading-relaxed);
        max-width:   100%;
    }

    .ph-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-md);
        flex-shrink: 0;
    }

    .ph-tabs {
        margin-top: var(--space-xs);
    }

</style>
