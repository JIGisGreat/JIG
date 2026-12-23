<!-- Relate… in the Database editor's sidebar (docs/editors/database.md#edges): an edge from the
     record shown to another, or from another to it. The edge table is picked from those there or
     named anew; the other record is picked from its table's records, found by what's typed, or its
     id typed whole. An undo step. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Autocomplete, { type AutocompleteOption } from '#lib/components/Autocomplete.svelte';
    import Button from '#lib/components/Button.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import { listRecords, relateRecords, tablesOf, type DbRecord } from './database.svelte.ts';
    import { nameOf } from './record-name.ts';

    interface Props {
        /** The record shown. */
        id:      string;
        onclose: () => void;
    }

    let { id, onclose }: Props = $props();

    let edge_table = $state('');
    let way = $state<'out' | 'in'>('out');
    let table = $state('');
    let other = $state('');
    let found = $state<DbRecord[]>([]);
    let searching = $state(false);
    let working = $state(false);

    const edge_tables = $derived<AutocompleteOption[]>(tablesOf('user').filter((x) => x.relation).map((x) => ({ value: x.name })));
    const tables = $derived(tablesOf('user').filter((x) => !x.relation).map((x) => ({ value: x.name, label: x.name })));
    const WAYS = $derived([
        { value: 'out', label: t('From this record'), icon: 'lucide:arrow-right' },
        { value: 'in', label: t('To this record'), icon: 'lucide:arrow-left' }
    ]);

    // The table's records matching what's typed, the latest asked for kept.
    let asked = 0;
    $effect(() => {
        const text = other.includes(':') ? other.slice(other.indexOf(':') + 1) : other;
        if (!table) return void ((found = []), (searching = false));
        const n = ++asked;
        listRecords({ table, database: 'user', search: text.trim(), limit: 20 }).then(
            (p) => { if (n === asked) [found, searching] = [p?.records ?? [], false]; },
            () => { if (n === asked) [found, searching] = [[], false]; }
        );
    });

    // Each labelled by its id and name, so either can be typed to find it, as the engine searched.
    const options = $derived<AutocompleteOption[]>(found.map((r) => ({ value: r.id, label: nameOf(r) ? `${r.id} · ${nameOf(r)}` : r.id })));
    const target = $derived(other.includes(':') ? other.trim() : table && other.trim() ? `${table}:${other.trim()}` : '');
    const ready = $derived(!!edge_table.trim() && !!target && !working);

    async function relate() {
        if (!ready) return;
        working = true;
        try {
            const [from, to] = way === 'out' ? [id, target] : [target, id];
            if (await relateRecords(from, edge_table.trim(), to)) onclose();
        } finally {
            working = false;
        }
    }

</script>

<Modal open title={t('Relate “{id}”', { id })} size="sm" {onclose}>
    <form class="rd" onsubmit={(e) => { e.preventDefault(); void relate(); }}>
        <Autocomplete label={t('Edge table')} options={edge_tables} toggle bind:value={edge_table} placeholder={t('wrote, cites…')}
            helper={t("Made as a table of edges if it isn't there.")} onkeydown={(e) => e.stopPropagation()} />
        <SegmentedControl label={t('Direction')} options={WAYS} value={way} onchange={(v) => (way = v as 'out' | 'in')} />
        <Select label={t('Table')} options={tables} value={table} placeholder={t('The other record’s table')}
            onchange={(o) => { table = o?.value ?? ''; other = ''; }} />
        <Autocomplete label={t('Record')} {options} toggle bind:value={other} loading={searching} onchange={() => (searching = !!table)} placeholder={t('Find one, or type its id')} onkeydown={(e) => e.stopPropagation()} />
        <button type="submit" hidden aria-hidden="true"></button>
    </form>
    {#snippet footer()}
        <div class="rd-actions">
            <Button variant="outline" onclick={onclose}>{t('Cancel')}</Button>
            <Button icon="lucide:waypoints" disabled={!ready} onclick={() => void relate()}>{t('Relate')}</Button>
        </div>
    {/snippet}
</Modal>

<style>

    .rd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .rd-actions {
        display:         flex;
        width:           100%;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
