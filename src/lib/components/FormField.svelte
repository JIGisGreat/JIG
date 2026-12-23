<!-- A form field's frame: its label above, the field (children), and its error or helper text
     under it. Compact, the field shows its own label inside it and the text is a tooltip on the
     whole. The pickers are drawn in it, so their labels and messages match TextField's. -->
<script lang="ts">

    import FieldHint from './FieldHint.svelte';
    import Tooltip   from './Tooltip.svelte';
    import type { Snippet } from 'svelte';

    interface Props {
        label?:    string;
        required?: boolean;
        error?:    string;
        helper?:   string;
        /** The field's id, for the label; the messages are `${id}-msg`. */
        id?:       string;
        /** An info icon beside the label. */
        tooltip?:  string;
        disabled?: boolean;
        /** Dense single row: no label above, messages as a tooltip. */
        compact?:  boolean;
        /** As wide as the field, not the row (an icon button beside another field). */
        fit?:      boolean;
        children?: Snippet;
    }

    let {
        label,
        required = false,
        error,
        helper,
        id,
        tooltip,
        disabled = false,
        compact  = false,
        fit      = false,
        children,
    }: Props = $props();

    const _uid   = `ff-${Math.floor(Math.random() * 1e8)}`;
    const msg_id = $derived(`${id ?? _uid}-msg`);

</script>

<div class="ff-root" class:is-compact={compact} class:is-fit={fit} data-tooltip={compact ? (error ?? helper) : undefined}>
    {#if label && !compact}
        <label class="ff-label" class:is-disabled={disabled} for={id}>
            {label}
            {#if tooltip}<Tooltip label={tooltip} />{/if}
            {#if required}<span class="ff-required" aria-hidden="true">*</span>{/if}
        </label>
    {/if}
    {@render children?.()}
    {#if compact}
        <!-- Messages are the tooltip. -->
    {:else if error}
        <FieldHint variant="error" id={msg_id}>{error}</FieldHint>
    {:else if helper}
        <FieldHint variant="helper" id={msg_id} {disabled}>{helper}</FieldHint>
    {/if}
</div>

<style>

    .ff-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    .ff-root.is-compact { gap: 0; min-width: 0; }
    .ff-root.is-fit     { width: auto; }

    .ff-label {
        display:     flex;
        align-items: center;
        gap:         var(--space-3xs);
        font-size:   var(--font-size-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        line-height: var(--font-leading-none);
        user-select: none;
    }

    .ff-label.is-disabled { opacity: 0.5; }

    .ff-required {
        color:       var(--colour-feedback-error);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-bold);
        line-height: 1;
    }

</style>
