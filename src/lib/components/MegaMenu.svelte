<!-- A menu too big to cascade, laid out whole (the node editor's Add menu): its title over the
     menu's top-level submenus as tabs down the side (MegaMenuTabs), the chosen one in balanced
     columns of titled groups beside them under a search field (MegaMenuItems), and, given
     `details`, a panel the menu's height for the item pointed at or chosen by key. Up and Down
     move between tabs, Right into the items and Left back. A top-level item without children is a
     tab that acts, clicked or by Enter; shown, its body holds one item doing the same (its
     `item_label`), so it isn't found empty, and the details describe it while it's chosen. Typing
     searches every item, each found named by its path. An item can have a right-click menu of its
     own (`context`), as PopupMenu's, picked through `onpick`. A menu of one submenu (an area's
     Editor Type) has no tabs: its title beside the search, its groups in columns under both, as
     tall as they are, and with `fit` as wide as they are (a short browser); with tabs, `fit`
     makes it as tall as its tallest tab (a browser). `under` drops it from a box, centred. Its
     layout is `mega-menu.ts`; it looks as IconPicker's tabs and PopupMenu's items do. Render it
     to open and remove it on `onclose`. -->
<script lang="ts">

    import { onMount, tick, type Snippet } from 'svelte';
    import MegaMenuItems from './MegaMenuItems.svelte';
    import MegaMenuTabs from './MegaMenuTabs.svelte';
    import PopupMenu from './PopupMenu.svelte';
    import { search, type PopupMenuItem } from './popup-menu.ts';
    import { columnsOf, columnWidth, cutColumns, innerWidth, itemRows, moveFrom, pathLeaves, tabsOf, tallestRows } from './mega-menu.ts';
    import { page_rtl } from '#lib/utils/popup_style.ts';
    import { portal } from '#lib/utils/portal.ts';
    import { clickedIn } from '#lib/utils/clicked_in.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** Screen position it opens at, its centre or (`corner`) its top corner; it's moved to
            stay on screen. */
        x:                   number;
        y:                   number;
        /** Opens with its top corner at the position (under a button) rather than centred on it. */
        corner?:             boolean;
        /** Drops from this box at `y` instead (a data-block selector), centred under it and at
            least as wide. */
        under?:              { left: number; width: number };
        /** A menu of one submenu as wide as its columns need, up to the usual width, rather than
            the usual width (a short browser); one with tabs as tall as its tallest tab needs, up
            to the usual height (a browser). */
        fit?:                boolean;
        items:               PopupMenuItem[];
        title?:              string;
        search_placeholder?: string;
        empty_label?:        string;
        /** The tab shown first, by id, or the first there of several (a browser's Recent, else
            All, as its items come); else the first. `ontab` names each tab shown, never one that acts. */
        tab?:                string | string[];
        /** What opened it (a header's button): a press there is left to it. */
        owner?:              HTMLElement;
        /** The panel for the item pointed at, with its path ("Media › Generate"); null for none. */
        details?:            Snippet<[PopupMenuItem | null, string]>;
        query?:              string; // what's typed in its search, bound by a browser that searches beyond its items
        find?:               (leaves: PopupMenuItem[], query: string) => PopupMenuItem[]; // that browser's results, as given
        ontab?:              (id: string) => void;
        onpick:              (item: PopupMenuItem) => void;
        onclose:             () => void;
    }

    let {
        x,
        y,
        corner = false,
        under,
        fit = false,
        items,
        title,
        search_placeholder: given_search_placeholder,
        empty_label: given_empty_label,
        tab: given_tab,
        owner,
        details,
        query = $bindable(''),
        find = search,
        ontab,
        onpick,
        onclose,
    }: Props = $props();
    const empty_label = $derived(given_empty_label ?? t('No matches'));
    const search_placeholder = $derived(given_search_placeholder ?? t('Search…'));

    // svelte-ignore state_referenced_locally
    let tab_id = $state(typeof given_tab === 'string' ? given_tab : '');
    /** The item chosen while browsing, by its place's key; null while on the tabs. */
    let active_key = $state<string | null>(null);
    /** The search result chosen, by id. */
    let active_id = $state<string | null>(null);
    let root_el: HTMLDivElement | undefined = $state();
    let search_el: HTMLInputElement | undefined = $state();
    let main_el: HTMLDivElement | undefined = $state();
    // An item's own right-click menu, over this one, as PopupMenu's.
    let ctx = $state<{ x: number; y: number; title: string; items: PopupMenuItem[] } | null>(null);
    /** The root's font size, which every rem is. */
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    // Its widths as its styles will make them, until they're measured, so it isn't drawn in one
    // column first and then again in several.
    const guess = Math.min(72 * rem, window.innerWidth - 0.5 * rem);
    let width = $state(guess);
    let main_width = $state(guess - ((guess >= 46 * rem ? 16 : 0) + 11) * rem);
    const most_height = Math.min(40 * rem, window.innerHeight - 0.5 * rem);
    let height = $state(most_height);
    let main_height = $state(0);

    const tabs = $derived(tabsOf(items));
    const preferred = $derived([tab_id, ...(Array.isArray(given_tab) ? given_tab : [])]);
    const current = $derived(preferred.map((id) => tabs.find((t) => t.id === id)).find(Boolean) ?? tabs[0]);
    /** One submenu: no tabs, the keys go straight to its items. */
    const single = $derived(tabs.length === 1 && !tabs[0].action);
    /** Tabs, fitted: as tall as what it holds, its groups split by the most it could show. */
    const sized = $derived(fit && !single);
    // Fitted, it's as wide as its columns, so their count comes from the most it could be.
    // svelte-ignore state_referenced_locally
    const most_main = Math.min(72 * rem, window.innerWidth - 0.5 * rem) - ((details && window.innerWidth >= 46 * rem ? 16 : 0) + 2) * rem;
    // The details panel shows from a width where the columns keep room; under it, a tooltip.
    const wide = $derived(!!details && (fit ? window.innerWidth : width) >= 46 * rem);
    // One submenu's columns from the menu's width, not their view's, which their height resizes.
    const single_main = $derived(root_el ? innerWidth(root_el, width, wide ? 15 * rem : 0) : width - rem);
    const count = $derived(Math.max(1, Math.floor(((fit ? most_main : single ? single_main : main_width) + 0.75 * rem) / (columnWidth(current, rem, 10.5, 14) + 0.75 * rem))));
    // The rows the view shows, by an item's height: a group taller is split between columns, one
    // that fits kept whole. Guessed from the styles until an item is measured.
    let row_px = $state(0);
    // One submenu's menu is as tall as its columns, so none is split to fit it (only to split more).
    const fits = $derived(single ? Infinity : (sized ? most_height - 4.25 * rem : main_height || height - 4.25 * rem) / (row_px || 1.625 * rem));
    // Its tallest tab's height, so showing a shorter one doesn't shrink it; the search and padding added.
    const least = $derived(sized ? Math.min(most_height, tallestRows(tabs, count, fits) * (row_px || 1.625 * rem) + 4.25 * rem) : 0);
    const columns = $derived(current ? columnsOf(current.groups, count, fits) : []);
    // A tab laid out in one column is drawn a column wide, not stretched across the body (a tab
    // that acts, or one of a single group); one submenu's columns fill it as they are.
    const drawn_count = $derived(single || columns.length > 1 ? columns.length : count);
    const rows = $derived(itemRows(columns));
    const placed = $derived(new Map(rows.flat().map((r) => [r.key, r])));

    const results = $derived(query.trim() ? find(pathLeaves(items), query) : []);
    const active = $derived(Math.max(0, results.findIndex((i) => i.id === active_id)));

    // Drawn a page at a time as it's scrolled, as IconGrid is: a domain can hold hundreds of
    // assets, and a search everything. Always as far as the item chosen by key.
    const PAGE = 40;
    let depth = $state(PAGE);
    const reach = $derived(Math.max(depth, (active_key ? placed.get(active_key)?.row ?? 0 : 0) + PAGE / 2));
    const drawn = $derived(cutColumns(columns, reach));
    const listed = $derived(results.slice(0, Math.max(depth, active + PAGE / 2)));
    const more = $derived(query.trim() ? listed.length < results.length : drawn.cut);

    // Watches the end of what's drawn and draws the next page as it nears the view; made again
    // for each page, so one that doesn't fill the view draws the next straight away.
    function next(el: HTMLElement) {
        void depth;
        const io = new IntersectionObserver(([e]) => { if (e?.isIntersecting) depth += PAGE; }, { root: main_el, rootMargin: '0px 0px 200px 0px' });
        io.observe(el);
        return () => io.disconnect();
    }

    const shown = $derived.by((): [PopupMenuItem | null, string] => {
        if (query.trim()) {
            const r = results[active];
            return r ? [r, r.hint ?? ''] : [null, ''];
        }
        if (!active_key && current?.action) return [current.action, ''];
        const r = active_key ? placed.get(active_key) : undefined;
        // A tab that acts and its item are one thing: the item has no place to name.
        return r ? [r.item, [single || current?.action ? '' : current?.label, r.path].filter(Boolean).join(' › ')] : [null, ''];
    });

    // Centred on where it opened, or its corner there under a button; kept inside the window.
    const top = $derived(Math.max(4, Math.min(corner || under ? y : y - height / 2, window.innerHeight - height - 4)));
    const left = $derived.by(() => {
        const w = width;
        const at = under ? under.left + under.width / 2 - w / 2 : !corner ? x - w / 2 : page_rtl() ? x - w : x;
        return Math.max(4, Math.min(at, window.innerWidth - w - 4));
    });

    onMount(() => search_el?.focus());

    $effect(() => {
        void columns;
        const item = main_el?.querySelector<HTMLElement>('.mega-item');
        if (item?.offsetHeight) row_px = item.offsetHeight;
    });

    function show(id: string, clicked = false) {
        if (clicked) search_el?.focus();
        if (tab_id === id && !query) return;
        tab_id = id;
        query = '';
        active_key = null;
        depth = PAGE;
        if (main_el) main_el.scrollTop = 0;
        if (!tabs.find((t) => t.id === id)?.action) ontab?.(id);
    }

    function pick(item: PopupMenuItem | undefined) {
        if (item && !item.disabled) { onpick(item); onclose(); }
    }

    async function reveal() {
        await tick();
        root_el?.querySelector('.mega-item.is-active')?.scrollIntoView({ block: 'nearest' });
    }

    const KEYS: Record<string, 'up' | 'down' | 'left' | 'right'> = { ArrowUp: 'up', ArrowDown: 'down', ArrowLeft: 'left', ArrowRight: 'right' };

    function keydown(e: KeyboardEvent) {
        e.stopPropagation(); // keys belong to the menu, not to whatever is behind it
        if (e.key === 'Escape') { e.preventDefault(); onclose(); return; }
        if (query.trim()) {
            if (!results.length) return;
            if (e.key === 'ArrowDown') active_id = results[(active + 1) % results.length].id;
            else if (e.key === 'ArrowUp') active_id = results[(active - 1 + results.length) % results.length].id;
            else if (e.key === 'Enter') pick(results[active]);
            else return;
            e.preventDefault();
            reveal();
            return;
        }
        const dir = KEYS[e.key];
        if (e.key === 'Enter') {
            e.preventDefault();
            if (active_key) pick(placed.get(active_key)?.item);
            else if (current?.action) pick(current.action);
            else active_key = moveFrom(rows, null, 'down');
        } else if (dir && active_key === null) {
            if (dir === 'left' && !single) return;
            e.preventDefault();
            if (dir === 'right' || single) active_key = moveFrom(rows, null, 'down');
            else if (current) {
                const i = tabs.indexOf(current) + (dir === 'down' ? 1 : -1);
                show(tabs[(i + tabs.length) % tabs.length].id);
            }
        } else if (dir) {
            e.preventDefault();
            const rtl = page_rtl();
            const way = rtl && dir === 'left' ? 'right' : rtl && dir === 'right' ? 'left' : dir;
            active_key = moveFrom(rows, active_key, way);
        } else return;
        reveal();
    }

    function outside(e: PointerEvent) {
        // While an item's menu is open, a press outside closes only that one (its own handler).
        if (!ctx && root_el && !clickedIn(e, root_el, owner)) onclose();
    }

    /** Never the browser's menu in a menu; an item with its own opens that. */
    function contextmenu(item: PopupMenuItem, e: MouseEvent) {
        e.preventDefault();
        e.stopPropagation();
        const items = item.disabled ? [] : item.context?.() ?? [];
        ctx = items.length ? { x: e.clientX, y: e.clientY, title: item.label, items } : null;
    }

