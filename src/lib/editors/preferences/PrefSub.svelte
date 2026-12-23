<!-- A part of a PrefSection: a subheading, a line saying what it's for, and its settings
     (docs/editors/preferences/layout.md#layout). -->
<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        title:        string;
        description?: string;
        children?:    Snippet;
    }

    let { title, description, children }: Props = $props();

</script>

<div class="psub">
    <div class="psub-title">{title}</div>
    {#if description}<div class="psub-description">{description}</div>{/if}
    {@render children?.()}
</div>

<style>

    .psub {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
        padding-top:    var(--space-sm);
    }

    .psub-title { font-weight: var(--font-weight-semibold); }

    .psub-description {
        color:       var(--colour-text-tertiary);
        line-height: var(--font-leading-relaxed);
    }

</style>
