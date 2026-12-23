<script lang="ts">

    import { getContext }  from 'svelte';
    import type { Snippet } from 'svelte';

    interface Props {
        is_last?:           boolean;
        connection_height?: number;
        children?:          Snippet;
    }

    let { is_last = false, connection_height, children }: Props = $props();

    const get_status = getContext<(() => 'active' | 'default') | undefined>('nf_status');
    const status     = $derived(get_status?.() ?? 'active');
    const corner_h   = $derived(connection_height ? `${connection_height}px` : '50%');

</script>

<div class="nl-wrap">
    {#if !is_last}
        <div class="nl-divider" class:is-active={status === 'active'}></div>
    {/if}
    <div
        class="nl-corner"
        class:is-active={status === 'active'}
        style="height: {corner_h}"
    ></div>
    <div class="nl-content">
        {@render children?.()}
    </div>
</div>

<style>

    .nl-wrap {
        position:   relative;
        padding-block:    var(--space-xs);
        padding-inline:    0.4375rem 0;
        transition: all var(--duration-fast) var(--ease-out);
    }

    /* Vertical connector line */
    .nl-divider {
        position:   absolute;
        inset-inline-start:       1.25rem;
        top:        0;
        bottom:     0;
        width:      1px;
        background: var(--colour-border-default);
    }
    .nl-divider.is-active { background: var(--colour-accent); }

    /* L-shaped corner bracket */
    .nl-corner {
        position:      absolute;
        inset-inline-start:          1.25rem;
        top:           0;
        width:         0.75rem;
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        border-inline-start:   var(--border-width-sm) solid var(--colour-border-default);
        border-start-start-radius: 0;
        border-start-end-radius: 0;
        border-end-end-radius: 0;
        border-end-start-radius: 0.625rem;
    }
    .nl-corner.is-active {
        border-bottom-color: var(--colour-accent);
        border-inline-start-color:   var(--colour-accent);
    }

    /* Content area */
    .nl-content {
        position:       relative;
        display:        flex;
        flex-direction: column;
        overflow:       hidden;
        padding-inline-start:   1.5625rem;
    }

</style>
