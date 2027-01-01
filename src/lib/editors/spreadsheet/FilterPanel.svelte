<!-- A column's AutoFilter, opened from its header's button (docs/editors/spreadsheet.md#sorting-and-
     filtering), as Calc's: Sort Ascending and Descending, the values its cells show to tick (the
     engine's list, `/api/spreadsheets/filter-values`), found by typing, and a condition, Filter
     Rows' tests. OK sets the column's filter, an undo step. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { api } from '#lib/graph/workflow.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import SearchInput from '#lib/components/SearchInput.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { matches } from '#lib/utils/search.ts';
    import { q } from '../files/files.svelte.ts';
    import { filterColumn, sortRows } from './sheet-data.ts';
    import type { SheetView } from './sheet-view.svelte.ts';
    import type { ColumnFilter } from './sheets.svelte.ts';

    interface Props {
        view:    SheetView;
        column:  number;
        /** Close it, focus back on its button with `refocus`. */
        onclose: (refocus?: boolean) => void;
    }

    let { view, column, onclose }: Props = $props();

    interface Listed {
        values: { text: string; shown: boolean }[];
        empty: { shown: boolean } | null;
        more: boolean;
        filter: ColumnFilter | null;
    }

    /** The most values drawn at once; typing finds the rest. */
    const DRAWN = 300;

    let listed = $state<Listed | null>(null);
    let error = $state('');
    let query = $state('');
    let ticked = $state(new Set<string>());
    let empty = $state(true);
    let operation = $state('');
    let value = $state('');

    // svelte-ignore state_referenced_locally
    const { path, sheet } = view.space;
    // svelte-ignore state_referenced_locally
    const name = view.meta?.sheet ?? sheet;
    const read = (search: string) =>
        api<Listed>(`/api/spreadsheets/filter-values?${q({ path: path ?? '', sheet: name, column: String(column), query: search })}`);

    // The values typing found past those listed, asked of the engine, and the values already
    // decided on (ticked or not), so a search's new ones start as the column shows them.
    let searched = $state<Listed | null>(null);
    const known = new Set<string>();
    let cleared = false;

    $effect(() => {
        const search = query.trim();
        if (!listed?.more || !search) return void (searched = null);
        let stale = false;
        const wait = setTimeout(() => {
            void read(search).then((got) => {
                if (stale) return;
                const fresh = got.values.filter((v) => !known.has(v.text));
                for (const v of fresh) known.add(v.text);
                if (!cleared) ticked = new Set([...ticked, ...fresh.filter((v) => v.shown).map((v) => v.text)]);
                searched = got;
            }, () => {});
        }, 250);
        return () => {
            stale = true;
            clearTimeout(wait);
        };
    });

    // svelte-ignore state_referenced_locally
    read('').then(
        (got) => {
            listed = got;
            for (const v of got.values) known.add(v.text);
            ticked = new Set(got.values.filter((v) => v.shown).map((v) => v.text));
            // A value filtered to that's past those listed stays ticked.
            if (got.more && got.filter && 'values' in got.filter) {
                const listed_as = new Set(got.values.map((v) => v.text.toLowerCase()));
                for (const v of got.filter.values) {
                    if (v === null || listed_as.has(v.toLowerCase())) continue;
                    known.add(v);
                    ticked.add(v);
                }
                ticked = new Set(ticked);
            }
            empty = got.empty?.shown ?? true;
            const f = got.filter;
            if (f && 'conditions' in f) [operation, value] = [f.conditions[0].operation, f.conditions[0].value];
        },
        (e: unknown) => (error = e instanceof Error ? e.message : String(e))
    );

    const OPERATIONS = $derived([
        { value: '', label: t('None') },
        { value: 'equal', label: t('Equal') },
        { value: 'not_equal', label: t('Not Equal') },
        { value: 'less', label: t('Less Than') },
        { value: 'less_equal', label: t('Less Than or Equal') },
        { value: 'greater', label: t('Greater Than') },
        { value: 'greater_equal', label: t('Greater Than or Equal') },
        { value: 'contains', label: t('Contains') },
        { value: 'starts_with', label: t('Starts With') },
        { value: 'ends_with', label: t('Ends With') },
        { value: 'empty', label: t('Is Empty') },
        { value: 'not_empty', label: t('Is Not Empty') }
    ]);
    const needs_value = $derived(!!operation && operation !== 'empty' && operation !== 'not_empty');

    const found = $derived(searched ? searched.values : listed ? listed.values.filter((v) => matches(query, v.text)) : []);
    const more = $derived(found.length > DRAWN || (searched ? searched.more : !!listed?.more && !query));
    const all = $derived(!!listed && listed.values.every((v) => ticked.has(v.text)) && [...ticked, ...known].every((v) => ticked.has(v)) && (empty || !listed.empty));

    function tick_all(on: boolean) {
        ticked = new Set(on ? known : []);
        cleared = !on;
        empty = on;
    }

    function tick(text: string, on: boolean) {
        const next = new Set(ticked);
        if (on) next.add(text);
        else next.delete(text);
        ticked = next;
    }

    function apply() {
        onclose();
        if (operation) return void filterColumn(view, column, { conditions: [{ operation, value }], any: false });
        if (all) return void filterColumn(view, column, null);
        const values: (string | null)[] = [...ticked];
        if (empty && listed?.empty) values.push(null);
        void filterColumn(view, column, { values });
    }

    /** Escape closes it, as Cancel does, once a search typed is cleared and no picker is open. */
    function escape(e: KeyboardEvent) {
        if (e.key !== 'Escape' || e.defaultPrevented || document.querySelector('.picker-panel')) return;
        if (query && (e.target as Element).closest?.('.fp input')) return;
        e.preventDefault();
        e.stopPropagation();
        onclose(true);
    }

    function sort(descending: boolean) {
        const f = view.meta?.filter;
        onclose();
        if (f) void sortRows(view, [{ column, descending }], true, f);
    }

