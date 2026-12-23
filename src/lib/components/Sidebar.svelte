<script lang="ts">

    import type { Snippet } from 'svelte';
    import Icon from './Icon.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';

    interface Props {
        open?:    boolean;
        header?:  Snippet<[{ open: boolean }]>;
        children?: Snippet<[{ open: boolean }]>;
        footer?:  Snippet<[{ open: boolean }]>;
    }

    let {
        open     = $bindable(true),
        header,
        children,
        footer,
    }: Props = $props();

    let sidebar_el: HTMLElement | undefined = $state();

    function handle_outside(e: MouseEvent) {
        if (!open) return;
        if (!clickedIn(e, sidebar_el)) {
            if (window.innerWidth < 768) open = false;
        }
    }

</script>

<svelte:window onclick={handle_outside} />

<div class="sidebar background-blur" class:sidebar-open={open} bind:this={sidebar_el}>

    {#if header}
        <div class="sidebar-header">
            {@render header({ open })}
        </div>
    {/if}

    <div class="sidebar-content">
        {@render children?.({ open })}
    </div>

    {#if footer}
        <div class="sidebar-footer">
            {@render footer({ open })}
        </div>
    {/if}

    <button
        class="sidebar-toggle"
        onclick={(e) => { e.stopPropagation(); open = !open; }}
        aria-label={open ? t('Collapse sidebar') : t('Expand sidebar')}
    >
        <Icon
            icon={open ? 'lucide:panel-left-close' : 'lucide:panel-left-open'}
            size="var(--font-size-md)"
            colour="currentColor"
        />
    </button>

</div>

<style>

    .sidebar {
        position:       relative;
        display:        flex;
        flex-direction: column;
        height:         100%;
        width:          auto;
        overflow:       hidden;
        border-inline-end:   var(--border-width-sm) solid var(--colour-border-default);
        background:     color-mix(in srgb, var(--colour-bg-surface) calc(var(--opacity-50) * 100%), transparent);
        transition:     width var(--duration-normal) var(--ease-out);
        flex-shrink:    0;
    }

    .sidebar-open {
        width: auto;
    }

    /* ---- Sections ---- */

    .sidebar-header {
        flex-shrink: 0;
        padding:     var(--space-md) var(--space-sm) 0;
        overflow:    hidden;
    }

    .sidebar-content {
        flex:       1;
        overflow-y: auto;
        overflow-x: hidden;
        padding:    var(--space-sm);
        scrollbar-width: none;
    }

    .sidebar-content::-webkit-scrollbar {
        display: none;
    }

    .sidebar-footer {
        flex-shrink:  0;
        border-top:   var(--border-width-sm) solid var(--colour-border-default);
        padding:      var(--space-sm);
        overflow:     hidden;
    }

    /* ---- Toggle button ---- */

    .sidebar-toggle {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        justify-content: center;
        width:         100%;
        height:        2.5rem;
        flex-shrink:   0;
        cursor:        pointer;
        color:         var(--colour-text-secondary);
        border-top:    var(--border-width-sm) solid var(--colour-border-default);
        transition:    background var(--duration-fast) var(--ease-out),
                       color      var(--duration-fast) var(--ease-out);
    }

    .sidebar-toggle:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    /* ---- Mobile overlay ---- */

    @media (max-width: 768px) {
        .sidebar {
            position:   fixed;
            top:        0;
            inset-inline-start:       0;
            height:     100dvh;
            z-index:    var(--z-overlay);
            width:      0;
            box-shadow: var(--shadow-md);
            transform:  translateX(-100%);
            transition: width      var(--duration-normal) var(--ease-out),
                        transform  var(--duration-normal) var(--ease-out);
        }

        .sidebar:dir(rtl) { transform: translateX(100%); }

        .sidebar-open, .sidebar-open:dir(rtl) {
            width:     16rem;
            transform: translateX(0);
        }
    }

</style>
