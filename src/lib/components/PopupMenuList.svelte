<!-- One list of a `PopupMenu`'s items: the menu's own, a submenu's or what a search found, with
     their separators and section labels (not while searching), and a Back row above a submenu
     opened in its parent's place on a phone. One is drawn per list, never per item; each item's
     id is `{uid}-{depth}-{index}`, which the menu names as the one the keys point at. -->
<script lang="ts">

    import Icon from './Icon.svelte';
    import type { PopupMenuItem } from './popup-menu.ts';

    interface Props {
        entries:   PopupMenuItem[];
        /** Its depth, 0 for the menu's own items; -1 for what a search found. */
        depth:     number;
        uid:       string;
        /** Drawn pointed at (by the pointer on a submenu's item, or by the keys). */
        pointed:   (item: PopupMenuItem, i: number, depth: number) => boolean;
        /** Says why it's disabled under it, for the keys: a pointer has its tooltip. */
        explained: (item: PopupMenuItem, depth: number) => boolean;
        /** Its submenu is open. */
        expanded:  (item: PopupMenuItem, depth: number) => boolean;
        /** Shows an item's keys (not on a phone). */
        keys:      boolean;
        /** The Back row, above a submenu shown in its parent's place. */
        back?:     { label: string; onclick: () => void };
        /** The pointer came onto an item: entered it, or moved over it while searching. */
        onpointer: (item: PopupMenuItem, e: PointerEvent, depth: number) => void;
        onchoose:  (item: PopupMenuItem, e: MouseEvent, depth: number) => void;
        oncontext: (item: PopupMenuItem, e: MouseEvent) => void;
    }

    let { entries, depth, uid, pointed, explained, expanded, keys, back, onpointer, onchoose, oncontext }: Props = $props();

    const searching = $derived(depth < 0);

</script>

{#if back}
    <button type="button" role="menuitem" class="pm-item" onclick={back.onclick}>
        <Icon icon="lucide:chevron-left" size="1em" colour="currentColor" />
        <div class="pm-label">{back.label}</div>
    </button>
    <div class="pm-sep" role="separator"></div>
{/if}
{#each entries as item, i (item.id)}
    {#if !searching && item.separator}<div class="pm-sep" role="separator"></div>{/if}
    {#if !searching && item.section}<div class="pm-section" class:pm-section--line={item.section_line} role="presentation">{item.section}</div>{/if}
    <div role="none" onpointerenter={(e) => !searching && onpointer(item, e, depth)} onpointermove={(e) => searching && onpointer(item, e, depth)}>
        <button
            type="button"
            role="menuitem"
            id="{uid}-{depth}-{i}"
            class="pm-item"
            class:is-active={pointed(item, i, depth)}
            aria-disabled={item.disabled || undefined}
            aria-describedby={item.disabled && item.description ? `${uid}-${depth}-${i}-why` : undefined}
            data-tooltip={item.description ?? undefined}
            aria-haspopup={item.children?.length ? 'menu' : undefined}
            aria-expanded={item.children?.length ? expanded(item, depth) : undefined}
            onclick={(e) => onchoose(item, e, depth)}
            oncontextmenu={(e) => oncontext(item, e)}
        >
            {#if item.swatch}<span class="pm-swatch" style:background={item.swatch}></span>
            {:else if item.icon}<Icon icon={item.icon} size="1em" colour="currentColor" />{/if}
            <div class="pm-label">{item.label}</div>
            {#if item.checked}<Icon icon="lucide:check" size="1em" colour="var(--colour-menu-item-item)" />{/if}
            {#if item.children?.length}
                <Icon icon="lucide:chevron-right" size="1em" colour="var(--colour-text-tertiary)" />
            {:else if item.hint || (item.keys && keys)}
                <div class="pm-hint">{item.hint ?? item.keys}</div>
            {/if}
        </button>
        {#if item.disabled && item.description}
            <div id="{uid}-{depth}-{i}-why" class="pm-why" hidden={!explained(item, depth)}>{item.description}</div>
        {/if}
    </div>
{/each}

<style>

    /* Portaled to <body> with the menu: only divs are used for text, because the base layer
       styles bare spans and labels. Compact is the menu's class. */
    .pm-section {
        padding:        var(--space-2xs) var(--space-sm) var(--space-3xs);
        font-size:      var(--font-size-2xs);
        font-weight:    var(--font-weight-semibold);
        letter-spacing: 0.02em;
        color:          var(--colour-text-tertiary);
        user-select:    none;
    }
    .pm-section--line { border-bottom: var(--border-width-sm) solid var(--colour-border-default); margin-bottom: var(--space-2xs); }

    .pm-item {
        all:             unset;
        box-sizing:      border-box;
        display:         flex;
        align-items:     center;
        gap:             var(--space-xs);
        width:           100%;
        padding:         var(--space-xs) var(--space-sm);
        border-radius:   calc(var(--radius-lg) * var(--menu-item-roundness));
        background:      var(--colour-menu-item-inner);
        color:           var(--colour-menu-item-text);
        cursor:          pointer;
    }

    .pm-item:hover:not([aria-disabled='true']),
    .pm-item.is-active,
    .pm-item:focus-visible {
        background: var(--colour-menu-item-inner-selected);
        color:      var(--colour-menu-item-text-selected);
    }

    .pm-item[aria-disabled='true'] { opacity: 0.4; cursor: not-allowed; }

    /* Wraps to the menu's width rather than widening it. */
    .pm-why {
        width:     0;
        min-width: 100%;
        box-sizing: border-box;
        padding:   0 var(--space-sm) var(--space-3xs);
        font-size: var(--font-size-2xs);
        color:     var(--colour-text-secondary);
    }

    .pm-swatch {
        flex:          none;
        inline-size:   1em;
        block-size:    1em;
        border-radius: var(--radius-circle);
        border:        var(--border-width-sm) solid var(--colour-border-default);
    }

    .pm-label {
        flex:          1;
        min-width:     0;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .pm-sep {
        height:     var(--border-width-sm);
        margin:     var(--space-2xs) 0;
        background: var(--colour-border-default);
        flex-shrink: 0;
    }

    /* Past the widest a menu gets, the hint gives way before the label does. */
    .pm-hint {
        min-width:     0;
        max-width:     50%;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
        color:         var(--colour-text-tertiary);
    }

    :global(.pm.is-compact) .pm-section { padding: var(--space-2xs) var(--control-compact-padding) 0; }

    :global(.pm.is-compact) .pm-item {
        padding:       var(--space-2xs) var(--control-compact-padding);
        border-radius: calc(var(--control-compact-radius) * var(--menu-item-roundness));
    }

</style>
