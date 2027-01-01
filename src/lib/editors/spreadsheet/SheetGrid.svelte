<!-- The Spreadsheet editor's body (docs/editors/spreadsheet.md#layout): the sheet's cells in a grid,
     drawing only those in view, with column letters above and row numbers beside, as LibreOffice
     Calc draws them. Rows are as tall and columns as wide as the file has them, in its pixels at
     Resolution Scale 1 (`sheet-lines.ts`), and cells in its styles (`sheet-looks.ts`). The grid
     runs left to right whatever the language, as a sheet's columns do. A click selects a cell, a drag or a Shift+click cells from it, a heading's click
     its row or column; the editor's keys move it, and the view follows it. A double-click edits the
     cell (`CellInput.svelte`), and a right-click offers the cells', the rows' or the columns'
     changes (`sheet-menus.ts`). -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { rootChanged } from '#lib/utils/root_changes.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import CellInput from './CellInput.svelte';
    import FilterButtons from './FilterButtons.svelte';
    import { changes } from './sheet-edits.ts';
    import { cellItems, editCell, lineItems } from './sheet-menus.ts';
    import { columnName, MOST_ROWS } from './cells.ts';
    import { columnAt, columnLines, RowLines } from './sheet-lines.ts';
    import { lookStyle } from './sheet-looks.ts';
    import { alignment, shown } from './sheets.svelte.ts';
    import type { SheetView } from './sheet-view.svelte.ts';

    interface Props {
        view:     SheetView;
        /** Show each formula as written in place of its value (View › Formulas). */
        formulas: boolean;
    }

    let { view, formulas }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = view.space;

    let scroller = $state<HTMLDivElement>();
    let top = $state(0);
    let left = $state(0);
    let width = $state(0);
    let height = $state(0);

    /** A rem, in pixels: Resolution Scale. */
    const rem = $derived.by(() => {
        rootChanged();
        return parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    });
    const head_h = $derived(Math.round(rem * 1.25));
    const scale = $derived(rem / 16);
    const meta = $derived(view.meta);
    const lines = $derived(new RowLines(meta?.height ?? 20, meta?.heights ?? [], scale));

    /** Rows drawn: those in use and a screen past them, or to the selected cell. */
    const n_rows = $derived(Math.min(MOST_ROWS, Math.max((meta?.rows ?? 0) + 100, space.cell[0] + 50, Math.ceil(height / lines.height) + 1)));

    /* A million rows are taller than the tallest element a browser lays out (Firefox's, about
       17.9 million pixels), so past `MOST_SPACE` the scroll area stands for the sheet scaled:
       the sheet's `y` is the scroll area's times `stretch`, and what's drawn is placed `shift`
       above where it is on the sheet, so it's where it should be in view. */
    const MOST_SPACE = 10_000_000;
    const sheet_h = $derived(lines.y(n_rows));
    const space_h = $derived(Math.min(sheet_h, MOST_SPACE));
    const stretch = $derived(sheet_h > space_h && space_h > height ? (sheet_h - height) / (space_h - height) : 1);
    /** The top of the view on the sheet. */
    const sheet_top = $derived(top * stretch);
    const shift = $derived(sheet_top - top);
    /** Where row `r` is drawn: kept inside the scroll area, as one past it would make it taller;
        a row out of view stays out of it. */
    const y_of = (r: number) => Math.min(Math.max(lines.y(r) - shift, -lines.h(r)), space_h);

    const columns = $derived(meta ? columnLines(meta.width, meta.widths, scale, Math.max(meta.columns + 10, space.cell[1] + 10), width) : { lefts: new Float64Array(1), n: 0 });
    const column_at = (x: number) => columnAt(columns, x);

    const r0 = $derived(lines.at(sheet_top));
    const r1 = $derived(Math.min(n_rows, lines.at(sheet_top + height) + 2));
    const c0 = $derived(columns.n ? column_at(left) : 0);
    const c1 = $derived(columns.n ? Math.min(columns.n, column_at(left + width) + 1) : 0);
    const rows_shown = $derived(Array.from({ length: Math.max(r1 - r0, 0) }, (_, i) => r0 + i).filter((r) => lines.h(r) > 0));
    const columns_shown = $derived(Array.from({ length: Math.max(c1 - c0, 0) }, (_, i) => c0 + i).filter((c) => columns.lefts[c + 1] > columns.lefts[c]));

    // The tiles in view, and a screen's worth past them down, which the next scroll comes to.
    $effect(() => {
        const [a, b, c, d] = [r0, r1 + (r1 - r0), c0, c1];
        untrack(() => view.need(a, b, c, d));
    });

    $effect(() => {
        view.page = Math.max(Math.floor(height / lines.height) - 1, 1);
    });

    /** Bring the selected cell into view, when it's out of it. */
    $effect(() => {
        const [r, c] = space.cell;
        const { lefts, n } = columns;
        untrack(() => {
            if (!scroller || !n) return;
            const y = lines.y(r);
            const h = lines.h(r);
            const at = scroller.scrollTop * stretch;
            if (y < at) scroller.scrollTop = Math.floor(y / stretch);
            else if (y + h > at + scroller.clientHeight) scroller.scrollTop = Math.ceil((y + h - scroller.clientHeight) / stretch);
            const x0 = lefts[c];
            const x1 = lefts[Math.min(c + 1, n)];
            if (x0 < scroller.scrollLeft) scroller.scrollLeft = x0;
            else if (x1 > scroller.scrollLeft + scroller.clientWidth) scroller.scrollLeft = Math.min(x0, x1 - scroller.clientWidth);
        });
    });

    function scrolled() {
        if (!scroller) return;
        top = scroller.scrollTop;
        left = scroller.scrollLeft;
    }

    /** The cell under the pointer, or null off the cells (the scroll bars, past the last column). */
    function cell_under(e: MouseEvent, clamp = false): [number, number] | null {
        if (!scroller || !columns.n) return null;
        const box = scroller.getBoundingClientRect();
        const x = e.clientX - box.left + scroller.scrollLeft;
        const y = e.clientY - box.top + scroller.scrollTop * stretch;
        if (!clamp && (e.clientX - box.left >= scroller.clientWidth || e.clientY - box.top >= scroller.clientHeight)) return null;
        if (!clamp && x >= columns.lefts[columns.n]) return null;
        return [lines.at(y), column_at(Math.max(x, 0))];
    }

    let dragging = false;

    function pick(e: PointerEvent) {
        if (e.button !== 0) return;
        const at = cell_under(e);
        if (!at) return;
        view.go(at[0], at[1], e.shiftKey);
        dragging = true;
        scroller?.setPointerCapture(e.pointerId);
    }

    function drag(e: PointerEvent) {
        if (!dragging) return;
        const at = cell_under(e, true);
        const [r, c] = space.cell;
        if (at && (at[0] !== r || at[1] !== c)) view.go(at[0], at[1], true);
    }

    function inside(r: number, c: number): boolean {
        const s = view.selection;
        return r >= s.top && r <= s.bottom && c >= s.left && c <= s.right;
    }

    function cell_menu(e: MouseEvent) {
        const at = cell_under(e);
        if (!at) return;
        e.preventDefault();
        if (!inside(...at)) view.go(...at);
        openContextMenu(e.clientX, e.clientY, cellItems(view));
    }

    function edit(e: MouseEvent) {
        if (cell_under(e) && changes(space.path)) editCell(view);
    }

    /** A heading's row or column under the pointer. */
    function heading_at(of: 'row' | 'column', e: MouseEvent): number {
        const box = (e.currentTarget as HTMLElement).getBoundingClientRect();
        return of === 'row' ? lines.at(e.clientY - box.top + sheet_top) : column_at(Math.max(e.clientX - box.left + left, 0));
    }

    function head_pick(of: 'row' | 'column', e: PointerEvent) {
        if (e.button === 0 && columns.n) view.heading(of, heading_at(of, e), e.shiftKey);
    }

    function head_menu(of: 'row' | 'column', e: MouseEvent) {
        if (!columns.n) return;
        e.preventDefault();
        const n = heading_at(of, e);
        const s = view.selection;
        const kept = s.lines === of || s.lines === 'all';
        if (!kept || (of === 'row' ? n < s.top || n > s.bottom : n < s.left || n > s.right)) view.heading(of, n);
        openContextMenu(e.clientX, e.clientY, lineItems(view, of));
    }

    /** The selection as drawn: within the rows and columns drawn, null for one cell. */
    const marked = $derived.by(() => {
        const s = view.selection;
        if (!columns.n || (s.top === s.bottom && s.left === s.right)) return null;
        const right = Math.min(s.right, columns.n - 1);
        const y = y_of(s.top);
        const h = y_of(Math.min(s.bottom, n_rows - 1) + 1) - y;
        return { x: columns.lefts[s.left], y, w: columns.lefts[right + 1] - columns.lefts[s.left], h, s };
    });

    const cell = $derived(space.cell);
    const editing = $derived(view.editing);

    /** A cell's value, drawn again as tiles come. */
    const value_at = (r: number, c: number) => (void view.drawn, view.value(r, c));
    const formula_at = (r: number, c: number) => (void view.drawn, view.formula(r, c));
    const look_at = (r: number, c: number) => (void view.drawn, view.look(r, c));
    const formatted_at = (r: number, c: number) => (void view.drawn, view.formatted(r, c));

