<script lang="ts">

    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    type Variant = 'info' | 'neutral' | 'success' | 'warning' | 'error';

    interface Props {
        title?:       string;
        description?: string;
        variant?:     Variant;
        onclose?:     () => void;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?:     string;
    }

    let {
        title,
        description,
        variant = 'neutral',
        onclose,
        surface,
    }: Props = $props();

    const icons: Record<Variant, string> = {
        info:    'lucide:info',
        neutral: 'lucide:info',
        success: 'lucide:check-circle',
        warning: 'lucide:triangle-alert',
        error:   'lucide:alert-circle',
    };

    const icon = $derived(icons[variant]);

</script>

<div class="callout callout-{variant}" role="alert" style={surface}>
    <div class="callout-body">
        <Icon {icon} size="var(--size-md)" colour="var(--callout-colour)" />
        <div class="callout-content">
            {#if title}
                <p class="callout-title">{title}</p>
            {/if}
            {#if description}
                <p class="callout-description">{description}</p>
            {/if}
        </div>
    </div>
    {#if onclose}
        <button class="callout-close" onclick={onclose} aria-label={t('Dismiss')}>
            <Icon icon="lucide:x" size="var(--size-md)" colour="var(--callout-colour)" />
        </button>
    {/if}
</div>

<style>

    .callout {
        display:         flex;
        align-items:     flex-start;
        justify-content: space-between;
        gap:             var(--space-md);
        padding:         var(--space-md);
        border-radius:   var(--radius-md);
        border:          var(--border-width-sm) solid var(--callout-colour);
        background:      var(--callout-bg);
    }

    .callout-body {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-sm);
    }

    .callout-content {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .callout-title {
        font-family: var(--font-family-body);
        font-weight: var(--font-weight-semibold);
        font-size:   var(--font-size-sm);
        color:       var(--callout-text);
    }

    .callout-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--callout-text);
        opacity:     0.75;
    }

    .callout-close {
        display:     flex;
        align-items: center;
        background:  none;
        border:      none;
        cursor:      pointer;
        padding:     0;
        flex-shrink: 0;
        opacity:     0.6;
        transition:  opacity var(--duration-fast) var(--ease-out);
    }

    .callout-close:hover { opacity: 1; }

    .callout-info {
        --callout-bg:     var(--colour-feedback-info-subtle);
        --callout-text:   var(--colour-feedback-info-text);
        --callout-colour: var(--colour-feedback-info);
    }

    .callout-neutral {
        --callout-bg:     var(--colour-bg-surface);
        --callout-text:   var(--colour-text-primary);
        --callout-colour: var(--colour-text-secondary);
    }

    .callout-success {
        --callout-bg:     var(--colour-feedback-success-subtle);
        --callout-text:   var(--colour-feedback-success-text);
        --callout-colour: var(--colour-feedback-success);
    }

    .callout-warning {
        --callout-bg:     var(--colour-feedback-warning-subtle);
        --callout-text:   var(--colour-feedback-warning-text);
        --callout-colour: var(--colour-feedback-warning);
    }

    .callout-error {
        --callout-bg:     var(--colour-feedback-error-subtle);
        --callout-text:   var(--colour-feedback-error-text);
        --callout-colour: var(--colour-feedback-error);
    }

</style>
