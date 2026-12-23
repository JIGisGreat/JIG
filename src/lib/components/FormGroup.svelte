<script lang="ts">

    import FieldHint from './FieldHint.svelte';
    import type { Snippet } from 'svelte';

    interface Props {
        legend?:   string;
        required?: boolean;
        error?:    string;
        helper?:   string;
        inline?:   boolean;
        gap?:      string;
        children?: Snippet;
    }

    let {
        legend,
        required = false,
        error,
        helper,
        inline   = false,
        gap      = 'var(--space-sm)',
        children,
    }: Props = $props();

</script>

<fieldset class="fg-root" class:is-error={!!error}>
    {#if legend}
        <legend class="fg-legend">
            {legend}
            {#if required}<span class="fg-required" aria-hidden="true">*</span>{/if}
        </legend>
    {/if}
    <div class="fg-body" class:fg-inline={inline} style="gap: {gap}">
        {#if children}{@render children()}{/if}
    </div>
    {#if error}
        <FieldHint variant="error">{error}</FieldHint>
    {:else if helper}
        <FieldHint variant="helper">{helper}</FieldHint>
    {/if}
</fieldset>

<style>

    .fg-root {
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-lg);
        padding:        var(--space-md);
        margin:         0;
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .fg-root.is-error { border-color: var(--colour-border-error); }

    .fg-legend {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        font-family: var(--font-family-body);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        padding:     0 var(--space-2xs);
    }

    .fg-required {
        color:       var(--colour-feedback-error);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-bold);
        line-height: 1;
    }

    .fg-body {
        display:        flex;
        flex-direction: column;
    }

    .fg-inline {
        flex-direction: row;
        flex-wrap:      wrap;
        align-items:    center;
    }

</style>
