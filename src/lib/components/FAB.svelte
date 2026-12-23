<script lang="ts">

    import Icon from './Icon.svelte';
    import type { Snippet } from 'svelte';

    type Position = 'bottom-right' | 'bottom-left' | 'bottom-center';
    type Size     = 'sm' | 'md' | 'lg';

    interface Props {
        icon?:     string;
        label:     string;
        position?: Position;
        size?:     Size;
        fixed?:    boolean;
        onclick?:  () => void;
        children?: Snippet;
    }

    let {
        icon,
        label,
        position = 'bottom-right',
        size     = 'md',
        fixed    = true,
        onclick,
        children,
    }: Props = $props();

</script>

<button
    class="fab-root fab-{size}"
    class:fab-fixed={fixed}
    class:fab-br={position === 'bottom-right'}
    class:fab-bl={position === 'bottom-left'}
    class:fab-bc={position === 'bottom-center'}
    aria-label={label}
    type="button"
    {onclick}
>
    {#if children}
        {@render children()}
    {:else if icon}
        <Icon {icon} size="var(--fab-icon-size)" colour="currentColor" />
    {/if}
</button>

<style>

    .fab-root {
        --fab-icon-size: 1.5rem;
        display:         flex;
        align-items:     center;
        justify-content: center;
        border-radius:   var(--radius-circle);
        border:          none;
        cursor:          pointer;
        background:      var(--colour-primary);
        color:           var(--colour-text-on-primary);
        box-shadow:      var(--shadow-md);
        transition:      background   var(--duration-fast) var(--ease-out),
                         transform    var(--duration-fast) var(--ease-out),
                         box-shadow   var(--duration-fast) var(--ease-out);
    }

    .fab-root:hover  { background: var(--colour-accent); transform: scale(1.05); }
    .fab-root:active { transform: scale(0.97); box-shadow: none; }

    .fab-sm { width: 2.5rem; height: 2.5rem; --fab-icon-size: 1.125rem; }
    .fab-md { width: 3.5rem; height: 3.5rem; --fab-icon-size: 1.5rem;   }
    .fab-lg { width: 4.5rem; height: 4.5rem; --fab-icon-size: 1.75rem;  }

    .fab-fixed { position: fixed; z-index: var(--z-raised); }

    .fab-br { bottom: var(--space-xl); inset-inline-end: var(--space-xl); }
    .fab-bl { bottom: var(--space-xl); inset-inline-start:  var(--space-xl); }
    .fab-bc { bottom: var(--space-xl); left: 50%; transform: translateX(-50%); } /* physical: centred */
    .fab-bc.fab-root:hover  { transform: translateX(-50%) scale(1.05); }
    .fab-bc.fab-root:active { transform: translateX(-50%) scale(0.97); }

</style>
