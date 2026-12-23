<script lang="ts">

    import type { Snippet } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        max?:      number;
        overlap?:  number;
        size?:     string;
        children?: Snippet;
        extra?:    number;
    }

    let {
        max     = 5,
        overlap = 8,
        size    = '2.25rem',
        children,
        extra,
    }: Props = $props();

</script>

<div
    class="ag-root"
    style="--ag-overlap: -{overlap}px; --ag-size: {size};"
    role="group"
    aria-label={t('Avatar group')}
>
    {@render children?.()}
    {#if extra && extra > 0}
        <div class="ag-extra" aria-label={t(['{n} more', '{n} more'], { n: extra })}>+{extra}</div>
    {/if}
</div>

<style>

    .ag-root {
        display:     inline-flex;
        align-items: center;
    }

    /* Each direct avatar child gets negative margin to overlap */
    .ag-root :global(.avatar-wrap + .avatar-wrap),
    .ag-root :global(.avatar-wrap ~ .avatar-wrap) {
        margin-inline-start: var(--ag-overlap, -8px);
    }

    /* Ring border so overlapping avatars are visually separated */
    .ag-root :global(.avatar-wrap) {
        box-shadow:    0 0 0 2px var(--colour-bg-surface);
        border-radius: var(--radius-circle);
        flex-shrink:   0;
    }

    .ag-extra {
        display:         inline-flex;
        align-items:     center;
        justify-content: center;
        width:           var(--ag-size, 2.25rem);
        height:          var(--ag-size, 2.25rem);
        border-radius:   50%;
        border:          var(--border-width-sm) solid var(--colour-border-default);
        background:      var(--colour-bg-subtle);
        box-shadow:      0 0 0 2px var(--colour-bg-surface);
        margin-inline-start:     var(--ag-overlap, -8px);
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-xs);
        font-weight:     var(--font-weight-semibold);
        color:           var(--colour-text-secondary);
        flex-shrink:     0;
    }

</style>
