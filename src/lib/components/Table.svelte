<script lang="ts" module>

    export interface TableColumn {
        key:      string;
        label:    string;
        /** A CSS width. In a table that resizes, a column with one is that wide whatever it holds,
            its values cut short. */
        width?:   string;
        align?:   'left' | 'center' | 'right';
        format?:  (value: unknown, row: Record<string, unknown>) => string;
    }

</script>

<script lang="ts">

    import type { Snippet } from 'svelte';
    import ColumnEdge from './ColumnEdge.svelte';
    import SortHeading from './SortHeading.svelte';

    type Row = Record<string, unknown>;

    interface Props {
        columns:      TableColumn[];
        rows:         Row[];
        hoverable?:   boolean;
        /** Dense rows for editors and panels. */
        compact?:     boolean;
        /** The field that identifies a row, for keyed rows and `selected`. */
        row_key?:     string;
        /** The selected row's key. */
        selected?:    string | null;
        /** Other rows selected with it, when several are
         * (docs/editors/window/area-header.md#selecting-many). */
        marked?:      ReadonlySet<string>;
        /** Draws a cell instead of its text (controls, icons). */
        cell?:        Snippet<[TableColumn, Row]>;
        onrow_click?: (row: Row, e: MouseEvent) => void;
        onrow_dblclick?: (row: Row, e: MouseEvent) => void;
        onrow_contextmenu?: (row: Row, e: MouseEvent) => void;
        /** The column the rows are sorted by, which shows an arrow. */
        sort_key?:    string | null;
        sort_desc?:   boolean;
        /** Makes the headings buttons; called with the column clicked. */
        onsort?:      (key: string) => void;
        /** Keeps the headings in view while a scrolling container scrolls the rows. */
        sticky?:      boolean;
        /** Makes the headings' right edges draggable, as a spreadsheet's are; called with the
            column's width in pixels when a drag ends, or null when the edge is double-clicked,
            to fit the column to what it holds again. */
        onresize?:    (key: string, width: number | null) => void;
        /** Right-click on a heading (a menu of the columns, say). */
        onhead_contextmenu?: (key: string, e: MouseEvent) => void;
    }

    let {
        columns,
        rows,
        hoverable    = true,
        compact      = false,
        row_key,
        selected     = null,
        marked,
        cell,
        onrow_click,
        onrow_dblclick,
        onrow_contextmenu,
        sort_key     = null,
        sort_desc    = false,
        onsort,
        sticky       = false,
        onresize,
        onhead_contextmenu,
    }: Props = $props();

    const key_of = (row: Row, i: number) => (row_key ? String(row[row_key]) : String(i));
    const is_selected = (key: string) => row_key !== undefined && (key === selected || !!marked?.has(key));

    function cell_value(col: TableColumn, row: Record<string, unknown>): string {
        const raw = row[col.key];
        if (col.format) return col.format(raw, row);
        return raw == null ? '' : String(raw);
    }

    // ── Resizing ─────────────────────────────────────────────────────────────

    /** The column being resized and its width so far, shown before it's handed back on release. */
    let resizing = $state<{ key: string; width: number } | null>(null);

    const width_of = (col: TableColumn) => (resizing?.key === col.key ? `${resizing.width}px` : col.width);

    function end_resize(key: string, width: number) {
        resizing = null;
        onresize?.(key, width);
    }

</script>

