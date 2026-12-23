<script lang="ts">
    import type { Snippet } from 'svelte';
    import { slide } from 'svelte/transition';
    import { cubicOut } from 'svelte/easing';
    import Icon from './Icon.svelte';

    interface Props {
        /** Its name, shown in the trigger unless `header` is given. */
        label:     string;
        /** What the trigger shows in place of the label, such as a name with a status beside it. */
        header?:   Snippet;
        /** Buttons at the trigger's right, after the arrow (Delete, say), beside the trigger
            rather than in it, so clicking one doesn't open or close it. */
        actions?:  Snippet;
        children:  Snippet;
        open?:     boolean;
        disabled?: boolean;
        /** Its content drawn while it's closed too, marked `data-closed`, for a page that opens
            it without Svelte: a published one, whose script (`engine/jig/sites/moves.js`) reads
            these classes. */
        keep?:     boolean;
    }

    let {
        label,
        header,
        actions,
        children,
        open     = $bindable(false),
        disabled = false,
        keep     = false,
    }: Props = $props();

    function toggle() {
        if (!disabled) open = !open;
    }
</script>

<div class="accordion" class:is-open={open} class:is-disabled={disabled}>
    <div class="accordion-bar">
        <button
            class="accordion-trigger"
            type="button"
            onclick={toggle}
            aria-expanded={open}
            {disabled}
        >
            {#if header}
                <div class="accordion-header">{@render header()}</div>
            {:else}
                <span class="accordion-label">{label}</span>
            {/if}
            <span class="accordion-chevron">
                <Icon icon="lucide:chevron-down" size="1rem" />
            </span>
        </button>
        {#if actions}<div class="accordion-actions">{@render actions()}</div>{/if}
    </div>
    {#if keep}
        <div class="accordion-content" data-closed={!open || undefined}>
            <div class="accordion-body">
                {@render children()}
            </div>
        </div>
    {:else if open}
        <div class="accordion-content" transition:slide={{ duration: 200, easing: cubicOut }}>
            <div class="accordion-body">
                {@render children()}
            </div>
        </div>
    {/if}
</div>

<style>

    /* A box (docs/library/themes.md#controls), as a card is. */
    .accordion {
        width:         100%;
        border:        var(--border-width-sm) solid var(--colour-box-outline);
        border-radius: calc(var(--radius-lg) * var(--box-roundness));
        background:    var(--colour-box-inner);
        color:         var(--colour-box-text);
        overflow:      hidden;
    }

    .accordion-bar { display: flex; align-items: center; }

    .accordion-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        padding:     0 var(--space-2xs);
    }

    .accordion.is-open .accordion-bar {
        border-bottom: var(--border-width-sm) solid var(--colour-box-outline);
    }

    .accordion-trigger {
        flex:            1;
        min-width:       0;
        height:          2.5rem;
        display:         flex;
        align-items:     center;
        justify-content: space-between;
        gap:             var(--space-xs);
        padding:         0 var(--space-md);
        background:      none;
        border:          none;
        cursor:          pointer;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        font-weight:     var(--font-weight-semibold);
        color:           var(--colour-box-text);
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .accordion-trigger:hover:not(:disabled) {
        background: var(--colour-state-hover);
    }

    .accordion-trigger:disabled {
        cursor:  not-allowed;
        opacity: 0.5;
    }

    .accordion-trigger:focus-visible {
        box-shadow: var(--shadow-focus-ring);
    }

    .accordion-header {
        display:     flex;
        flex:        1;
        align-items: center;
        gap:         var(--space-sm);
        min-width:   0;
        text-align:  start;
    }

    .accordion-chevron {
        flex-shrink: 0;
        display:     flex;
        color:       inherit;
        transition:  transform var(--duration-normal) var(--ease-out);
    }

    .accordion.is-open .accordion-chevron {
        transform: rotate(180deg);
    }

    .accordion-content { overflow: hidden; }

    .accordion-body {
        padding: var(--space-xs) var(--space-md) var(--space-md);
    }

</style>
