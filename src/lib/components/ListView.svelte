<!-- A list with columns, as Blender's File Browser draws one: a heading row that stays at the top
     as the list scrolls, whose headings sort by their columns and whose right-click can choose
     which show, then the rows (ListRow, of ListCells). The first column is the rows' icons, the
     second their names, and `columns` the rest. With `onresize`, the columns after the name have
     draggable edges on their left, since the name takes what's left: drag one to set its column's
     width, double-click it to fit the column to what it holds (`fitWidths` fits them all, from
     the rows drawn). Given `items` and a `row` for each, a long list (`all_below` or more) draws
     only the rows in view and a margin past it, the rest space as tall as they'd be: its rows are
     all one height, the first drawn's, and `reveal(index)` scrolls one into view. The File
     Browser's, the Resource Manager's and the Sites editor's lists. -->
<script lang="ts" module>

    export interface ListColumn {
        key:    string;
        label:  string;
        /** A grid track: `5rem`. */
        width:  string;
        /** Numbers and dates go on the right. */
        align?: 'left' | 'right';
    }

</script>

<script lang="ts" generics="T">

    import { onMount, untrack, type Snippet } from 'svelte';
    import { remPx } from '#lib/utils/rem.ts';
    import { rootChanged } from '#lib/utils/root_changes.svelte.ts';
    import { revealAt, windowOf } from './windowing.ts';
    import ColumnEdge from './ColumnEdge.svelte';
    import { oneTabStop } from '#lib/utils/one_tab_stop.ts';
    import ListRow from './ListRow.svelte';
    import SortHeading from './SortHeading.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The list's accessible name. */
        label:                string;
        /** The columns after the name, in order. */
        columns:              ListColumn[];
        /** Which way a column (`name` or a column's key) sorts the rows, if it does. */
        sorted:               (key: string) => 'asc' | 'desc' | null;
        onsort:               (key: string) => void;
        name_label?:          string;
        /** The name's track: the rest of the row at first, and nothing at least. A list whose
            name matters most gives it a least (`minmax(8rem, 1fr)`) and its columns none, so
            they give way first. */
        name_width?:          string;
        multiselectable?:     boolean;
        /** The scrolling area's padding, which the headings rise into to stay at its top. */
        inset?:               string;
        onhead_contextmenu?:  (e: MouseEvent) => void;
        /** Makes the columns' edges draggable; called with a column's width in pixels when a drag
            ends or its edge is double-clicked. */
        onresize?:            (key: string, width: number) => void;
        /** The rows, drawn by `children`, or by `row` from `items`. */
        children?:            Snippet;
        /** Every row's item, drawn by `row` with its index: only those in view once there are
            `all_below` or more. */
        items?:               T[];
        key?:                 (item: T) => string;
        row?:                 Snippet<[T, number]>;
        all_below?:           number;
        /** How far past each edge of the view to draw, in px. */
        overscan?:            number;
    }

    let {
        label,
        columns,
        sorted,
        onsort,
        name_label: given_name_label,
        name_width      = 'minmax(0, 1fr)',
        multiselectable = false,
        inset           = '0rem',
        onhead_contextmenu,
        onresize,
        children,
        items,
        key,
        row,
        all_below = 60,
        overscan  = 400,
    }: Props = $props();
    const name_label = $derived(given_name_label ?? t('Name'));

    /** The rows Tab stops at, as one stop for the list: those given `tabindex={0}`, coming in on
        the selected one (`utils/one_tab_stop.ts`). */
    const ROWS = '.lr:not(.is-head)[tabindex="0"]';
    const CHOSEN = '.lr.is-selected[tabindex="0"]';

    /** The column being resized and its width so far, shown before it's handed back on release. */
    let resizing = $state<{ key: string; width: number } | null>(null);

    const width_of = (c: ListColumn) => (resizing?.key === c.key ? `${resizing.width}px` : c.width);

    /* The rows are subgrids of the list, so a column resized changes the list's tracks alone, not
       a value every row inherits (dragging an edge over 900 rows was 83 ms a frame). A row's
       padding goes on its first and last cells as extra margin, so the outer tracks take it too. */
    const template = $derived.by(() => {
        const tracks = ['1.25rem', name_width, ...columns.map(width_of)];
        const last = tracks.length - 1;
        return tracks.map((t, i) => (i === 0 || (i === last && last > 1) ? padded(t) : t)).join(' ');
    });

    /** A track with the row's padding added. A `minmax()` takes it on each bound that's a length,
        as `calc()` can't hold a `minmax()` or a `fr` (a Date column's last track made the whole
        template invalid, every cell in one column). */
    function padded(track: string): string {
        const pad = (t: string) => (/fr\b|auto|content/.test(t) ? t : t === '0' ? 'var(--lv-pad)' : `calc(${t} + var(--lv-pad))`);
        const m = /^minmax\((.*)\)$/.exec(track.trim());
        if (!m) return pad(track);
        let depth = 0;
        const at = [...m[1]].findIndex((c) => (c === '(' ? (depth++, false) : c === ')' ? (depth--, false) : c === ',' && depth === 0));
        return at < 0 ? pad(track) : `minmax(${pad(m[1].slice(0, at).trim())}, ${pad(m[1].slice(at + 1).trim())})`;
    }

    let list: HTMLDivElement | undefined = $state();

    // ── Drawing only the rows in view ────────────────────────────────────────

    const count = $derived(items?.length ?? 0);
    const windowed = $derived(!!row && count >= all_below);
    let scroller: HTMLElement | null = null;
    /** The space before the rows drawn, where the first row's top is. */
    let top_space: HTMLDivElement | undefined = $state();
    /** One row's height as drawn, measured from the first drawn; 1.6rem, ListRow's, until then. */
    let pitch = $state(0);
    // Where the view is over the rows, from the first row's top, once it's been looked at.
    let view_top    = $state(0);
    let view_height = $state(0);
    let looked      = $state(false);

    const step  = $derived(pitch || 1.6 * remPx());
    const range = $derived(!windowed ? { start: 0, end: count } : !looked ? { start: 0, end: 0 } : windowOf(view_top, view_height, step, count, overscan));
    const shown = $derived(items && row ? (windowed ? items.slice(range.start, range.end) : items) : []);

    /** Where the scroller's view is over the rows. */
    /* Whether it's windowed, as last drawn, for the scroll and resize listeners: one can come as
       the list goes (a file dialog's closing), when its deriveds are inert and mustn't be read. */
    let windowed_now = false;
    $effect.pre(() => {
        windowed_now = windowed;
    });

    function look() {
        if (!windowed_now || !top_space || !scroller) return;
        const s = scroller.getBoundingClientRect();
        view_top = s.top - top_space.getBoundingClientRect().top;
        view_height = s.height;
        looked = true;
    }

    /** The height of a row drawn, after each draw that could change it. */
    function measure() {
        const first = top_space?.nextElementSibling;
        if (!first || first === top_space?.parentElement?.lastElementChild) return;
        const h = first.getBoundingClientRect().height;
        if (h > 0 && Math.abs(h - pitch) > 0.01) pitch = h;
    }

    // A list grown long enough is looked at before its first draw.
    $effect(() => {
        if (windowed) untrack(look);
    });

    // Measured once rows are drawn, and again when Resolution Scale or the theme changes.
    const drawing = $derived(windowed && shown.length > 0);
    $effect(() => {
        if (!drawing) return;
        rootChanged();
        measure();
    });

    onMount(() => {
        if (!list) return;
        let p = list.parentElement;
        while (p && !/(auto|scroll)/.test(getComputedStyle(p).overflowY)) p = p.parentElement;
        scroller = p ?? (document.scrollingElement as HTMLElement | null);
        if (!scroller) return;
        const target = scroller === document.scrollingElement ? window : scroller;
        target.addEventListener('scroll', look, { passive: true });
        const resized = new ResizeObserver(look);
        resized.observe(scroller);
        queueMicrotask(look);
        return () => {
            target.removeEventListener('scroll', look);
            resized.disconnect();
        };
    });

    /** Scroll the row at `index` into view, below the headings, if it isn't. */
    export function reveal(index: number) {
        if (!list || !scroller || index < 0 || index >= count) return;
        if (!windowed) {
            list.querySelectorAll(':scope > [aria-posinset], :scope > [role="option"]')[index]?.scrollIntoView({ block: 'nearest' });
            return;
        }
        if (!top_space) return;
        const s = scroller.getBoundingClientRect();
        const origin = top_space.getBoundingClientRect().top - s.top + scroller.scrollTop;
        const head = (list.firstElementChild as HTMLElement | null)?.offsetHeight ?? 0;
        const to = revealAt(index, step, scroller.scrollTop, origin, scroller.clientHeight, head);
        if (to !== null) scroller.scrollTop = to;
        look();
    }

    /** What a cell holds, side by side, however much of it shows (a heading's edge aside). */
    function natural(cell: Element, gap: number): number {
        let width = 0;
        let count = 0;
        for (const child of cell.children) {
            if (child.hasAttribute('data-column-edge')) continue;
            width += (child as HTMLElement).scrollWidth;
            count++;
        }
        return width + gap * Math.max(0, count - 1);
    }

    /** The widths, in pixels, that fit each column (all of them unless `keys` are given) to its
        heading and the values drawn. */
    export function fitWidths(keys: string[] = columns.map((c) => c.key)): Record<string, number> {
        const widths: Record<string, number> = {};
        if (!list) return widths;
        const rows = [...list.children];
        const sample = rows.slice(1).find((r) => r.children.length)?.children[1];
        const gap = sample ? parseFloat(getComputedStyle(sample).columnGap) || 0 : 0;
        for (const key of keys) {
            const index = columns.findIndex((c) => c.key === key) + 2;
            if (index < 2) continue;
            let width = 0;
            for (const row of rows) {
                const cell = row.children[index];
                if (cell) width = Math.max(width, natural(cell, gap));
            }
            widths[key] = Math.max(40, Math.ceil(width) + 2);
        }
        return widths;
    }

    function end_resize(key: string, width: number) {
        resizing = null;
        onresize?.(key, width);
    }

