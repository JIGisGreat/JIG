<script lang="ts">

    import { getContext } from 'svelte';
    import Icon           from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const ctx = getContext<any>('swiper');

</script>

{#if !ctx.should_hide_controls}
    <div class="sw-control">
        <button
            type="button"
            class="sw-btn"
            disabled={ctx.should_hide_prev}
            onclick={ctx.on_prev}
            aria-label={t('Previous')}
        >
            <Icon icon="lucide:chevron-left" size="1rem" colour="currentColor" />
        </button>
        <button
            type="button"
            class="sw-btn"
            disabled={ctx.should_hide_next}
            onclick={ctx.on_next}
            aria-label={t('Next')}
        >
            <Icon icon="lucide:chevron-right" size="1rem" colour="currentColor" />
        </button>
    </div>
{/if}

<style>

    .sw-control {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .sw-btn {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        justify-content: center;
        width:           1.5rem;
        height:          1.5rem;
        border-radius:   var(--radius-pill);
        color:           var(--colour-text-tertiary);
        cursor:          pointer;
        overflow:        hidden;
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .sw-btn:hover:not(:disabled) {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    .sw-btn:disabled {
        opacity: 0.4;
        cursor:  not-allowed;
    }

</style>
