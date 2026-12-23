<!-- The Spreadsheet editor's sidebar (N): the workbook's file, format and properties, and its sheets,
     the hidden ones too, any of which a click shows. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { canShowInFileBrowser, showInFileBrowser } from '../files/files.svelte.ts';
    import type { SheetView } from './sheet-view.svelte.ts';

    interface Props {
        view: SheetView;
        onsheet: (name: string) => void;
    }

    let { view, onsheet }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = view.space;
    const meta = $derived(view.meta);
    const n = (x: number) => x.toLocaleString(locale());

    // The workbook's properties, as Spreadsheet Info names them.
    const FIELDS = (): [string, string][] => [
        ['title', t('Title')],
        ['subject', t('Subject')],
        ['author', t('Author')],
        ['description', t('Description')],
        ['created', t('Created')],
        ['modified', t('Modified')]
    ];

</script>

{#if meta}
    <dl class="ss-props">
        <div><dt>{t('Path')}</dt><dd class="ss-path" translate="no">{space.path}</dd></div>
        <div><dt>{t('Format')}</dt><dd>{meta.format.toUpperCase()}</dd></div>
        <div><dt>{t('Sheet')}</dt><dd translate="no">{meta.sheet}</dd></div>
        <div><dt>{t('In use')}</dt><dd>{t('{rows} rows, {columns} columns', { rows: n(meta.rows), columns: n(meta.columns) })}</dd></div>
        {#each FIELDS() as [key, label] (key)}
            {#if meta.metadata[key]}
                <div><dt>{label}</dt><dd translate="no">{meta.metadata[key]}</dd></div>
            {/if}
        {/each}
    </dl>
    <div class="ss-heading">{t('Sheets')}</div>
    <div class="ss-sheets">
        {#each meta.sheets as s, i (i)}
            <Button
                size="xs" compact
                variant={s.name === meta.sheet ? 'solid' : 'ghost'}
                icon={s.chart ? 'lucide:chart-column' : s.hidden ? 'lucide:eye-off' : 'lucide:sheet'}
                disabled={s.chart}
                tooltip={s.chart ? tip('A chart, which JIG doesn’t show yet') : s.hidden ? tip('Hidden in the workbook') : undefined}
                onclick={() => onsheet(s.name)}
            ><span translate="no">{s.name}</span></Button>
        {/each}
    </div>
    {#if space.path}
        {@const path = space.path}
        {#if canShowInFileBrowser()}<Button size="xs" compact variant="outline" icon="lucide:folder-search" onclick={() => void showInFileBrowser(path, false)}>{t('Show in File Browser')}</Button>{/if}
    {/if}
{:else}
    <div class="esb-empty">{t('No spreadsheet open.')}</div>
{/if}

<style>

    .ss-props {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        margin:         0;
        padding:        0;
        border:         none;
    }

    .ss-props > div {
        display:               grid;
        grid-template-columns: 5.5rem 1fr;
        gap:                   var(--space-xs);
    }

    .ss-props dt,
    .ss-props dd {
        margin:    0;
        padding:   0;
        border:    none;
        font-size: var(--font-size-xs);
    }

    .ss-props dt { color: var(--colour-text-tertiary); font-weight: normal; }
    .ss-path     { word-break: break-all; }

    .ss-heading {
        margin-block: var(--space-sm) var(--space-3xs);
        font-size:    var(--font-size-xs);
        color:        var(--colour-text-tertiary);
    }

    .ss-sheets {
        display:        flex;
        flex-direction: column;
        align-items:    stretch;
        gap:            var(--space-3xs);
        margin-block-end: var(--space-sm);
    }

</style>
