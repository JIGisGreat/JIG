<!-- A tooltip on what's inside it, or on an info icon when nothing is. The bubble is the window's
     (`TooltipLayer`), as for every `data-tooltip`. -->
<script lang="ts">
    import type { Snippet } from 'svelte';
    import Icon from './Icon.svelte';

    interface Props {
        label:     string;
        children?: Snippet;
    }

    let { label, children }: Props = $props();
</script>

<span class="tooltip-root" data-tooltip={label}>
    {#if children}
        {@render children()}
    {:else}
        <span class="tooltip-icon" role="img" aria-label={label}>
            <Icon icon="lucide:info" size="1rem" />
        </span>
    {/if}
</span>

<style>

    .tooltip-root {
        display:     inline-flex;
        align-items: center;
    }

    .tooltip-icon {
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        color:           var(--colour-text-secondary);
        transition:      color var(--duration-fast) var(--ease-out);
    }

    .tooltip-icon:hover { color: var(--colour-text-primary); }

</style>