</script>

<svelte:window onkeydowncapture={escape} />

<div class="fp">
    <Button variant="ghost" size="sm" icon="lucide:arrow-down-a-z" onclick={() => sort(false)}>{t('Sort Ascending')}</Button>
    <Button variant="ghost" size="sm" icon="lucide:arrow-down-z-a" onclick={() => sort(true)}>{t('Sort Descending')}</Button>
    <SearchInput compact fill aria_label={t('Find values')} bind:value={query} disabled={!!operation} />
    <div class="fp-values" class:is-off={!!operation}>
        {#if error}
            <div class="fp-note" translate="no">{error}</div>
        {:else if !listed}
            <div class="fp-note">{t('Reading the column…')}</div>
        {:else}
            {#if !query}
                <Checkbox compact label={t('All')} checked={all} disabled={!!operation} onchange={tick_all} />
            {/if}
            {#each found.slice(0, DRAWN) as v (v.text)}
                <Checkbox compact label={v.text} checked={ticked.has(v.text)} disabled={!!operation} onchange={(on) => tick(v.text, on)} />
            {/each}
            {#if listed.empty && !query}
                <Checkbox compact label={t('(Empty)')} checked={empty} disabled={!!operation} onchange={(on) => (empty = on)} />
            {/if}
            {#if more}
                <div class="fp-note">{t('More values: type to find them.')}</div>
            {/if}
        {/if}
    </div>
    <Select compact label={t('Condition')} options={OPERATIONS} value={operation} onchange={(o) => (operation = o?.value ?? '')} />
    {#if needs_value}
        <TextField compact label={t('Value')} bind:value onkeydown={(e) => e.key === 'Enter' && apply()} />
    {/if}
    <div class="fp-actions">
        {#if listed?.filter}
            <Button variant="ghost" size="sm" icon="lucide:filter-x" onclick={() => { onclose(); void filterColumn(view, column, null); }}>{t('Clear Filter')}</Button>
        {/if}
        <Button variant="outline" size="sm" onclick={() => onclose()}>{t('Cancel')}</Button>
        <Button size="sm" disabled={!listed} onclick={apply}>{t('OK')}</Button>
    </div>
</div>

<style>

    .fp {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .fp-values {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        max-height:     14rem;
        overflow-y:     auto;
        padding-block:  var(--space-2xs);
    }

    .fp-values.is-off { opacity: 0.5; }

    .fp-note {
        color:     var(--colour-text-secondary);
        font-size: var(--font-size-xs);
    }

    .fp-actions {
        display:         flex;
        justify-content: flex-end;
        gap:             var(--space-2xs);
    }

</style>
