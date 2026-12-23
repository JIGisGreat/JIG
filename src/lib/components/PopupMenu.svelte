<!-- A menu that pops up at a point (a cursor position, say), like Blender's Shift+A menu: an
     optional title and search field, items with a hint on the right, and submenus that fly out
     to the side, nested to any depth. Typing searches every item, submenus included. An item can
     have a right-click menu of its own (`context`). On a phone (`narrowWindow`), a submenu
     replaces its parent in place, with a Back row, and an item's `keys` aren't shown (its `hint` is). The parent
     shows it to open it and removes it on `onclose`. Its items, search and placing are
     `popup-menu.ts`. -->
<script lang="ts" module>

    export type { PopupMenuItem } from './popup-menu.ts';

</script>

<script lang="ts">

    import { onMount } from 'svelte';
    import Icon from './Icon.svelte';
    import PopupMenu from './PopupMenu.svelte';
    import { leavesOf, menuLeft, menuTop, placeBeside, search, type PopupMenuItem } from './popup-menu.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { narrowWindow } from '#lib/state/narrow.svelte.ts';

    interface Props {
        /** Screen position the menu opens at; it's moved to stay on screen. */
        x:                   number;
        y:                   number;
        /** When it doesn't fit below `y`, it opens upward with its bottom here instead (a menu
            button near the bottom of the window, such as in a header flipped to the bottom). */
        above?:              number;
        /** The box it drops from (a data-block selector): as wide as the box, or centred under
            it when the menu needs more room. `x` is then ignored. */
        under?:              { left: number; width: number };
        items:               PopupMenuItem[];
        title?:              string;
        /** A search field that filters every item, submenus included. */
        searchable?:         boolean;
        search_placeholder?: string;
        empty_label?:        string;
        /** Dense rows for editors and toolbars. */
        compact?:            boolean;
        /** What opened it (a menu button): a press there is left to it, which closes the menu
            itself rather than have the click open it again. */
        owner?:              HTMLElement;
        onpick:              (item: PopupMenuItem) => void;
        onclose:             () => void;
    }

    let {
        x,
        y,
        above,
        under,
        items,
        title,
        searchable         = false,
        search_placeholder: given_search_placeholder,
        empty_label: given_empty_label,
        compact            = false,
        owner,
        onpick,
        onclose,
    }: Props = $props();
    const empty_label = $derived(given_empty_label ?? t('No matches'));
    const search_placeholder = $derived(given_search_placeholder ?? t('Search…'));

    let query = $state('');
    // The items can change while it's open (a list read as its menu opens, `MenuButton`), so what
    // it points at and which submenus are open are kept by id (H81).
    let active_id = $state<string | null>(null);
    // The open submenus, outermost first: `open[i]` was opened from an item at depth i.
    interface Sub { id: string; label: string; anchor: DOMRect; }
    let open = $state<Sub[]>([]);
    let search_el: HTMLInputElement | undefined = $state();
    let menu_el: HTMLDivElement | undefined = $state();
    // An item's own right-click menu, over this one.
    let ctx = $state<{ x: number; y: number; title: string; items: PopupMenuItem[] } | null>(null);

    // On a phone a submenu opens in its parent's place: no room beside it, nor a pointer to hover.
    const drill = $derived(narrowWindow());

    // Searching lists every leaf, submenus' too (`popup-menu.ts`).
    const leaves = $derived(leavesOf(items));
    const results = $derived(search(leaves, query));
    const active = $derived(Math.max(0, results.findIndex((i) => i.id === active_id)));
    // Each open submenu with its items as they are now, up to one whose item has gone.
    const subs = $derived.by(() => {
        const out: (Sub & { items: PopupMenuItem[] })[] = [];
        let level = items;
        for (const sub of open) {
            const children = level.find((i) => i.id === sub.id)?.children;
            if (!children?.length) break;
            out.push({ ...sub, items: children });
            level = children;
        }
        return out;
    });

    // Kept on screen once it's measured (`popup-menu.ts`).
    let height = $state(0);
    let width = $state(0);
    const top = $derived(menuTop(y, above, height));
    const left = $derived(menuLeft(x, under, width));
    const style = $derived(`left:${left}px;top:${top}px${under ? `;--pm-under:${under.width}px` : ''}`);

    onMount(() => (searchable ? search_el : menu_el)?.focus());

    function pick(item: PopupMenuItem) {
        if (item.disabled || item.children?.length) return;
        onpick(item);
        onclose();
    }

    function keydown(e: KeyboardEvent) {
        e.stopPropagation(); // keys belong to the menu, not to whatever is behind it
        if (e.key === 'Escape') { e.preventDefault(); onclose(); return; }
        if (!results.length) return;
        if (e.key === 'ArrowDown') { active_id = results[(active + 1) % results.length].id; e.preventDefault(); }
        if (e.key === 'ArrowUp')   { active_id = results[(active - 1 + results.length) % results.length].id; e.preventDefault(); }
        if (e.key === 'Enter')     { e.preventDefault(); pick(results[active]); }
    }
    let pointer_at: string | null = null; // a row is chosen only once the pointer moves from where it was first seen, not under a still one (QA-58)
    const aim = (item: PopupMenuItem, e: PointerEvent) => { const was = pointer_at; pointer_at = `${e.clientX},${e.clientY}`; if (was !== null && was !== pointer_at) active_id = item.id; };

    // Opens the item's submenu at `depth`, closing any deeper ones; a plain item just closes them.
    function hover(depth: number, item: PopupMenuItem, e: Event) {
        if (open[depth]?.id === item.id) return;
        open = item.children?.length
            ? [...open.slice(0, depth), { id: item.id, label: item.label, anchor: (e.currentTarget as HTMLElement).getBoundingClientRect() }]
            : open.slice(0, depth);
    }

    function outside(e: PointerEvent) {
        // While an item's menu is open, a press outside closes only that one (its own handler).
        if (!ctx && menu_el && !clickedIn(e, menu_el, owner)) onclose();
    }

    /** Never the browser's menu in a menu; an item with its own opens that. */
    function contextmenu(item: PopupMenuItem, e: MouseEvent) {
        e.preventDefault();
        e.stopPropagation();
        const items = item.disabled ? [] : item.context?.() ?? [];
        ctx = items.length ? { x: e.clientX, y: e.clientY, title: item.label, items } : null;
    }

