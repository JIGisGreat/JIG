<!-- The Database editor (docs/editors/database.md), after Blender's Spreadsheet: the tables on the
     left (T), a table's records in the middle, and the selected record in the sidebar (N). Unlike
     the Spreadsheet it edits: double-click a cell, or change a field in the sidebar. The header
     switches between Records, with search and a filter, Query, a SurrealQL box, and Graph, records
     and their edges (`GraphView.svelte`). Record changes
     are undo steps; the editor follows changes made anywhere else. Its state is a DatabaseView
     (database-view.svelte.ts), the records `RecordsTable.svelte`. -->
<script lang="ts">
    import { errorText } from '#lib/app/errors.ts';

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import Button from '#lib/components/Button.svelte';
    import FilterButton from '#lib/components/FilterButton.svelte';
    import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import ConditionsFilter from './ConditionsFilter.svelte';
    import DbTablesPanel from './DbTablesPanel.svelte';
    import GraphView from './GraphView.svelte';
    import QueryView from './QueryView.svelte';
    import RecordSidebar from './RecordSidebar.svelte';
    import RecordsTable from './RecordsTable.svelte';
    import RelateDialog from './RelateDialog.svelte';
    import { keydown, recordMenu, tableMenu, viewMenu } from './database-menus.ts';
    import { DatabaseView, type DbSpace } from './database-view.svelte.ts';
    import { database, loadDatabase, retryDatabase, tablesOf } from './database.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const dv = new DatabaseView(area);
    // What the editor shows while the database can't be used, by status.
    const EMPTY: Record<string, { icon: string; text: string }> = $derived({
        busy: { icon: 'lucide:lock', text: t('The database is in use') },
        installing: { icon: 'lucide:download', text: t('Installing the database server') },
        moving: { icon: 'lucide:database-backup', text: t('Moving the database to SurrealDB 3.3') }
    });
    const { space } = dv;

    void loadDatabase();

    // A table that's gone (deleted here or elsewhere): show the first one there is.
    $effect(() => dv.keepTable());
    // The page of records, asked for again when what it shows changes.
    $effect(() => dv.loadPage());
    // A record followed by a link, kept current as things change.
    $effect(() => dv.keepFollowed());

    let tables_view: DbTablesPanel | undefined = $state();

    function newTable() {
        space.tables = true;
        void tables_view?.add();
    }

    const filter_label = $derived(t(['{n} condition', '{n} conditions'], { n: dv.active_conditions }));

    function clearConditions() {
        space.conditions = [];
        space.page = 1;
    }

</script>

<svelte:window onkeydown={(e) => keydown(dv, e)} />

