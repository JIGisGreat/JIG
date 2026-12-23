<script lang="ts">

    import Icon from './Icon.svelte';
    import { fly } from 'svelte/transition';
    import { cubicOut } from 'svelte/easing';

    export interface MenuItemDef {
        label:     string;
        icon?:     string;
        href?:     string;
        onclick?:  () => void;
        disabled?: boolean;
        children?: MenuItemDef[];
    }

    export type MenuEntry =
        | MenuItemDef
        | { type: 'divider' }
        | { type: 'title'; text: string };

    interface Props {
        items: MenuEntry[];
    }

    let { items }: Props = $props();

    let active_sub = $state<MenuItemDef | null>(null);

    function is_item(e: MenuEntry): e is MenuItemDef {
        return !('type' in e);
    }

    function handle_item(item: MenuItemDef) {
        if (item.disabled) return;
        if (item.children?.length) { active_sub = item; return; }
        item.onclick?.();
    }

</script>

<div class="menu">

    {#if !active_sub}
        <div class="panel" transition:fly={{ x: -16, duration: 200, easing: cubicOut }}>
            {#each items as entry}
                {#if 'type' in entry && entry.type === 'divider'}
                    <div class="divider" role="separator"></div>

                {:else if 'type' in entry && entry.type === 'title'}
                    <p class="section-title">{entry.text}</p>

                {:else if is_item(entry)}
                    {#if entry.href}
                        <a
                            class="item"
                            class:item-disabled={entry.disabled}
                            href={entry.disabled ? undefined : entry.href}
                            aria-disabled={entry.disabled}
                        >
                            {#if entry.icon}
                                <Icon icon={entry.icon} size="var(--font-size-md)" colour="currentColor" />
                            {/if}
                            <span class="item-label">{entry.label}</span>
                        </a>
                    {:else}
                        <button
                            class="item"
                            class:item-disabled={entry.disabled}
                            disabled={entry.disabled}
                            onclick={() => handle_item(entry)}
                        >
                            {#if entry.icon}
                                <Icon icon={entry.icon} size="var(--font-size-md)" colour="currentColor" />
                            {/if}
                            <span class="item-label">{entry.label}</span>
                            {#if entry.children?.length}
                                <Icon icon="lucide:chevron-right" size="var(--font-size-sm)" colour="var(--colour-text-secondary)" />
                            {/if}
                        </button>
                    {/if}
                {/if}
            {/each}
        </div>
    {/if}

    {#if active_sub}
        <div class="panel" transition:fly={{ x: 16, duration: 200, easing: cubicOut }}>
            <button class="back-btn" onclick={() => active_sub = null}>
                <Icon icon="lucide:arrow-left" size="var(--font-size-md)" colour="currentColor" />
                <span>{active_sub.label}</span>
            </button>
            <div class="divider" role="separator"></div>
            {#each active_sub.children ?? [] as child}
                {#if child.href}
                    <a
                        class="item"
                        class:item-disabled={child.disabled}
                        href={child.disabled ? undefined : child.href}
                        aria-disabled={child.disabled}
                    >
                        {#if child.icon}
                            <Icon icon={child.icon} size="var(--font-size-md)" colour="currentColor" />
                        {/if}
                        <span class="item-label">{child.label}</span>
                    </a>
                {:else}
                    <button
                        class="item"
                        class:item-disabled={child.disabled}
                        disabled={child.disabled}
                        onclick={() => { child.onclick?.(); active_sub = null; }}
                    >
                        {#if child.icon}
                            <Icon icon={child.icon} size="var(--font-size-md)" colour="currentColor" />
                        {/if}
                        <span class="item-label">{child.label}</span>
                    </button>
                {/if}
            {/each}
        </div>
    {/if}

</div>

<style>

    .menu {
        display:    grid;
        width:      100%;
        overflow:   hidden;
    }

    .panel {
        grid-row:    1;
        grid-column: 1;
        display:     flex;
        flex-direction: column;
        width:       100%;
    }

    /* ---- Section title ---- */

    .section-title {
        margin:         0;
        padding:        var(--space-xs) var(--space-md) var(--space-2xs);
        font-size:      var(--font-size-2xs);
        font-weight:    var(--font-weight-bold);
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color:          var(--colour-text-secondary);
    }

    /* ---- Divider ---- */

    .divider {
        width:      100%;
        height:     1px;
        background: var(--colour-border-default);
        margin:     var(--space-xs) 0;
        flex-shrink: 0;
    }

    /* ---- Item (shared by <a> and <button>) ---- */

    .item {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        gap:             var(--space-sm);
        width:           100%;
        height:          2.5rem;
        padding:         0 var(--space-md);
        border-radius:   calc(var(--radius-lg) * var(--menu-item-roundness));
        background:      var(--colour-menu-item-inner);
        cursor:          pointer;
        font-family:     var(--font-family-body);
        font-size:       var(--font-size-sm);
        font-weight:     var(--font-weight-normal);
        color:           var(--colour-menu-item-text);
        text-decoration: none;
        transition:      background var(--duration-fast) var(--ease-out),
                         color      var(--duration-fast) var(--ease-out);
        user-select:     none;
        white-space:     nowrap;
    }

    .item:hover {
        background: var(--colour-menu-item-inner-selected);
        color:      var(--colour-menu-item-text-selected);
    }

    .item.item-disabled {
        opacity:        0.4;
        cursor:         not-allowed;
        pointer-events: none;
    }

    .item-label {
        flex: 1;
    }

    /* ---- Back button ---- */

    .back-btn {
        all:         unset;
        box-sizing:  border-box;
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        width:       100%;
        padding:     var(--space-sm) var(--space-md);
        cursor:      pointer;
        font-family: var(--font-family-body);
        font-size:   var(--font-size-sm);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        transition:  color var(--duration-fast) var(--ease-out);
    }

    .back-btn:hover {
        color: var(--colour-text-primary);
    }

</style>
