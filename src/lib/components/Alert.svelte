<script lang="ts">

    import Icon        from './Icon.svelte';
    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    type Variant = 'info' | 'success' | 'warning' | 'error';

    interface Props {
        variant?:      Variant;
        title?:        string;
        description?:  string;
        action_label?: string;
        onaction?:     () => void;
        onclose?:      () => void;
        children?:     Snippet;
        /** Its surface's own look over the theme's, as an inline style: a widget's Layout
            (docs/editors/layout-editor/layout.md). */
        surface?:      string;
    }

    let {
        variant = 'info',
        title,
        description,
        action_label,
        onaction,
        onclose,
        children,
        surface,
    }: Props = $props();

    const icons: Record<Variant, string> = {
        info:    'lucide:info',
        success: 'lucide:check-circle-2',
        warning: 'lucide:triangle-alert',
        error:   'lucide:alert-circle',
    };

    const live: Record<Variant, 'polite' | 'assertive'> = {
        info:    'polite',
        success: 'polite',
        warning: 'polite',
        error:   'assertive',
    };

</script>

<div
    class="al-root al-{variant}"
    role="alert"
    aria-live={live[variant]}
    style={surface}
>
    <span class="al-icon">
        <Icon icon={icons[variant]} size="1.125rem" colour="var(--al-colour)" />
    </span>
    <div class="al-body">
        {#if title}<p class="al-title">{title}</p>{/if}
        {#if description}<p class="al-description">{description}</p>{/if}
        {#if children}<div class="al-content">{@render children()}</div>{/if}
        {#if action_label && onaction}
            <button class="al-action" type="button" onclick={onaction}>{action_label}</button>
        {/if}
    </div>
    {#if onclose}
        <button class="al-close" type="button" aria-label={t('Dismiss')} onclick={onclose}>
            <Icon icon="lucide:x" size="1rem" colour="var(--al-colour)" />
        </button>
    {/if}
</div>

<style>

    .al-root {
        display:     flex;
        align-items: flex-start;
        gap:         var(--space-sm);
        width:       100%;
        padding-block:     var(--space-md);
        padding-inline:     calc(var(--space-md) - 4px) var(--space-md);
        border-inline-start: 4px solid var(--al-colour);
        border-radius: var(--radius-sm);
        background:  var(--al-bg);
        box-sizing:  border-box;
    }

    .al-icon { flex-shrink: 0; padding-top: 1px; }

    .al-body {
        flex:           1;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      0;
    }

    .al-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--al-text);
        margin:      0;
    }

    .al-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--al-text);
        opacity:     0.8;
        margin:      0;
    }

    .al-content {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--al-text);
    }

    .al-action {
        all:            unset;
        box-sizing:     border-box;
        display:        inline-flex;
        margin-top:     var(--space-2xs);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-xs);
        font-weight:    var(--font-weight-semibold);
        color:          var(--al-colour);
        cursor:         pointer;
        text-decoration: underline;
        text-underline-offset: 2px;
        transition:     opacity var(--duration-fast) var(--ease-out);
    }

    .al-action:hover { opacity: 0.75; }

    .al-close {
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

    .al-close:hover { opacity: 1; }

    /* Variants */

    .al-info {
        --al-colour: var(--colour-feedback-info);
        --al-bg:     var(--colour-feedback-info-subtle);
        --al-text:   var(--colour-feedback-info-text);
    }

    .al-success {
        --al-colour: var(--colour-feedback-success);
        --al-bg:     var(--colour-feedback-success-subtle);
        --al-text:   var(--colour-feedback-success-text);
    }

    .al-warning {
        --al-colour: var(--colour-feedback-warning);
        --al-bg:     var(--colour-feedback-warning-subtle);
        --al-text:   var(--colour-feedback-warning-text);
    }

    .al-error {
        --al-colour: var(--colour-feedback-error);
        --al-bg:     var(--colour-feedback-error-subtle);
        --al-text:   var(--colour-feedback-error-text);
    }

</style>