<AreaHeader {area} menus={() => [
    { id: 'table', label: t('Table'), items: () => tableMenu(dv, newTable) },
    { id: 'record', label: t('Record'), items: () => recordMenu(dv) },
    { id: 'view', label: t('View'), items: () => viewMenu(dv) }
]}>
    {#snippet left()}
        {#if space.mode === 'records'}
            <Button size="xs" compact variant="ghost" icon="lucide:plus" tooltip={tip('New record')} disabled={!space.table || dv.readonly || !dv.ready} onclick={() => void dv.newRecord()}>{t('New Record')}</Button>
        {/if}
    {/snippet}
    {#snippet centre()}
        <div class="de-tools">
            <SegmentedControl
                compact
                options={[{ value: 'records', label: t('Records') }, { value: 'query', label: t('Query') }, { value: 'graph', label: t('Graph') }]}
                value={space.mode}
                onchange={(v) => dv.setMode(v as DbSpace['mode'])}
            />
            {#if space.mode === 'records'}
                <!-- The engine searches, once typing settles. -->
                <SearchInput compact aria_label={t('Search records')} settle={200} bind:value={space.search} onsearch={() => (space.page = 1)} />
                <FilterButton heading={t('Conditions')} active={!!dv.active_conditions} label={filter_label} onreset={clearConditions}>
                    <ConditionsFilter {dv} />
                </FilterButton>
            {:else if space.mode === 'graph'}
                <Button size="xs" compact variant="ghost" icon="lucide:crosshair" disabled={!space.selected || space.selected === space.graph_from}
                    tooltip={tip('The graph from the record selected')} onclick={() => space.selected && dv.graphFrom(space.selected)}>{t('From Selected')}</Button>
                <Button size="xs" compact variant="ghost" icon="lucide:table-2" disabled={!space.table || space.table === space.graph_from}
                    tooltip={tip('The graph from the table’s records')} onclick={() => (space.graph_from = space.table)}>{t('From Table')}</Button>
            {/if}
        </div>
    {/snippet}
    {#snippet right()}
        <HeaderToggles
            toolbar={{ shown: space.tables, onclick: () => (space.tables = !space.tables), label: t('Tables'), tooltip: tip('Tables ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="de">
    {#if !database.loaded}
        <div class="de-empty"></div>
    {:else if !dv.ready}
        <div class="de-empty">
            <Icon icon={EMPTY[dv.info?.status ?? '']?.icon ?? 'lucide:database-zap'} size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{EMPTY[dv.info?.status ?? '']?.text ?? t("The database isn't available")}</div>
            <div class="de-hint">{dv.info?.error ? errorText(dv.info) : (database.error ?? '')}</div>
            <div class="de-hint">{t('Which database JIG uses is set in Preferences › Database.')}</div>
            <Button size="xs" compact variant="ghost" icon="lucide:refresh-cw" onclick={() => void retryDatabase()}>{t('Try Again')}</Button>
        </div>
    {:else}
        {#if space.tables}
            <EditorToolbar {area} width="12rem" label={t('Tables')}>
                <DbTablesPanel
                    bind:this={tables_view}
                    database_name={space.database}
                    table={space.table}
                    onselect={(db, table) => dv.showTable(db, table)}
                    onnewrecord={(name) => void dv.newRecord(name)}
                    ondelete={(name) => (dv.confirm_table = name)}
                />
            </EditorToolbar>
        {/if}
        <div class="de-main">
            {#if space.mode === 'query'}
                <QueryView {dv} onopen={(id) => dv.follow(id)} />
            {:else if space.mode === 'graph'}
                <GraphView {dv} />
            {:else if !space.table}
                <div class="de-empty">
                    <Icon icon="lucide:database" size="2rem" colour="var(--colour-text-tertiary)" />
                    <div>{t('No tables yet.')}</div>
                    <div class="de-hint">
                        {t("Make one with New Table, or let a workflow make one: Create Record adds to a table that isn't there yet. Agents keep their memory here too.")}
                    </div>
                    <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={newTable}>{t('New Table')}</Button>
                </div>
            {:else}
                <RecordsTable {dv} />
            {/if}
        </div>
        {#if space.sidebar}
            <EditorSidebar {area} tabs={space.mode !== 'query' ? [{ value: 'record', label: t('Record'), icon: 'lucide:rows-3' }] : []} onclose={() => (space.sidebar = false)}>
                <RecordSidebar record={dv.selected} database={space.database} readonly={dv.readonly} onfollow={(id) => dv.follow(id)} />
            </EditorSidebar>
        {/if}
    {/if}
</div>

{#if dv.relating}
    <RelateDialog id={dv.relating} onclose={() => (dv.relating = null)} />
{/if}

{#if dv.confirm_table}
    {@const confirm_table = dv.confirm_table}
    {@const count = tablesOf('user').find((x) => x.name === confirm_table)?.count ?? 0}
    <ConfirmDialog
        open
        title={t('Delete the table “{name}”?', { name: confirm_table })}
        description={count
            ? tip(["Its record goes with it. This can't be undone; Export Database first to keep a copy.", "Its {n} records go with it. This can't be undone; Export Database first to keep a copy."], { n: count })
            : tip("This can't be undone; Export Database first to keep a copy.")}
        variant="danger"
        confirm_label={t('Delete')}
        onconfirm={() => void dv.reallyDeleteTable()}
        oncancel={() => (dv.confirm_table = null)}
        onclose={() => (dv.confirm_table = null)}
    />
{/if}

<style>

    .de {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .de-main {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
    }

    .de-tools {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        min-width:   0;
    }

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

</style>
