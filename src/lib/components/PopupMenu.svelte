<!-- A menu that pops up at a point (a cursor position, say), like Blender's Shift+A menu: an
     optional title and search field, items with a hint on the right, and submenus that fly out
     to the side, nested to any depth. Typing searches every item, submenus included. An item can
     have a right-click menu of its own (`context`). On a phone (`narrowWindow`), a submenu
     replaces its parent in place, with a Back row, and an item's `keys` aren't shown (its `hint` is). As it
     closes, focus goes back where it was (`focus_return.ts`). The parent
     shows it to open it and removes it on `onclose`. Its items, search and placing are
     `popup-menu.ts`, moving through it by key `menu-keys.ts`. -->
<script lang="ts" module>

    export type { PopupMenuItem } from './popup-menu.ts';

</script>

<script lang="ts">

    import { onMount, tick } from 'svelte';
    import PopupMenu from './PopupMenu.svelte';
    import PopupMenuList from './PopupMenuList.svelte';
    import { itemMenu, leavesOf, menuLeft, menuTop, placeBeside, search, type PopupMenuItem } from './popup-menu.ts';
    import { menuKey, type MenuAt, type MenuStep } from './menu-keys.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { page_rtl } from '#lib/utils/popup_style.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { focusReturn } from '#lib/utils/focus_return.ts';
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
        /** Opened by a key, so its first item is pointed at. */
        keyed?:              boolean;
        /** A menu of a header's row: the arrows that open and close no submenu go to the next
            menu (1) or the one before (-1). */
        onsibling?:          (way: 1 | -1) => void;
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
        keyed              = false,
        onsibling,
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
    // The item the keys point at, outside a search (`menu-keys.ts`); none until a key is pressed.
    let key_at = $state<MenuAt>(null);
    const uid = `pm-${Math.floor(Math.random() * 1e8)}`;
    const idOf = (depth: number, i: number) => `${uid}-${depth}-${i}`;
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
    const levels = $derived([items, ...subs.map((s) => s.items)]);
    // The item pointed at, named to assistive technology while focus stays on the menu or search.
    const desc = $derived.by(() => {
        if (query.trim()) return results.length ? idOf(-1, active) : undefined;
        const i = key_at ? (levels[key_at.depth]?.findIndex((x) => x.id === key_at!.id) ?? -1) : -1;
        return i < 0 ? undefined : idOf(key_at!.depth, i);
    });

    // Kept on screen once it's measured (`popup-menu.ts`).
    let height = $state(0);
    let width = $state(0);
    const top = $derived(menuTop(y, above, height));
    const left = $derived(menuLeft(x, under, width));
    const style = $derived(`left:${left}px;top:${top}px${under ? `;--pm-under:${under.width}px` : ''}`);

    // Focus given back as it closes: at once when it closes itself, before a dialog that was
    // picked notes where it came from, else as it's taken off the page.
    const giveBack = focusReturn(() => owner);

    onMount(() => {
        const el = menu_el!;
        (searchable ? search_el : el)?.focus();
        if (keyed) {
            const first = items.find((i) => !i.disabled);
            if (first) key_at = { depth: 0, id: first.id };
        }
        return () => giveBack(el);
    });

    function dismiss() {
        const el = menu_el;
        onclose();
        if (el) giveBack(el);
    }

    function pick(item: PopupMenuItem) {
        if (item.disabled || item.children?.length) return;
        onpick(item);
        dismiss();
    }

    // What every list of items is given; a list is drawn at `depth` (`PopupMenuList`).
    const shared = {
        uid,
        pointed: (item: PopupMenuItem, _: number, depth: number) => open[depth]?.id === item.id || (key_at?.depth === depth && key_at.id === item.id),
        explained: (item: PopupMenuItem, depth: number) => key_at?.depth === depth && key_at.id === item.id,
        expanded: (item: PopupMenuItem, depth: number) => open[depth]?.id === item.id,
        onpointer: (item: PopupMenuItem, e: PointerEvent, depth: number) => { if (!drill) hover(depth, item, e); },
        onchoose: (item: PopupMenuItem, e: MouseEvent, depth: number) => (item.children?.length ? hover(depth, item, e) : pick(item)),
        oncontext: contextmenu,
    };
    const reveal = () => tick().then(() => desc && document.getElementById(desc)?.scrollIntoView({ block: 'nearest' }));

    function keydown(e: KeyboardEvent) {
        e.stopPropagation(); // keys belong to the menu, not to whatever is behind it
        if (e.key === 'Escape') { e.preventDefault(); dismiss(); return; }
        if (query.trim()) {
            if (!results.length) return;
            if (e.key === 'ArrowDown') active_id = results[(active + 1) % results.length].id;
            else if (e.key === 'ArrowUp') active_id = results[(active - 1 + results.length) % results.length].id;
            // A pick closes the menu, so there's no `reveal`: it would read the items of one gone.
            else if (e.key === 'Enter') { e.preventDefault(); pick(results[active]); return; }
            else return;
            e.preventDefault();
            void reveal();
            return;
        }
        if (e.key === ' ' && e.target === search_el) return; // typed
        const step = menuKey(e.key, levels, subs.map((s) => s.id), key_at, page_rtl());
        if (!step) {
            if (!onsibling || (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight')) return;
            e.preventDefault();
            onsibling((e.key === 'ArrowRight') !== page_rtl() ? 1 : -1);
            return;
        }
        e.preventDefault();
        follow(step);
    }

    /** A key's step: submenus closed or opened beside their item, and the item pointed at or picked. */
    function follow(step: MenuStep) {
        open = open.slice(0, step.keep);
        const item = step.opens ? levels[step.keep].find((i) => i.id === step.opens) : undefined;
        if (item) {
            const el = document.getElementById(idOf(step.keep, levels[step.keep].indexOf(item)));
            open = [...open, { id: item.id, label: item.label, anchor: el?.getBoundingClientRect() ?? new DOMRect() }];
        }
        key_at = step.to;
        if (step.pick) pick(step.pick);
        else void reveal();
    }
    let pointer_at: string | null = null; // a row is chosen only once the pointer moves from where it was first seen, not under a still one (QA-58)
    const aim = (item: PopupMenuItem, e: PointerEvent) => { const was = pointer_at; pointer_at = `${e.clientX},${e.clientY}`; if (was !== null && was !== pointer_at) active_id = item.id; };

    // Opens the item's submenu at `depth`, closing any deeper ones; a plain item just closes them.
    function hover(depth: number, item: PopupMenuItem, e: Event) {
        if (key_at) key_at = { depth, id: item.id }; // the keys go on from where the pointer is
        if (open[depth]?.id === item.id) return;
        open = item.children?.length && !item.disabled
            ? [...open.slice(0, depth), { id: item.id, label: item.label, anchor: (e.currentTarget as HTMLElement).getBoundingClientRect() }]
            : open.slice(0, depth);
    }

    function outside(e: PointerEvent) {
        // While an item's menu is open, a press outside closes only that one (its own handler).
        if (!ctx && menu_el && !clickedIn(e, menu_el, owner)) dismiss();
    }

    function contextmenu(item: PopupMenuItem, e: MouseEvent) { ctx = itemMenu(item, e); }

</script>

<!-- Heard before anything under the press, which may stop it (a canvas's box select, a pan). -->
<svelte:window onpointerdowncapture={outside} />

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
    aria-activedescendant={desc}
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
            aria-activedescendant={desc}
            oninput={() => { active_id = null; key_at = null; }}
        />
    {/if}

    <div class="pm-list">
    {#if query.trim()}
        <PopupMenuList entries={results} depth={-1} {...shared} keys={!drill} pointed={(_, i) => i === active} onpointer={aim} />
        {#if !results.length}<div class="pm-empty">{empty_label}</div>{/if}
    {:else if drill && subs.length}
        {@const sub = subs[subs.length - 1]}
        <PopupMenuList entries={sub.items} depth={subs.length} {...shared} keys={!drill} back={{ label: sub.label, onclick: () => (open = open.slice(0, subs.length - 1)) }} />
    {:else}
        <PopupMenuList entries={items} depth={0} {...shared} keys={!drill} />
    {/if}
    </div>
    {#if !query.trim() && !drill}
        {#each subs as sub, depth (`${depth}:${sub.id}`)}
            <div class="pm pm-sub" class:is-compact={compact} role="menu" aria-label={sub.label} {@attach (el) => placeBeside(el, sub.anchor)}>
                <PopupMenuList entries={sub.items} depth={depth + 1} {...shared} keys={!drill} />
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
        onpick={(item) => { onpick(item); dismiss(); }}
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

    .pm-empty { padding: var(--space-xs) var(--space-sm); color: var(--colour-text-tertiary); }

    /* Compact */

    .pm.is-compact {
        --pm-least:    13rem;
        border-radius: calc(var(--radius-md) * var(--menu-roundness));
        font-size:     var(--control-compact-font-size);
    }

    .is-compact .pm-search,
    .is-compact .pm-empty {
        padding:       var(--space-2xs) var(--control-compact-padding);
        border-radius: var(--control-compact-radius);
    }

    .is-compact .pm-search { background: var(--control-compact-bg); }
</style>
