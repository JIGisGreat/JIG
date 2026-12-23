<script lang="ts">
    import type { Snippet } from 'svelte';
    import { fade } from 'svelte/transition';
    import Icon from './Icon.svelte';
    import { portal } from '#lib/utils/portal.ts';
    import { popup_anchored } from '#lib/utils/popup_style.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';

    export interface DropdownItem {
        type?:     'item' | 'radio' | 'separator';
        label?:    string;
        icon?:     string;
        error?:    boolean;
        checked?:  boolean;
        disabled?: boolean;
        onclick?:  () => void;
        onchange?: (checked: boolean) => void;
    }

    interface Props {
        items:    DropdownItem[];
        trigger:  Snippet;
        side?:    'top' | 'right' | 'bottom' | 'left';
        align?:   'start' | 'center' | 'end';
        offset?:  number;
        open?:    boolean;
        onclose?: () => void;
    }

    let {
        items,
        trigger,
        side    = 'bottom',
        align   = 'start',
        offset  = 4,
        open    = $bindable(false),
        onclose,
    }: Props = $props();

    let trigger_el: HTMLElement | undefined = $state();
    let panel_el:   HTMLElement | undefined = $state();
    let panel_style = $state('');

    function open_panel() {
        if (trigger_el) panel_style = popup_anchored(trigger_el.getBoundingClientRect(), side, align, offset);
        open = true;
    }

    function close() {
        open = false;
        onclose?.();
    }

    function toggle(e: MouseEvent) {
        e.stopPropagation();
        if (open) close(); else open_panel();
    }

    function handle_outside(e: MouseEvent) {
        if (!open) return;
        if (!clickedIn(e, trigger_el, panel_el)) close();
    }

    function handle_keydown(e: KeyboardEvent) {
        if (open && e.key === 'Escape') close();
    }

</script>

<svelte:window onclick={handle_outside} onkeydown={handle_keydown} />

<span class="dropdown-root" bind:this={trigger_el} role="presentation" onclick={toggle}>
    {@render trigger()}
</span>

{#if open}
    <div
        use:portal
        bind:this={panel_el}
        class="dropdown-panel"
        style={panel_style}
        role="menu"
        transition:fade={{ duration: 120 }}
    >
        {#each items as item}
            {#if item.type === 'separator'}
                <div class="dd-sep" role="separator"></div>

            {:else if item.type === 'radio'}
                <button
                    class="dd-item dd-radio"
                    class:is-checked={item.checked}
                    disabled={item.disabled}
                    role="menuitemcheckbox"
                    aria-checked={item.checked}
                    onclick={(e) => { e.stopPropagation(); item.onchange?.(!item.checked); }}
                >
                    {#if item.icon}
                        <span class="dd-icon"><Icon icon={item.icon} size="1rem" /></span>
                    {/if}
                    <span class="dd-label">{item.label}</span>
                    {#if item.checked}
                        <span class="dd-check"><Icon icon="lucide:check" size="0.875rem" /></span>
                    {/if}
                </button>

            {:else}
                <button
                    class="dd-item"
                    class:dd-error={item.error}
                    disabled={item.disabled}
                    role="menuitem"
                    onclick={(e) => { e.stopPropagation(); item.onclick?.(); close(); }}
                >
                    {#if item.icon}
                        <span class="dd-icon"><Icon icon={item.icon} size="1rem" /></span>
                    {/if}
                    <span class="dd-label">{item.label}</span>
                </button>
            {/if}
        {/each}
    </div>
{/if}

<style>

    .dropdown-root {
        display: inline-flex;
        position: relative;
    }

    /* ---- Panel ---- */

    .dropdown-panel {
        position:       fixed;
        z-index:        var(--z-popup);
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        width:          18rem;
        background:     var(--colour-menu-inner);
        border:         var(--border-width-sm) solid var(--colour-menu-outline);
        border-radius:  calc(var(--radius-xl) * var(--menu-roundness));
        box-shadow:     var(--shadow-md);
        padding:        var(--space-2xs);
        outline:        none;
    }

    /* ---- Items ---- */

    .dd-item {
        display:         flex;
        align-items:     center;
        gap:             var(--space-xs);
        height:          2.5rem;
        padding:         0 var(--space-sm);
        border-radius:   calc(var(--radius-lg) * var(--menu-item-roundness));
        border:          none;
        background:      var(--colour-menu-item-inner);
        cursor:          pointer;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        font-weight:     var(--font-weight-normal);
        color:           var(--colour-menu-item-text);
        text-align:      start;
        width:           100%;
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
    }

    .dd-item:hover:not(:disabled) {
        background: var(--colour-menu-item-inner-selected);
        color:      var(--colour-menu-item-text-selected);
    }

    .dd-item:disabled {
        cursor:  not-allowed;
        opacity: 0.4;
    }

    .dd-item.dd-error {
        color: var(--colour-feedback-error);
    }

    .dd-item.dd-error:hover:not(:disabled) {
        background: var(--colour-feedback-error-subtle);
        color:      var(--colour-feedback-error);
    }

    /* Radio-specific */

    .dd-radio .dd-check {
        margin-inline-start: auto;
        color:       var(--colour-menu-item-item);
    }

    /* Icons */

    .dd-icon {
        display:    flex;
        align-items: center;
        flex-shrink: 0;
        color:       inherit;
    }

    .dd-label {
        flex: 1;
    }

    /* Separator */

    .dd-sep {
        height:     1px;
        background: var(--colour-border-default);
        margin:     var(--space-3xs) 0;
    }

</style>