</script>

<div
    class="lv"
    role="listbox"
    aria-label={label}
    aria-multiselectable={multiselectable || undefined}
    style:grid-template-columns={template}
    style:--lv-inset={inset}
    bind:this={list}
    {@attach oneTabStop(() => ({ items: ROWS, chosen: CHOSEN }))}
>
    <ListRow head role="presentation" oncontextmenu={onhead_contextmenu}>
        <div></div>
        <div class="lv-head"><SortHeading label={name_label} sorted={sorted('name')} onclick={() => onsort('name')} /></div>
        {#each columns as c (c.key)}
            <div class="lv-head" class:is-right={c.align === 'right'}>
                <SortHeading label={c.label} align={c.align ?? 'left'} sorted={sorted(c.key)} onclick={() => onsort(c.key)} />
                {#if onresize}
                    <ColumnEdge
                        side="left"
                        onmove={(width) => (resizing = { key: c.key, width })}
                        onend={(width) => end_resize(c.key, width)}
                        onfit={() => onresize(c.key, fitWidths([c.key])[c.key])}
                    />
                {/if}
            </div>
        {/each}
    </ListRow>
    {#if row && items}
        <div class="lv-space" role="none" bind:this={top_space} style:height="{windowed ? range.start * step : 0}px"></div>
        {#each shown as item, i (key ? key(item) : item)}
            {@render row(item, range.start + i)}
        {/each}
        <div class="lv-space" role="none" style:height="{windowed ? (count - range.end) * step : 0}px"></div>
    {:else}
        {@render children?.()}
    {/if}
</div>

<style>

    .lv {
        --lv-pad:       var(--space-xs);
        display:        grid;
        align-content:  start;
        column-gap:     var(--space-xs);
        font-size:      var(--font-size-xs);
        /* ListRow's gap, which the edges sit in. */
        --column-edge-gap: var(--space-xs);
    }

    /* The rows not drawn, as tall as they'd be. */
    .lv-space { grid-column: 1 / -1; }

    .lv-head {
        position:  relative;
        min-width: 0;
    }

    /* A heading narrower than its label cuts it short; the edge outside it still shows. */
    .lv-head > :global(button) { overflow: hidden; }

    .is-right { text-align: end; }

</style>
