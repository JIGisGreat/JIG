<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        title?:       string;
        description?: string;
        divided?:     boolean;
        children?:    Snippet;
    }

    let {
        title,
        description,
        divided  = false,
        children,
    }: Props = $props();

</script>

<section class="fs-root" class:fs-divided={divided}>
    {#if title || description}
        <div class="fs-header">
            {#if title}<h3 class="fs-title">{title}</h3>{/if}
            {#if description}<p class="fs-description">{description}</p>{/if}
        </div>
    {/if}
    <div class="fs-body">
        {#if children}{@render children()}{/if}
    </div>
</section>

<style>

    .fs-root {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-lg);
    }

    .fs-divided {
        padding-bottom: var(--space-xl);
        border-bottom:  var(--border-width-sm) solid var(--colour-border-default);
    }

    .fs-header {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .fs-title {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-md);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
        margin:      0;
    }

    .fs-description {
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        color:       var(--colour-text-secondary);
        margin:      0;
    }

    .fs-body {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-md);
    }

</style>
