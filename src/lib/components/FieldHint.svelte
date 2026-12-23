<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        variant?:  'helper' | 'error' | 'success' | 'warning';
        id?:       string;
        /** Dimmed, as the field it's under. */
        disabled?: boolean;
        children?: Snippet;
    }

    let {
        variant  = 'helper',
        id,
        disabled = false,
        children,
    }: Props = $props();

</script>

{#if children}
    <span
        class="fh-root fh-{variant}"
        class:is-disabled={disabled}
        {id}
        role={variant === 'error' ? 'alert' : undefined}
        aria-live={variant === 'error' ? 'polite' : undefined}
    >
        {@render children()}
    </span>
{/if}

<style>

    .fh-root {
        display:     block;
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        line-height: var(--font-leading-snug);
    }

    .fh-helper  { color: var(--colour-text-secondary); }
    .fh-error   { color: var(--colour-feedback-error-text); }
    .fh-success { color: var(--colour-feedback-success-text); }
    .fh-warning { color: var(--colour-feedback-warning-text); }
    .fh-root.is-disabled { opacity: 0.5; }

</style>