</script>

<!-- Heard before anything under the press, which may stop it (a canvas's box select, a pan). -->
<svelte:window onpointerdowncapture={outside} />

{#snippet entry(item: PopupMenuItem, is_active: boolean, depth: number)}
    <button
        type="button"
        role="menuitem"
        class="pm-item"
        class:is-active={is_active}
        disabled={item.disabled}
        data-tooltip={item.description ?? undefined}
        aria-haspopup={item.children?.length ? 'menu' : undefined}
        aria-expanded={item.children?.length ? is_active : undefined}
        onclick={(e) => (item.children?.length ? hover(depth, item, e) : pick(item))}
        oncontextmenu={(e) => contextmenu(item, e)}
    >
        {#if item.swatch}<span class="pm-swatch" style:background={item.swatch}></span>
        {:else if item.icon}<Icon icon={item.icon} size="1em" colour="currentColor" />{/if}
        <div class="pm-label">{item.label}</div>
        {#if item.checked}<Icon icon="lucide:check" size="1em" colour="var(--colour-menu-item-item)" />{/if}
        {#if item.children?.length}
            <Icon icon="lucide:chevron-right" size="1em" colour="var(--colour-text-tertiary)" />
        {:else if item.hint || (item.keys && !drill)}
            <div class="pm-hint">{item.hint ?? item.keys}</div>
        {/if}
    </button>
{/snippet}

{#snippet list(entries: PopupMenuItem[], depth: number)}
    {#each entries as item (item.id)}
        {#if item.separator}<div class="pm-sep" role="separator"></div>{/if}
        {#if item.section}<div class="pm-section" class:pm-section--line={item.section_line} role="presentation">{item.section}</div>{/if}
        <div role="none" onpointerenter={(e) => !drill && hover(depth, item, e)}>
            {@render entry(item, open[depth]?.id === item.id, depth)}
        </div>
    {/each}
{/snippet}

<div
    use:portal
    bind:this={menu_el}
    bind:offsetHeight={height}
    bind:offsetWidth={width}
    class="pm"
    class:is-compact={compact}
    {style}
    role="menu"
    aria-label={title}
    tabindex="-1"
    onkeydown={keydown}
    oncontextmenu={(e) => { e.preventDefault(); e.stopPropagation(); }}
>
    {#if title}<div class="pm-title">{title}</div>{/if}
    {#if searchable}
        <input
            bind:this={search_el}
            bind:value={query}
            class="pm-search"
            placeholder={search_placeholder}
            aria-label={search_placeholder}
            oninput={() => (active_id = null)}
        />
    {/if}

    <div class="pm-list">
    {#if query.trim()}
        {#each results as item, i (item.id)}
            <div role="none" onpointermove={(e) => aim(item, e)}>
                {@render entry(item, i === active, -1)}
            </div>
        {:else}
            <div class="pm-empty">{empty_label}</div>
        {/each}
    {:else if drill && subs.length}
        {@const sub = subs[subs.length - 1]}
        <button type="button" role="menuitem" class="pm-item" onclick={() => (open = open.slice(0, subs.length - 1))}>
            <Icon icon="lucide:chevron-left" size="1em" colour="currentColor" />
            <div class="pm-label">{sub.label}</div>
        </button>
        <div class="pm-sep" role="separator"></div>
        {@render list(sub.items, subs.length)}
    {:else}
        {@render list(items, 0)}
    {/if}
    </div>
    {#if !query.trim() && !drill}
        {#each subs as sub, depth (`${depth}:${sub.id}`)}
            <div class="pm pm-sub" class:is-compact={compact} role="menu" aria-label={sub.label} {@attach (el) => placeBeside(el, sub.anchor)}>
                {@render list(sub.items, depth + 1)}
            </div>
        {/each}
    {/if}
</div>

<!-- Closing it refocuses by the element, not `searchable`: a pick from it may have closed this
     menu too, whose props its owner can no longer give (the window's right-click menu). -->
{#if ctx}
    <PopupMenu
        {compact}
        x={ctx.x}
        y={ctx.y}
        title={ctx.title}
        items={ctx.items}
        onpick={(item) => { onpick(item); onclose(); }}
        onclose={() => { ctx = null; (search_el ?? menu_el)?.focus(); }}
    />
{/if}

<style>

    /* Portaled to <body>: fonts are set here, and only divs are used for text, because the
       base layer styles bare spans and labels. */
    .pm {
        position:       fixed;
        z-index:        var(--z-popup);
        display:        flex;
        flex-direction: column;
        /* As wide as its longest item, within bounds: a long hint mustn't hide the names. */
        width:          max-content;
        /* No narrower than the box it drops from (`under`), nor than its own least. */
        --pm-least:     15rem;
        min-width:      max(var(--pm-least), var(--pm-under, 0px));
        max-width:      min(28rem, calc(100vw - 0.5rem));
        max-height:     70vh;
        padding:        var(--space-2xs);
        background:     var(--colour-menu-inner);
        border:         var(--border-width-sm) solid var(--colour-menu-outline);
        border-radius:  calc(var(--radius-xl) * var(--menu-roundness));
        box-shadow:     var(--shadow-lg);
        font-family:    var(--font-family-body);
        font-size:      var(--font-size-sm);
        line-height:    var(--font-leading-tight);
        color:          var(--colour-menu-text);
        outline:        none;
    }

    .pm-sub { overflow-y: auto; }

    /* The items scroll under the title and search field. */
    .pm-list {
        display:        flex;
        flex-direction: column;
        min-height:     0;
        overflow-y:     auto;
    }

    .pm-section {
        padding:        var(--space-2xs) var(--space-sm) var(--space-3xs);
        font-size:      var(--font-size-2xs);
        font-weight:    var(--font-weight-semibold);
        letter-spacing: 0.02em;
        color:          var(--colour-text-tertiary);
        user-select:    none;
    }
    .pm-section--line { border-bottom: var(--border-width-sm) solid var(--colour-border-default); margin-bottom: var(--space-2xs); }

    .pm-title {
        padding:     var(--space-2xs) var(--space-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
    }

    .pm-search {
        all:           unset;
        box-sizing:    border-box;
        margin:        0 0 var(--space-2xs);
        padding:       var(--space-xs) var(--space-sm);
        border-radius: var(--radius-md);
        background:    var(--colour-bg-base);
        font:          inherit;
    }

    .pm-search:focus-visible { box-shadow: var(--shadow-focus-ring); }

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

    .pm-item:hover:not(:disabled),
    .pm-item.is-active,
    .pm-item:focus-visible {
        background: var(--colour-menu-item-inner-selected);
        color:      var(--colour-menu-item-text-selected);
    }

    .pm-item:disabled { opacity: 0.4; cursor: not-allowed; }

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
    .pm-empty { padding: var(--space-xs) var(--space-sm); color: var(--colour-text-tertiary); }

    /* Compact */

    .pm.is-compact {
        --pm-least:    13rem;
        border-radius: calc(var(--radius-md) * var(--menu-roundness));
        font-size:     var(--control-compact-font-size);
    }

    .is-compact .pm-section { padding: var(--space-2xs) var(--control-compact-padding) 0; }

    .is-compact .pm-search,
    .is-compact .pm-item,
    .is-compact .pm-empty {
        padding:       var(--space-2xs) var(--control-compact-padding);
        border-radius: var(--control-compact-radius);
    }

    .is-compact .pm-item { border-radius: calc(var(--control-compact-radius) * var(--menu-item-roundness)); }

    .is-compact .pm-search { background: var(--control-compact-bg); }
</style>
