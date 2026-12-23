<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon             from './Icon.svelte';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    type Variant = '404' | '500' | 'offline' | 'forbidden' | 'empty';

    interface Props {
        variant?:     Variant;
        title?:       string;
        description?: string;
        actions?:     Snippet;
    }

    // Made as it's drawn, so the text is in the language shown.
    const defaults = (): Record<Variant, { icon: string; title: string; description: string }> => ({
        '404': {
            icon:        'lucide:file-question',
            title:       t('Page not found'),
            description: tip("The page you're looking for doesn't exist or has been moved."),
        },
        '500': {
            icon:        'lucide:server-crash',
            title:       t('Something went wrong'),
            description: tip('An unexpected error occurred. Please try again or contact support if the problem persists.'),
        },
        offline: {
            icon:        'lucide:wifi-off',
            title:       t('You are offline'),
            description: tip('Check your internet connection and try again.'),
        },
        forbidden: {
            icon:        'lucide:lock',
            title:       t('Access denied'),
            description: tip("You don't have permission to view this page."),
        },
        empty: {
            icon:        'lucide:inbox',
            title:       t('Nothing here yet'),
            description: tip('There is nothing to show right now.'),
        },
    });

    let {
        variant     = '404',
        title,
        description,
        actions,
    }: Props = $props();

    const resolved_title       = $derived(title       ?? defaults()[variant].title);
    const resolved_description = $derived(description ?? defaults()[variant].description);
    const resolved_icon        = $derived(defaults()[variant].icon);

</script>

<div class="err-root">
    <div class="err-icon-wrap" aria-hidden="true">
        <Icon icon={resolved_icon} size="1.75rem" colour="var(--colour-text-tertiary)" />
    </div>
    <div class="err-content">
        <p class="err-title">{resolved_title}</p>
        <p class="err-description">{resolved_description}</p>
    </div>
    {#if actions}
        <div class="err-actions">{@render actions()}</div>
    {/if}
</div>

<style>

    .err-root {
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-lg);
        padding:         var(--space-3xl) var(--space-lg);
        text-align:      center;
        width:           100%;
    }

    .err-icon-wrap {
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           4rem;
        height:          4rem;
        border-radius:   50%;
        background:      var(--colour-bg-subtle);
        border:          var(--border-width-sm) solid var(--colour-border-default);
    }

    .err-content {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        max-width:      24rem;
    }

    .err-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-lg);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
    }

    .err-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        margin:      0;
        line-height: var(--font-leading-relaxed);
    }

    .err-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

</style>
