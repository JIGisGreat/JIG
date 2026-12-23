<!-- A model Add Model offers, in one line: what it is, then what can be done with it (921c's
     direction, d04b). The line's parts are classes styled here, so Add Model and its convert
     offer draw them alike: `ms-icon` (toned `ms-ok`, `ms-warn`, `ms-bad`), `ms-name`, `ms-part`
     and `ms-actions`. The models had are cards (ModelCard). -->
<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        label?:   string;
        children: Snippet;
    }

    let { label, children }: Props = $props();

</script>

<div class="ms-row" role="listitem" aria-label={label}>
    {@render children()}
</div>

<style>

    .ms-row {
        display:       flex;
        align-items:   center;
        flex-wrap:     wrap;
        gap:           var(--space-xs) var(--space-sm);
        min-height:    var(--size-2xl);
        padding-block:       var(--space-2xs);
        padding-inline:       var(--space-sm) var(--space-2xs);
        border:        var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-lg);
        background:    var(--colour-bg-surface);
        font-size:     var(--font-size-sm);
    }

    .ms-row :global(.ms-icon) { display: flex; color: var(--colour-text-secondary); }
    .ms-row :global(.ms-ok)   { color: var(--colour-feedback-success-text); }
    .ms-row :global(.ms-warn) { color: var(--colour-feedback-warning-text); }
    .ms-row :global(.ms-bad)  { color: var(--colour-feedback-error-text); }

    .ms-row :global(.ms-name) { font-weight: var(--font-weight-semibold); color: var(--colour-text-primary); overflow-wrap: anywhere; }

    .ms-row :global(.ms-part) {
        padding-inline-start:  var(--space-sm);
        border-inline-start:   var(--border-width-sm) solid var(--colour-border-default);
        color:         var(--colour-text-secondary);
        overflow-wrap: anywhere;
    }

    .ms-row :global(.ms-part.ms-warn) { color: var(--colour-feedback-warning-text); }
    .ms-row :global(.ms-part.ms-ok)   { color: var(--colour-feedback-success-text); }
    .ms-row :global(.ms-part.ms-bad)  { color: var(--colour-feedback-error-text); }

    .ms-row :global(.ms-actions) { display: flex; align-items: center; gap: var(--space-xs); margin-inline-start: auto; }
    .ms-row :global(.ms-actions .ms-part) { border-inline-start: none; }

</style>