</script>

<svelte:window onpointerdowncapture={outside} />

<div
    use:portal
    bind:this={root_el}
    bind:offsetWidth={width}
    bind:offsetHeight={height}
    class="mega win-chrome"
    class:is-wide={wide}
    class:is-single={single}
    class:is-fit={fit && single}
    class:is-sized={sized}
    style:--mega-least="{least}px"
    style:min-width={under ? `${under.width}px` : undefined}
    style:left="{left}px"
    style:top="{top}px"
    role="menu"
    aria-label={title}
    tabindex="-1"
    onkeydown={keydown}
    oncontextmenu={(e) => { e.preventDefault(); e.stopPropagation(); }}
>
    {#if single}
        {#if title}<div class="mega-title">{title}</div>{/if}
    {:else}
        <MegaMenuTabs {title} {tabs} {current} searching={!!query.trim()} keyed={active_key === null} tooltips={!wide} onshow={show} onact={pick} />
    {/if}
    <input
        bind:this={search_el}
        bind:value={query}
        class="mega-search"
        placeholder={search_placeholder}
        aria-label={search_placeholder}
        oninput={() => { active_id = null; depth = PAGE; }}
    />
    <div class="mega-main" bind:this={main_el} bind:clientWidth={main_width} bind:clientHeight={main_height}>
        <MegaMenuItems
            results={query.trim() ? listed : null}
            columns={drawn.columns}
            count={drawn_count}
            fit={fit && single}
            active={query.trim() ? listed[active]?.id ?? null : active_key}
            {empty_label}
            tooltips={!wide}
            fold={single ? 0 : main_height}
            onactive={(key) => (query.trim() ? (active_id = key) : (active_key = key))}
            onpick={pick}
            oncontext={contextmenu}
        />
        {#if more}<div class="mega-more" {@attach next}></div>{/if}
    </div>
    {#if wide && details}
        <div class="mega-details">{@render details(shown[0], shown[1])}</div>
    {/if}
</div>

{#if ctx}
    <PopupMenu
        x={ctx.x}
        y={ctx.y}
        title={ctx.title}
        items={ctx.items}
        onpick={(item) => { onpick(item); onclose(); }}
        onclose={() => { ctx = null; search_el?.focus(); }}
    />
{/if}

<style>

    /* Portaled to <body>: fonts are set here, and only divs are used for text. A menu's panel,
       as PopupMenu's; its tabs as IconPicker's. */
    /* The side and the details the menu's height; the search over the columns between. */
    .mega {
        position:       fixed;
        z-index:        var(--z-popup);
        display:        grid;
        grid-template-columns: minmax(6rem, 9rem) minmax(0, 1fr);
        grid-template-rows:    auto minmax(0, 1fr);
        gap:            var(--space-xs) var(--space-sm);
        width:          min(72rem, calc(100vw - 0.5rem));
        height:         min(40rem, calc(100vh - 0.5rem));
        padding:        var(--space-sm);
        background:     var(--colour-menu-inner);
        border:         var(--border-width-sm) solid var(--colour-menu-outline);
        border-radius:  calc(var(--radius-md) * var(--menu-roundness));
        box-shadow:     var(--shadow-lg);
        font-family:    var(--font-family-body);
        font-size:      var(--control-compact-font-size);
        line-height:    var(--font-leading-tight);
        color:          var(--colour-menu-text);
        outline:        none;
    }

    .mega.is-wide { grid-template-columns: 9rem minmax(0, 1fr) 15rem; }

    /* One submenu: the title before the search, the columns under both, and as tall as they are
       (`fits` follows the view, so nothing is split that it shows whole). Tabs, fitted: as tall
       as the tallest tab (`least`). Either way up to the usual height, the details with room but
       not changing its height as they change. */
    .mega:is(.is-single, .is-sized) { height: auto; max-height: min(40rem, calc(100vh - 0.5rem)); }
    .mega.is-single { grid-template-columns: auto minmax(0, 1fr); }
    .mega.is-single.is-wide { grid-template-columns: auto minmax(0, 1fr) 15rem; min-height: 12rem; }
    .mega.is-sized { min-height: var(--mega-least); }
    .mega.is-wide.is-sized { min-height: max(12rem, var(--mega-least)); }
    .mega:is(.is-single, .is-sized) .mega-details { contain: size; }

    .mega.is-single .mega-main { grid-column: 1 / 3; }

    /* Fitted: as wide as its columns are (MegaMenuItems sizes them to their items). */
    .mega.is-fit { width: auto; max-width: min(72rem, calc(100vw - 0.5rem)); }

    .mega-title {
        grid-column: 1;
        grid-row:    1;
        align-self:  center;
        padding:     0 var(--space-xs);
        font-weight: var(--font-weight-semibold);
        color:       var(--colour-text-secondary);
        white-space: nowrap;
        user-select: none;
    }

    .mega-search {
        all:           unset;
        box-sizing:    border-box;
        grid-column:   2;
        grid-row:      1;
        min-width:     0;
        padding:       var(--space-2xs) var(--control-compact-padding);
        border-radius: var(--control-compact-radius);
        background:    var(--control-compact-bg);
        font:          inherit;
    }

    .mega-search:focus-visible { box-shadow: var(--shadow-focus-ring); }

    .mega-main { grid-column: 2; grid-row: 2; min-width: 0; min-height: 0; overflow-y: auto; }

    .mega-more { height: 1px; }

    .mega-details {
        grid-column: 3; grid-row: 1 / -1; min-width: 0; min-height: 0; overflow-y: auto;
        padding-inline-start: var(--space-sm);
        border-inline-start:  var(--border-width-sm) solid var(--colour-border-default);
    }

</style>
