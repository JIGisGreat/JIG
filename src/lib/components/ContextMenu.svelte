<script lang="ts">

    import { fade } from 'svelte/transition';
    import Icon from './Icon.svelte';
    import type { Snippet } from 'svelte';
    import { page_rtl } from '#lib/utils/popup_style.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';

    export interface ContextMenuItem {
        type?:     'item' | 'separator';
        label?:    string;
        icon?:     string;
        error?:    boolean;
        disabled?: boolean;
        onclick?:  () => void;
    }

    interface Props {
        items:     ContextMenuItem[];
        children?: Snippet;
    }

    let {
        items,
        children,
    }: Props = $props();

    let open        = $state(false);
    let panel_el:   HTMLElement | undefined = $state();
    let region_el:  HTMLElement | undefined = $state();
    let panel_style = $state('');


    function open_at(x: number, y: number) {
        const vw   = window.innerWidth;
        const vh   = window.innerHeight;
        // Toward the line's end, leftward under right to left, unless there's no room that way.
        const left = page_rtl() ? (x - 200 < 0 ? x : x - 200) : x + 200 > vw ? x - 200 : x;
        const top  = y + 280 > vh ? y - 280 : y;
        panel_style = `left:${Math.max(4, left)}px;top:${Math.max(4, top)}px`;
        open = true;
    }

    function close() {
        open = false;
    }

    function handle_contextmenu(e: MouseEvent) {
        e.preventDefault();
        open_at(e.clientX, e.clientY);
    }

    function handle_outside(e: MouseEvent) {
        if (!open) return;
        if (!clickedIn(e, panel_el)) close();
    }

    function handle_keydown(e: KeyboardEvent) {
        if (open && e.key === 'Escape') close();
    }

    function handle_global_contextmenu(e: MouseEvent) {
        if (!clickedIn(e, region_el)) close();
    }

</script>

<svelte:window
    onclick={handle_outside}
    onkeydown={handle_keydown}
    oncontextmenu={handle_global_contextmenu}
/>

<div
    class="cm-region"
    bind:this={region_el}
    role="presentation"
    oncontextmenu={handle_contextmenu}
>
    {#if children}{@render children()}{/if}
</div>

{#if open}
    <div
        use:portal
        bind:this={panel_el}
        class="ctxm-panel"
        style={panel_style}
        role="menu"
        transition:fade={{ duration: 100 }}
    >
        {#each items as item}
            {#if item.type === 'separator'}
                <div class="cm-sep" role="separator"></div>
            {:else}
                <button
                    class="cm-item"
                    class:cm-error={item.error}
                    disabled={item.disabled}
                    role="menuitem"
                    type="button"
                    onclick={(e) => { e.stopPropagation(); item.onclick?.(); close(); }}
                >
                    {#if item.icon}
                        <span class="cm-icon">
                            <Icon icon={item.icon} size="1rem" colour="currentColor" />
                        </span>
                    {/if}
                    <span class="cm-label">{item.label}</span>
                </button>
            {/if}
        {/each}
    </div>
{/if}

<style>

    .cm-region { display: contents; }

    .ctxm-panel {
        position:       fixed;
        z-index:        var(--z-popup);
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      12rem;
        background:     var(--colour-menu-inner);
        border:         var(--border-width-sm) solid var(--colour-menu-outline);
        border-radius:  calc(var(--radius-xl) * var(--menu-roundness));
        box-shadow:     var(--shadow-md);
        padding:        var(--space-2xs);
    }

    .cm-item {
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        height:        2.25rem;
        padding:       0 var(--space-sm);
        border-radius: calc(var(--radius-lg) * var(--menu-item-roundness));
        border:        none;
        background:    var(--colour-menu-item-inner);
        cursor:        pointer;
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        color:         var(--colour-menu-item-text);
        text-align:    start;
        width:         100%;
        transition:    background var(--duration-fast) var(--ease-out),
                       color      var(--duration-fast) var(--ease-out);
    }

    .cm-item:hover:not(:disabled) {
        background: var(--colour-menu-item-inner-selected);
        color:      var(--colour-menu-item-text-selected);
    }

    .cm-item:disabled { cursor: not-allowed; opacity: 0.4; }

    .cm-item.cm-error { color: var(--colour-feedback-error); }
    .cm-item.cm-error:hover:not(:disabled) {
        background: var(--colour-feedback-error-subtle);
        color:      var(--colour-feedback-error);
    }

    .cm-icon  { display: flex; align-items: center; flex-shrink: 0; }
    .cm-label { flex: 1; }

    .cm-sep {
        height:     1px;
        background: var(--colour-border-default);
        margin:     var(--space-3xs) 0;
    }

</style>
