<script lang="ts">

    import type { Snippet } from 'svelte';

    interface Props {
        label?:    string;
        gap?:      string;
        children?: Snippet;
    }

    let {
        label,
        gap = 'var(--space-xs)',
        children,
    }: Props = $props();

</script>

<div class="tg-root">
    <div class="tg-list" role="list" aria-label={label} style="gap: {gap};">
        {@render children?.()}
    </div>
</div>

<style>

    .tg-root { width: 100%; }

    .tg-list {
        display:   flex;
        flex-wrap: wrap;
    }

</style>
