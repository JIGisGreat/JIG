<!-- Every shortcut, by editor (read only for now): a panel each, its shortcuts in a table, on a
     tab for the window's and one for each group of editors, as the editor menus group them. -->
<script lang="ts">

    import type { TableColumn } from '#lib/components/Table.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { KIND_LIST, windowKeymap } from '#lib/app/editors.ts';
    import PrefSection from './PrefSection.svelte';
    import PrefTab from './PrefTab.svelte';
    import PrefTable from './PrefTable.svelte';
    import { tabOf } from './pages.ts';

    const sections = $derived([
        { id: 'window', title: t('Window'), keymap: windowKeymap() },
        ...KIND_LIST.map((e) => ({ id: e.type, title: e.label, keymap: e.keymap() })).filter((s) => s.keymap.length)
    ]);


    const columns: TableColumn[] = $derived([
        { key: 'keys', label: t('Shortcut'), width: '12rem' },
        { key: 'action', label: t('Action') }
    ]);

</script>

{#each sections as s (s.id)}
    <PrefTab id={tabOf('keymap', s.id) ?? 'window'}>
        <PrefSection id={s.id} title={s.title}>
            <PrefTable {columns} rows={s.keymap.map((k) => ({ ...k }))} row_key="keys">
                {#snippet cell(col, row)}
                    {#if col.key === 'keys'}<kbd class="km-keys">{row.keys}</kbd>{:else}{row.action}{/if}
                {/snippet}
            </PrefTable>
        </PrefSection>
    </PrefTab>
{/each}

<style>

    .km-keys {
        font-family: inherit;
        color:       var(--colour-text-primary);
        font-weight: var(--font-weight-semibold);
    }

</style>
