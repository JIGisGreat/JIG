<!-- Sheet › Insert Sheet from CSV… (docs/editors/spreadsheet.md#bringing-in-a-csv), once the file is
     picked: the new sheet's name, and the separator and encoding, each found by itself unless
     chosen, as Calc's Text Import asks. The sheet goes at the end and is shown. An undo step. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { baseName } from '../files/files.svelte.ts';
    import { importCsv, sheetNameFor } from './sheet-data.ts';
    import type { SheetView } from './sheet-view.svelte.ts';

    interface Props {
        view: SheetView;
        /** The CSV picked. */
        path: string;
    }

    let { view, path }: Props = $props();

    // svelte-ignore state_referenced_locally
    let name = $state(sheetNameFor(view, path));
    let separator = $state('');
    let encoding = $state('');

    const SEPARATORS = $derived([
        { value: '', label: t('Find It') },
        { value: ',', label: t('Comma') },
        { value: ';', label: t('Semicolon') },
        { value: '\\t', label: t('Tab') },
        { value: '|', label: t('Bar') }
    ]);
    const ENCODINGS = $derived([
        { value: '', label: t('Find It') },
        { value: 'utf-8', label: 'UTF-8' },
        { value: 'cp1252', label: 'Windows-1252' },
        { value: 'utf-16', label: 'UTF-16' },
        { value: 'latin-1', label: 'ISO-8859-1' }
    ]);
    const taken = $derived((view.meta?.sheets ?? []).some((s) => s.name.toLowerCase() === name.trim().toLowerCase()));

    const close = () => (view.dialog = null);

    function insert() {
        if (!name.trim() || taken) return;
        const csv = path;
        close();
        void importCsv(view, csv, name.trim(), separator, encoding);
    }

</script>

<Modal open title={t('Insert Sheet from “{name}”', { name: baseName(path) })} size="sm" onclose={close}>
    <form class="cd" onsubmit={(e) => { e.preventDefault(); insert(); }}>
        <TextField label={t('Sheet name')} bind:value={name} caret maxlength={31} error={taken ? t('The workbook has a sheet of that name.') : undefined} />
        <Select label={t('Separator')} options={SEPARATORS} value={separator} onchange={(o) => (separator = o?.value ?? '')} />
        <Select label={t('Encoding')} options={ENCODINGS} value={encoding} onchange={(o) => (encoding = o?.value ?? '')} />
        <button type="submit" hidden aria-hidden="true"></button>
    </form>
    {#snippet footer()}
        <div class="cd-actions">
            <Button variant="outline" onclick={close}>{t('Cancel')}</Button>
            <Button icon="lucide:file-input" disabled={!name.trim() || taken} onclick={insert}>{t('Insert')}</Button>
        </div>
    {/snippet}
</Modal>

<style>

    .cd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .cd-actions {
        display:         flex;
        width:           100%;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
