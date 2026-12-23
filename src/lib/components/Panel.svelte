<script lang="ts">

    import type { Snippet } from 'svelte';

    type Variant = 'default' | 'subtle' | 'outlined';

    interface Props {
        variant?:  Variant;
        padding?:  string;
        children?: Snippet;
    }

    let {
        variant = 'default',
        padding = 'var(--space-lg)',
        children,
    }: Props = $props();

</script>

<section class="pn-root pn-{variant}" style="padding: {padding};">
    {@render children?.()}
</section>

<style>

    .pn-root {
        width:         100%;
        border-radius: var(--radius-lg);
        box-sizing:    border-box;
    }

    .pn-default {
        background: var(--colour-bg-surface);
        border:     var(--border-width-sm) solid var(--colour-border-default);
    }

    .pn-subtle {
        background: var(--colour-bg-subtle);
        border:     none;
    }

    .pn-outlined {
        background: transparent;
        border:     var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