<div class="table-wrap" class:is-sticky={sticky}>
    <table class="table" class:is-compact={compact}>

        <thead class="table-head" data-no-box>
            <tr>
                {#each columns as col}
                    {@const width = width_of(col)}
                    <th
                        class="th"
                        class:is-sized={!!onresize && !!width}
                        style:width={width}
                        style:text-align={col.align ?? 'left'}
                        aria-sort={sort_key === col.key ? (sort_desc ? 'descending' : 'ascending') : undefined}
                        oncontextmenu={onhead_contextmenu && ((e) => onhead_contextmenu(col.key, e))}
                    >
                        <div class="th-in" style:width={onresize && width ? `calc(${width} - 2 * var(--table-pad-x))` : undefined}>
                            {#if onsort}
                                <SortHeading
                                    label={col.label}
                                    sorted={sort_key === col.key ? (sort_desc ? 'desc' : 'asc') : null}
                                    align={col.align}
                                    cover
                                    onclick={() => onsort(col.key)}
                                />
                            {:else}
                                {col.label}
                            {/if}
                        </div>
                        {#if onresize}
                            <ColumnEdge
                                onmove={(width) => (resizing = { key: col.key, width })}
                                onend={(width) => end_resize(col.key, width)}
                                onfit={() => onresize(col.key, null)}
                            />
                        {/if}
                    </th>
                {/each}
                <!-- What's left of the width, so columns given one stay that wide. -->
                {#if onresize}<th class="th th-fill" aria-hidden="true"></th>{/if}
            </tr>
        </thead>

        <tbody class="table-body">
            {#each rows as row, i (key_of(row, i))}
                {@const key = key_of(row, i)}
                <tr
                    data-row={row_key !== undefined ? key : undefined}
                    class="tr"
                    class:tr-clickable={!!onrow_click}
                    class:tr-hover={hoverable}
                    class:tr-last={i === rows.length - 1}
                    class:tr-selected={is_selected(key)}
                    aria-selected={row_key !== undefined ? is_selected(key) : undefined}
                    onclick={(e) => onrow_click?.(row, e)}
                    ondblclick={(e) => onrow_dblclick?.(row, e)}
                    oncontextmenu={(e) => onrow_contextmenu?.(row, e)}
                >
                    {#each columns as col}
                        <td
                            class="td"
                            class:is-sized={!!onresize && !!width_of(col)}
                            style:text-align={col.align ?? 'left'}
                        >
                            {#if onresize}
                                <div class="td-in">{#if cell}{@render cell(col, row)}{:else}{cell_value(col, row)}{/if}</div>
                            {:else if cell}{@render cell(col, row)}{:else}{cell_value(col, row)}{/if}
                        </td>
                    {/each}
                    {#if onresize}<td class="td td-fill"></td>{/if}
                </tr>
            {/each}
        </tbody>

    </table>
</div>

<style>

    .table-wrap {
        width:      100%;
        overflow-x: auto;
        scrollbar-width: thin;
    }

    .table {
        --table-pad-x:   var(--space-sm);
        width:           100%;
        border-collapse: collapse;
        font-family:     var(--font-family-body);
    }

    /* ---- Header ---- */

    .th {
        height:        3rem;
        padding:       0 var(--table-pad-x);
        text-align:    start;
        vertical-align: middle;
        font-size:     var(--font-size-xs);
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-secondary);
        white-space:   nowrap;
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
    }

    /* ---- Resizing ---- */

    .th { position: relative; }

    /* A column given a width is that wide. Its heading's inner box is the width less the padding,
       which keeps the column from shrinking when the table is wider than its area (browsers
       don't all honour a cell's own min-width); its values no longer count towards its size (the
       inner box is 0 wide, then fills the cell), cut short instead. */
    .is-sized .th-in { overflow: hidden; text-overflow: ellipsis; }

    .is-sized .td-in {
        width:         0;
        min-width:     100%;
        overflow:      hidden;
        text-overflow: ellipsis;
    }

    .th-fill,
    .td-fill { width: auto; padding: 0; }

    /* The wrapper doesn't scroll on its own, so the headings stick to the container that does. */
    .is-sticky {
        overflow-x: visible;
    }

    .is-sticky .th {
        position:   sticky;
        top:        0;
        z-index:    var(--z-raised);
        background: var(--colour-bg-surface);
    }

    /* ---- Body ---- */

    .tr {
        background:    var(--colour-list-item-inner);
        border-bottom: var(--border-width-sm) solid var(--colour-border-default);
        transition:    background var(--duration-fast) var(--ease-out);
    }

    .tr-last {
        border-bottom: none;
    }

    .tr-hover:hover {
        background: var(--colour-state-hover);
    }

    .tr-clickable {
        cursor: pointer;
    }

    .td {
        padding:        var(--space-sm) var(--table-pad-x);
        vertical-align: middle;
        font-size:      var(--font-size-sm);
        color:          var(--colour-list-item-text);
    }

    .td:first-child { font-weight: var(--font-weight-semibold); }

    .tr-selected,
    .tr-selected.tr-hover:hover {
        background: var(--colour-list-item-inner-selected);
    }

    .tr-selected .td { color: var(--colour-list-item-text-selected); }

    /* ---- Compact ---- */

    /* Editors show headings as written: they're often names, such as a record's fields. */
    .is-compact { --table-pad-x: var(--space-xs); }

    .is-compact .th {
        height:         calc(var(--control-compact-height) + var(--space-2xs));
        padding:        0 var(--table-pad-x);
        font-size:      var(--control-compact-font-size);
        text-transform: none;
        letter-spacing: normal;
    }

    .is-compact .td {
        padding:   var(--space-3xs) var(--table-pad-x);
        font-size: var(--control-compact-font-size);
    }

</style>
