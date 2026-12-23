<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        columns?:  number;
        gap?:      string;
        /** Fewer columns on a narrow screen; off, always `columns`, as in a widget, whose own
            width the screen's doesn't tell. */
        responsive?: boolean;
        children?: Snippet;
    }

    let {
        columns  = 3,
        gap      = 'var(--space-md)',
        responsive = true,
        children,
    }: Props = $props();

</script>

<div class="mg-root" class:is-responsive={responsive} style="--mg-cols: {columns}; --mg-gap: {gap};">
    {@render children?.()}
</div>

<style>

    .mg-root {
        column-count: var(--mg-cols);
        column-gap:   var(--mg-gap);
    }

    /* Each direct child breaks cleanly across columns */
    .mg-root > :global(*) {
        break-inside:  avoid;
        margin-bottom: var(--mg-gap);
        display:       block;
    }

    @media (max-width: 900px) {
        .mg-root.is-responsive {
            column-count: max(1, calc(var(--mg-cols) - 1));
        }
    }

    @media (max-width: 600px) {
        .mg-root.is-responsive {
            column-count: 1;
        }
    }

</style>
