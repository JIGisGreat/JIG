<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        children?: Snippet;
        attached?: boolean;
    }

    let {
        children,
        attached = true,
    }: Props = $props();

</script>

<div class="bg-root" class:is-attached={attached} role="group">
    {@render children?.()}
</div>

<style>

    .bg-root {
        display:     inline-flex;
        align-items: stretch;
    }

    .bg-root:not(.is-attached) {
        gap: var(--space-md);
    }

    /* Collapse borders between buttons when attached */
    .is-attached :global(.btn + .btn) { margin-inline-start: calc(var(--border-width-sm) * -1); }

    .is-attached :global(.btn:not(:first-child):not(:last-child)) {
        border-radius: 0;
    }

    .is-attached :global(.btn:first-child:not(:last-child)) {
        border-start-end-radius:    0;
        border-end-end-radius: 0;
    }

    .is-attached :global(.btn:last-child:not(:first-child)) {
        border-start-start-radius:    0;
        border-end-start-radius: 0;
    }

    /* Raise z-index on hover/focus so the full border shows */
    .is-attached :global(.btn:hover),
    .is-attached :global(.btn:focus-visible) { z-index: 1; position: relative; }

</style>
