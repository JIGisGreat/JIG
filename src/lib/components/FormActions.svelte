<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    type Align = 'start' | 'end' | 'center' | 'between';

    interface Props {
        align?:    Align;
        children?: Snippet;
    }

    let {
        align    = 'end',
        children,
    }: Props = $props();

</script>

<div class="fa-root fa-{align}" role="group" aria-label={t('Form actions')}>
    {#if children}{@render children()}{/if}
</div>

<style>

    .fa-root {
        display:     flex;
        align-items: center;
        flex-wrap:   wrap;
        gap:         var(--space-sm);
    }

    .fa-start   { justify-content: flex-start; }
    .fa-end     { justify-content: flex-end; }
    .fa-center  { justify-content: center; }
    .fa-between { justify-content: space-between; }

</style>
