<!-- The Database editor's Records: a page of a table's records, a column per field, sorted and
     resized at their headings; double-click a cell to edit it in place, or a field that can't be
     (a link, an object) to see it in the sidebar. The pages under it. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import { tick } from 'svelte';
    import Button from '#lib/components/Button.svelte';
    import Pagination from '#lib/components/Pagination.svelte';
    import Table from '#lib/components/Table.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { scaledPx } from '#lib/app/interface.svelte.ts';
    import { columnsMenu } from '#lib/app/list-view.ts';
    import { boxSelect } from '#lib/app/select-many.ts';
    import { columnItems, recordContext } from './database-menus.ts';
    import { PAGE_SIZE, type DatabaseView } from './database-view.svelte.ts';
    import { parseValue, short, updateRecord, type DbRecord } from './database.svelte.ts';

    interface Props {
        dv: DatabaseView;
    }

    let { dv }: Props = $props();

    const space = $derived(dv.space);

    let editing = $state<{ id: string; field: string } | null>(null);
    let grid: HTMLDivElement | undefined = $state();

    const box = boxSelect('data-row', () => dv.pk.chosen, (keys) => dv.pk.choose(keys), () => dv.pk.selectAll(false));

    // A value that's null, written as SurrealQL and JSON write it, in any language.
    const NULL = 'null';

    const editable = (v: unknown) => v === null || ['string', 'number', 'boolean'].includes(typeof v);

    async function editCell(row: DbRecord, e: MouseEvent) {
        if (dv.readonly) return;
        const cell = (e.target as HTMLElement).closest('td');
        const field = cell ? dv.columns[cell.cellIndex] : undefined;
        if (!field || field === 'id' || row.$kinds?.[field] || !editable(row[field] ?? null)) {
            space.sidebar = true;
            return;
        }
        editing = { id: row.id, field };
        await tick();
        const input = grid?.querySelector<HTMLInputElement>('.de-cell-edit input');
        input?.focus();
        input?.select();
    }

    function commitCell(row: DbRecord, field: string, text: string) {
        editing = null;
        const old = row[field];
        const value = typeof old === 'string' ? text : parseValue(text);
        if (typeof old === 'number' && typeof value !== 'number') return;
        if (value === old || (old === undefined && text === '')) return;
        void updateRecord(row, { [field]: value }, t('Edit Cell'));
    }

    function cellKeys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
        if (e.key === 'Escape') editing = null;
    }

</script>

<div class="de-scroll nowheel" bind:this={grid} {@attach box}>
    {#if dv.page_error}
        <div class="de-error" role="alert">{dv.page_error}</div>
    {:else if dv.page && !dv.records.length}
        {@const page = dv.page}
        <div class="de-empty">
            <div class="de-hint">{page.total || space.search || dv.active_conditions ? t('No records match.') : t('No records in this table yet.')}</div>
            {#if !dv.readonly && !page.total && !space.search && !dv.active_conditions}
                <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={() => void dv.newRecord()}>{t('New Record')}</Button>
            {/if}
        </div>
    {:else if dv.page}
        {@const widths = dv.widths}
        <Table
            compact
            sticky
            row_key="id"
            selected={space.selected}
            marked={dv.pk.marked}
            columns={dv.columns.map((c) => ({ key: c, label: c, width: widths[c] ? `${scaledPx(widths[c])}px` : undefined }))}
            rows={dv.records}
            sort_key={space.order || null}
            sort_desc={space.desc}
            onsort={(key) => dv.sortBy(key)}
            onresize={(field, width) => dv.resizeColumn(field, width)}
            onhead_contextmenu={(_, e) => columnsMenu(e, columnItems(dv))}
            onrow_click={(row, e) => dv.pk.click(e, String(row.id))}
            onrow_dblclick={(row, e) => void editCell(row as DbRecord, e)}
            onrow_contextmenu={(row, e) => recordContext(dv, row as DbRecord, e)}
        >
            {#snippet cell(col, row)}
                {@const r = row as DbRecord}
                {@const v = r[col.key]}
                {#if editing && editing.id === r.id && editing.field === col.key}
                    <div class="de-cell-edit">
                        <TextField compact aria_label={col.key} value={v === null || v === undefined ? '' : String(v)}
                            onblur={(e) => commitCell(r, col.key, (e.currentTarget as HTMLInputElement).value)}
                            onkeydown={cellKeys} />
                    </div>
                {:else}
                    <div
                        class="de-cell"
                        class:is-id={col.key === 'id'}
                        class:is-sized={!!widths[col.key]}
                        class:is-link={r.$kinds?.[col.key] === 'link'}
                        class:is-number={typeof v === 'number'}
                        class:is-empty={v === null || v === undefined}
                        data-tooltip={typeof v === 'string' && v.length > 40 ? v : undefined}
                    >{v === undefined ? '' : v === null ? NULL : short(v)}</div>
                {/if}
            {/snippet}
        </Table>
    {/if}
</div>
{#if dv.page && dv.page.total > PAGE_SIZE}
    <div class="de-pages">
        <div class="de-hint">
            {t('{first}–{last} of {total}', { first: (space.page - 1) * PAGE_SIZE + 1, last: Math.min(space.page * PAGE_SIZE, dv.page.total), total: dv.page.total })}
        </div>
        <div class="de-pager">
            <Pagination compact total_pages={dv.pages} page={space.page} onchange={(p) => (space.page = p)} />
        </div>
    </div>
{:else if dv.page}
    <div class="de-pages">
        <div class="de-hint">{dv.readonly ? t(['{n} record · read only', '{n} records · read only'], { n: dv.page.total }) : t(['{n} record', '{n} records'], { n: dv.page.total })}</div>
    </div>
{/if}

<style>

    /* A wide table scrolls here rather than widening the window: its width isn't the area's to
       take, so it's contained. */
    .de-scroll {
        flex:       1;
        min-height: 0;
        overflow:   auto;
        contain:    inline-size;
    }

    .de-cell {
        max-width:     20rem;
        overflow:      hidden;
        white-space:   nowrap;
        text-overflow: ellipsis;
    }

    .de-cell.is-sized  { max-width: none; }
    .de-cell.is-id     { font-family: var(--font-family-mono); }
    .de-cell.is-link   { color: var(--colour-primary); font-family: var(--font-family-mono); }
    .de-cell.is-number { font-variant-numeric: tabular-nums; }
    .de-cell.is-empty  { color: var(--colour-text-tertiary); font-style: italic; }

    .de-cell-edit { min-width: 8rem; }

    .de-pages {
        display:     flex;
        align-items: center;
        gap:         var(--space-sm);
        flex-shrink: 0;
        padding:     var(--space-2xs) var(--space-sm);
        border-top:  var(--border-width-sm) solid var(--colour-border-default);
        font-size:   var(--font-size-xs);
    }

    .de-pager { flex: 1; min-width: 0; }

    .de-empty {
        display:        flex;
        flex-direction: column;
        align-items:    center;
        gap:            var(--space-xs);
        max-width:      30rem;
        margin:         var(--space-xl) auto;
        padding-inline: var(--space-md);
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-sm);
        text-align:     center;
    }

    .de-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

    .de-error {
        padding:     var(--space-sm);
        color:       var(--colour-feedback-error-text);
        font-size:   var(--font-size-xs);
        white-space: pre-wrap;
    }

</style>
