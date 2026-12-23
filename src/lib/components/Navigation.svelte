<script lang="ts">

    import Icon from './Icon.svelte';
    import { slide } from 'svelte/transition';
    import { cubicOut } from 'svelte/easing';

    export interface NavSubItem {
        label:    string;
        href?:    string;
        active?:  boolean;
        onclick?: () => void;
    }

    export interface NavItemDef {
        label:     string;
        icon?:     string;
        href?:     string;
        disabled?: boolean;
        active?:   boolean;
        onclick?:  () => void;
        children?: NavSubItem[];
    }

    interface Props {
        items: NavItemDef[];
    }

    let { items }: Props = $props();

    let open_idx = $state<number | null>(null);

    function toggle(i: number) {
        open_idx = open_idx === i ? null : i;
    }

    function sub_position(index: number, total: number): 'only' | 'first' | 'middle' | 'last' {
        if (total === 1) return 'only';
        if (index === 0) return 'first';
        if (index === total - 1) return 'last';
        return 'middle';
    }

</script>

<nav class="nav-list">

    {#each items as item, i}

        {#if item.children?.length}
            <div class="nav-group">
                <button
                    class="nav-item nav-trigger"
                    class:open={open_idx === i}
                    class:item-disabled={item.disabled}
                    disabled={item.disabled}
                    aria-expanded={open_idx === i}
                    onclick={() => toggle(i)}
                >
                    {#if item.icon}
                        <Icon icon={item.icon} size="var(--font-size-md)" colour="currentColor" />
                    {/if}
                    <span class="item-label">{item.label}</span>
                    <span class="chevron" class:chevron-open={open_idx === i}>
                        <Icon icon="lucide:chevron-down" size="var(--font-size-sm)" colour="currentColor" />
                    </span>
                </button>

                {#if open_idx === i}
                    <div class="sub-list" transition:slide={{ duration: 180, easing: cubicOut }}>
                        {#each item.children as child, j}
                            {@const pos = sub_position(j, (item.children ?? []).length)}
                            {#if child.href}
                                <a
                                    class="nav-sub-item"
                                    href={child.href}
                                    onclick={child.onclick}
                                >
                                    <div class="sub-indicator">
                                        {#if pos !== 'first' && pos !== 'only'}
                                            <div class="sub-line sub-line-top"></div>
                                        {/if}
                                        <div class="sub-dot" class:sub-dot-active={child.active}></div>
                                        {#if pos !== 'last' && pos !== 'only'}
                                            <div class="sub-line sub-line-bottom"></div>
                                        {/if}
                                    </div>
                                    <span class="sub-label" class:sub-label-active={child.active}>{child.label}</span>
                                </a>
                            {:else}
                                <button
                                    class="nav-sub-item"
                                    onclick={() => child.onclick?.()}
                                >
                                    <div class="sub-indicator">
                                        {#if pos !== 'first' && pos !== 'only'}
                                            <div class="sub-line sub-line-top"></div>
                                        {/if}
                                        <div class="sub-dot" class:sub-dot-active={child.active}></div>
                                        {#if pos !== 'last' && pos !== 'only'}
                                            <div class="sub-line sub-line-bottom"></div>
                                        {/if}
                                    </div>
                                    <span class="sub-label" class:sub-label-active={child.active}>{child.label}</span>
                                </button>
                            {/if}
                        {/each}
                    </div>
                {/if}
            </div>

        {:else if item.href}
            <a
                class="nav-item"
                class:active={item.active}
                class:item-disabled={item.disabled}
                href={item.disabled ? undefined : item.href}
                aria-disabled={item.disabled}
                onclick={item.onclick}
            >
                {#if item.icon}
                    <Icon icon={item.icon} size="var(--font-size-md)" colour="currentColor" />
                {/if}
                <span class="item-label">{item.label}</span>
            </a>

        {:else}
            <button
                class="nav-item"
                class:active={item.active}
                class:item-disabled={item.disabled}
                disabled={item.disabled}
                onclick={item.onclick}
            >
                {#if item.icon}
                    <Icon icon={item.icon} size="var(--font-size-md)" colour="currentColor" />
                {/if}
                <span class="item-label">{item.label}</span>
            </button>
        {/if}

    {/each}

</nav>

<style>

    .nav-list {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        width:          100%;
    }

    /* ---- Shared item styles ---- */

    .nav-item {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        gap:             var(--space-sm);
        width:           100%;
        height:          2.5rem;
        padding:         0 var(--space-sm);
        border-radius:   var(--radius-lg);
        cursor:          pointer;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        font-weight:     var(--font-weight-normal);
        color:           var(--colour-text-secondary);
        text-decoration: none;
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out),
                         font-weight var(--duration-fast) var(--ease-out);
        user-select:     none;
        white-space:     nowrap;
    }

    .nav-item:hover {
        background: var(--colour-state-hover);
        color:      var(--colour-text-primary);
    }

    .nav-item.active {
        background:  linear-gradient(90deg, color-mix(in srgb, var(--colour-accent) 14%, transparent) 0%, transparent 100%);
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

    .nav-item.active:hover {
        background: linear-gradient(90deg, color-mix(in srgb, var(--colour-accent) 20%, transparent) 0%, transparent 100%);
    }

    .nav-trigger.open {
        background:  color-mix(in srgb, var(--colour-accent) 8%, transparent);
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

    .nav-item.item-disabled {
        opacity:        0.45;
        cursor:         not-allowed;
        pointer-events: none;
    }

    .item-label {
        flex: 1;
    }

    /* ---- Chevron ---- */

    .chevron {
        display:    flex;
        align-items: center;
        transition: transform var(--duration-fast) var(--ease-out);
    }

    .chevron-open {
        transform: rotate(180deg);
    }

    /* ---- Sub-list ---- */

    .sub-list {
        display:        flex;
        flex-direction: column;
        overflow:       hidden;
    }

    .nav-sub-item {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        gap:             var(--space-xs);
        width:           100%;
        height:          2.5rem;
        padding:         0 var(--space-sm);
        border-radius:   var(--radius-lg);
        cursor:          pointer;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-xs);
        color:           var(--colour-text-secondary);
        text-decoration: none;
        transition:      background var(--duration-fast) var(--ease-out);
        user-select:     none;
    }

    .nav-sub-item:hover {
        background: var(--colour-state-hover);
    }

    /* ---- Tree indicator ---- */

    .sub-indicator {
        position:        relative;
        flex-shrink:     0;
        width:           1.5rem;
        height:          2.5rem;
        display:         flex;
        align-items:     center;
        justify-content: center;
    }

    .sub-dot {
        position:     absolute;
        width:        6px;
        height:       6px;
        border-radius: var(--radius-circle);
        background:   var(--colour-border-default);
        z-index:      1;
    }

    .sub-dot-active {
        background:  var(--colour-accent);
        box-shadow:  0 0 0 2px var(--colour-border-default);
    }

    .sub-line {
        position:   absolute;
        left:       50%; /* physical: centred */
        transform:  translateX(-50%);
        width:      1px;
        background: var(--colour-border-default);
    }

    .sub-line-top {
        top:    0;
        height: calc(50% - 5px);
    }

    .sub-line-bottom {
        bottom: 0;
        height: calc(50% - 5px);
    }

    .sub-label {
        font-weight: var(--font-weight-normal);
    }

    .sub-label-active {
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-primary);
    }

</style>
