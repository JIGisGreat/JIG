<script lang="ts">

    import Icon from './Icon.svelte';
    import { fade } from 'svelte/transition';
    import { portal } from '#lib/utils/portal.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';

    export interface SplitButtonItem {
        label:    string;
        icon?:    string;
        onclick?: () => void;
    }

    type Variant = 'solid' | 'outline' | 'ghost';

    interface Props {
        label:        string;
        items:        SplitButtonItem[];
        prefix_icon?: string;
        variant?:     Variant;
        disabled?:    boolean;
        align?:       'start' | 'center' | 'end';
        /** One compact-control row high, with the compact font, as a compact `Button`. */
        compact?:     boolean;
        onclick?:     () => void;
    }

    let {
        label,
        items,
        prefix_icon,
        variant  = 'solid',
        disabled = false,
        align    = 'end',
        compact  = false,
        onclick,
    }: Props = $props();

    let caret_el:   HTMLElement | undefined = $state();
    let panel_el:   HTMLElement | undefined = $state();
    let open        = $state(false);
    let panel_style = $state('');

    const offset = 4;

    function compute_style(r: DOMRect): string {
        const vw = window.innerWidth;
        const parts = [`top:${r.bottom + offset}px`];
        if      (align === 'start')  parts.push(`left:${r.left}px`);
        else if (align === 'end')    parts.push(`right:${vw - r.right}px`);
        else                         parts.push(`left:${r.left + r.width / 2}px;transform:translateX(-50%)`);
        return parts.join(';');
    }

    function open_panel(e: MouseEvent) {
        e.stopPropagation();
        if (open) { open = false; return; }
        if (caret_el) panel_style = compute_style(caret_el.getBoundingClientRect());
        open = true;
    }

    function close() { open = false; }

    function handle_outside(e: MouseEvent) {
        if (!open) return;
        if (!clickedIn(e, caret_el, panel_el)) close();
    }

    function handle_keydown(e: KeyboardEvent) {
        if (open && e.key === 'Escape') close();
    }


</script>

<svelte:window onclick={handle_outside} onkeydown={handle_keydown} />