</script>

<div class="sg" dir="ltr" style:--sg-row="{head_h}px">
    <div class="sg-corner" aria-hidden="true"></div>
    <div class="sg-heads sg-heads-columns" aria-hidden="true" onpointerdown={(e) => head_pick('column', e)} oncontextmenu={(e) => head_menu('column', e)}>
        <div class="sg-strip" style:transform="translateX({-left}px)" style:width="{columns.lefts[columns.n]}px">
            {#each columns_shown as c (c)}
                <div class="sg-head" class:is-on={c === cell[1] || (marked && c >= marked.s.left && c <= marked.s.right)} style:inset-inline-start="{columns.lefts[c]}px" style:width="{columns.lefts[c + 1] - columns.lefts[c]}px">{columnName(c)}</div>
            {/each}
        </div>
    </div>
    <div class="sg-heads sg-heads-rows" aria-hidden="true" onpointerdown={(e) => head_pick('row', e)} oncontextmenu={(e) => head_menu('row', e)}>
        <div class="sg-strip" style:transform="translateY({-top}px)">
            {#each rows_shown as r (r)}
                <div class="sg-head sg-row-head" class:is-on={r === cell[0] || (marked && r >= marked.s.top && r <= marked.s.bottom)} style:inset-block-start="{y_of(r)}px" style:height="{lines.h(r)}px">{r + 1}</div>
            {/each}
        </div>
    </div>
    <div
        class="sg-scroll"
        role="grid"
        tabindex="-1"
        aria-label={t('Cells')}
        aria-rowcount={n_rows}
        aria-colcount={columns.n}
        bind:this={scroller}
        bind:clientWidth={width}
        bind:clientHeight={height}
        onscroll={scrolled}
        onpointerdown={pick}
        onpointermove={drag}
        onpointerup={() => (dragging = false)}
        onpointercancel={() => (dragging = false)}
        ondblclick={edit}
        oncontextmenu={cell_menu}
    >
        <div class="sg-space" style:width="{columns.lefts[columns.n]}px" style:height="{space_h}px">
            {#each rows_shown as r (r)}
                <div class="sg-row" role="row" aria-rowindex={r + 1} style:inset-block-start="{y_of(r)}px" style:--sg-h="{lines.h(r)}px">
                    {#each columns_shown as c (c)}
                        {@const v = value_at(r, c)}
                        {@const f = formulas ? formula_at(r, c) : undefined}
                        {@const look = look_at(r, c)}
                        {@const as = f ? undefined : formatted_at(r, c)}
                        <div
                            class="sg-cell"
                            role="gridcell"
                            aria-colindex={c + 1}
                            style={lookStyle(look)}
                            style:inset-inline-start="{columns.lefts[c]}px"
                            style:width="{columns.lefts[c + 1] - columns.lefts[c]}px"
                            style:text-align={look?.align ?? (f ? 'start' : alignment(v))}
                            style:color={as?.colour ?? look?.colour}
                            translate="no"
                        >{f ?? as?.text ?? shown(v)}</div>
                    {/each}
                </div>
            {/each}
            <FilterButtons {view} shown={columns_shown} lefts={columns.lefts} y={meta?.filter ? y_of(meta.filter.top) : 0} h={meta?.filter ? lines.h(meta.filter.top) : 0} />
            {#if marked}
                <div class="sg-marked" style:inset-inline-start="{marked.x}px" style:inset-block-start="{marked.y}px" style:width="{marked.w}px" style:height="{marked.h}px"></div>
            {/if}
            {#if columns.n}
                <div
                    class="sg-cursor"
                    style:inset-inline-start="{columns.lefts[cell[1]]}px"
                    style:inset-block-start="{y_of(cell[0])}px"
                    style:height="{lines.h(cell[0])}px"
                    style:width="{columns.lefts[cell[1] + 1] - columns.lefts[cell[1]]}px"
                ></div>
                {#if editing && editing.c < columns.n}
                    <CellInput {view} x={columns.lefts[editing.c]} y={y_of(editing.r)} width={columns.lefts[editing.c + 1] - columns.lefts[editing.c]} />
                {/if}
            {/if}
        </div>
    </div>
</div>

<style>

    .sg {
        --sg-head-width: 3.5rem;
        --sg-line:       var(--colour-border-default);

        position:              relative;
        display:               grid;
        grid-template-columns: var(--sg-head-width) 1fr;
        grid-template-rows:    var(--sg-row) 1fr;
        flex:                  1;
        min-width:             0;
        min-height:            0;
        font-size:             var(--font-size-xs);
        user-select:           none;
    }

    .sg-corner,
    .sg-heads {
        position:   relative;
        overflow:   hidden;
        background: var(--colour-bg-subtle);
        color:      var(--colour-text-secondary);
    }

    .sg-corner {
        border-inline-end: var(--border-width-sm) solid var(--sg-line);
        border-block-end:  var(--border-width-sm) solid var(--sg-line);
    }

    .sg-heads-columns { border-block-end: var(--border-width-sm) solid var(--sg-line); }
    .sg-heads-rows    { border-inline-end: var(--border-width-sm) solid var(--sg-line); }

    .sg-strip {
        position:   absolute;
        inset:      0;
        will-change: transform;
    }

    .sg-head {
        position:          absolute;
        inset-block-start: 0;
        height:            var(--sg-row);
        display:           flex;
        align-items:       center;
        justify-content:   center;
        overflow:          hidden;
        border-inline-end: var(--border-width-sm) solid var(--sg-line);
        line-height:       1;
    }

    .sg-row-head {
        inset-inline: 0;
        width:        auto;
        border-inline-end: none;
        border-block-end:  var(--border-width-sm) solid var(--sg-line);
    }

    .sg-head.is-on {
        background: var(--colour-accent-subtle);
        color:      var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

    .sg-scroll {
        position: relative;
        overflow: auto;
        outline:  none;
    }

    .sg-space { position: relative; }

    .sg-row {
        position:     absolute;
        inset-inline: 0;
        height:       var(--sg-h);
    }

    /* At the bottom, as a spreadsheet's are, unless the cell's style says otherwise. */
    .sg-cell {
        position:          absolute;
        inset-block-start: 0;
        display:           flex;
        flex-direction:    column;
        justify-content:   flex-end;
        height:            var(--sg-h);
        padding-inline:    var(--space-3xs);
        padding-block:     0 0.125rem;
        overflow:          hidden;
        white-space:       pre;
        line-height:       1.25;
        color:             var(--colour-text-primary);
        border-inline-end: var(--border-width-sm) solid var(--sg-line);
        border-block-end:  var(--border-width-sm) solid var(--sg-line);
        box-sizing:        border-box;
    }

    .sg-marked {
        position:       absolute;
        background:     color-mix(in srgb, var(--colour-accent) 15%, transparent);
        outline:        var(--border-width-sm) solid var(--colour-accent);
        pointer-events: none;
    }

    .sg-cursor {
        position:       absolute;
        box-sizing:     border-box;
        border:         var(--border-width-md) solid var(--colour-accent);
        pointer-events: none;
    }

</style>