<div class="split-btn split-{variant}" class:split-disabled={disabled} class:split-compact={compact}>

    <button
        class="split-main"
        {disabled}
        onclick={(e) => { e.stopPropagation(); onclick?.(); }}
    >
        {#if prefix_icon}
            <Icon icon={prefix_icon} size="var(--font-size-md)" colour="currentColor" />
        {/if}
        {label}
    </button>

    <button
        class="split-caret"
        bind:this={caret_el}
        {disabled}
        aria-label={t('More actions')}
        aria-haspopup="true"
        aria-expanded={open}
        onclick={open_panel}
    >
        <Icon icon="lucide:chevron-down" size="var(--font-size-sm)" colour="currentColor" />
    </button>

</div>

{#if open}
    <div
        use:portal
        bind:this={panel_el}
        class="split-panel"
        style={panel_style}
        role="menu"
        transition:fade={{ duration: 120 }}
    >
        {#each items as item}
            <button
                class="split-item"
                role="menuitem"
                onclick={(e) => { e.stopPropagation(); item.onclick?.(); close(); }}
            >
                {#if item.icon}
                    <Icon icon={item.icon} size="var(--font-size-md)" colour="currentColor" />
                {/if}
                <span class="split-item-label">{item.label}</span>
            </button>
        {/each}
    </div>
{/if}

<style>

    /* ---- Wrapper ---- */

    .split-btn {
        display:      inline-flex;
        align-items:  stretch;
        /* Its kind's roundness (docs/library/themes.md#controls). */
        --split-radius: calc(var(--radius-md) * var(--split-round, var(--button-roundness)));
        border-radius: var(--split-radius);
        border:       var(--border-width-sm) solid transparent;
        overflow:     visible;
        user-select:  none;
    }

    .split-disabled {
        opacity:        0.5;
        pointer-events: none;
    }

    /* ---- Shared button reset ---- */

    .split-main,
    .split-caret {
        all:         unset;
        box-sizing:  border-box;
        display:     flex;
        align-items: center;
        cursor:      pointer;
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        transition:  background var(--duration-fast) var(--ease-out),
                     filter     var(--duration-fast) var(--ease-out);
    }

    .split-main {
        gap:           var(--space-xs);
        padding:       0 var(--space-md);
        height:        2.5rem;
        border-start-start-radius: var(--split-radius);
        border-start-end-radius: 0;
        border-end-end-radius: 0;
        border-end-start-radius: var(--split-radius);
    }

    .split-caret {
        justify-content: center;
        width:           2.5rem;
        border-start-start-radius: 0;
        border-start-end-radius: var(--split-radius);
        border-end-end-radius: var(--split-radius);
        border-end-start-radius: 0;
    }

    .split-compact .split-main,
    .split-compact .split-caret {
        height:    var(--control-compact-height);
        font-size: var(--control-compact-font-size);
    }

    .split-compact .split-main  { padding: 0 var(--control-compact-padding); }
    .split-compact .split-caret { width: var(--control-compact-height); }

    /* ---- Solid variant ---- */

    /* Each variant is a kind of control, drawn in its colours (docs/library/themes.md#controls),
       as Button's are. */

    .split-solid {
        --split-round: var(--button-primary-roundness);
        border-color: var(--colour-button-primary-outline);
    }

    .split-solid .split-main,
    .split-solid .split-caret {
        background: var(--colour-button-primary-inner);
        color:      var(--colour-button-primary-text);
    }

    .split-solid .split-caret {
        border-inline-start: 1px solid color-mix(in srgb, var(--colour-button-primary-text) 25%, transparent);
    }

    .split-solid .split-main:hover,
    .split-solid .split-caret:hover { background: color-mix(in srgb, var(--colour-button-primary-inner), var(--colour-text-primary) 20%); }
    .split-solid .split-main:active,
    .split-solid .split-caret:active { filter: brightness(0.92); }

    /* ---- Outline variant ---- */

    .split-outline {
        border-color: var(--colour-button-outline);
    }

    .split-outline .split-main,
    .split-outline .split-caret {
        background: var(--colour-button-inner);
        color:      var(--colour-button-text);
    }

    .split-outline .split-caret {
        border-inline-start: 1px solid var(--colour-button-outline);
    }

    .split-outline .split-main:hover,
    .split-outline .split-caret:hover { background: var(--colour-state-hover); }

    /* ---- Ghost variant ---- */

    .split-ghost {
        --split-round: var(--button-tool-roundness);
        border-color: transparent;
    }

    .split-ghost .split-main,
    .split-ghost .split-caret {
        background: var(--colour-button-tool-inner);
        color:      var(--colour-button-tool-text);
    }

    .split-ghost .split-caret {
        border-inline-start: 1px solid var(--colour-border-default);
    }

    .split-ghost .split-main:hover,
    .split-ghost .split-caret:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    /* ---- Dropdown panel ---- */

    .split-panel {
        position:       fixed;
        z-index:        var(--z-popup);
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        min-width:      14rem;
        background:     var(--colour-bg-surface);
        border:         var(--border-width-sm) solid var(--colour-border-default);
        border-radius:  var(--radius-xl);
        box-shadow:     var(--shadow-md);
        padding:        var(--space-2xs);
        outline:        none;
    }

    .split-item {
        all:           unset;
        box-sizing:    border-box;
        display:       flex;
        align-items:   center;
        gap:           var(--space-xs);
        height:        2.5rem;
        padding:       0 var(--space-sm);
        border-radius: var(--radius-lg);
        cursor:        pointer;
        font-family:   var(--font-family-body);
        font-size:     var(--font-size-sm);
        font-weight:   var(--font-weight-normal);
        color:         var(--colour-text-secondary);
        transition:    background var(--duration-fast) var(--ease-out),
                       color      var(--duration-fast) var(--ease-out);
        width:         100%;
    }

    .split-item:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    .split-item-label { flex: 1; }

</style>
