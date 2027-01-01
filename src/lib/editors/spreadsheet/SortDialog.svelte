<!-- Data › Sort… (docs/editors/spreadsheet.md#sorting-and-filtering), as Calc's Sort dialog: up to
     three columns to sort by in turn, each ascending or descending, and whether the first row is
     a header that stays. The cells are the selection, or every cell in use. An undo step. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Checkbox from '#lib/components/Checkbox.svelte';
    import Modal from '#lib/components/Modal.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import Select from '#lib/components/Select.svelte';
    import { columnName } from './cells.ts';
    import { dataArea, guessHeader, sortRows, type SortKey } from './sheet-data.ts';
    import type { SheetView } from './sheet-view.svelte.ts';
    import { shown } from './sheets.svelte.ts';

    interface Props {
        view: SheetView;
    }

    let { view }: Props = $props();

    // svelte-ignore state_referenced_locally
    const area = dataArea(view);
    // svelte-ignore state_referenced_locally
    let header = $state(area ? guessHeader(view, area) : false);
    // svelte-ignore state_referenced_locally
    const at = Math.min(Math.max(view.space.cell[1], area?.left ?? 0), area?.right ?? 0);
    let keys = $state<(SortKey | null)[]>([{ column: at, descending: false }, null, null]);

    /** Each column of the cells, by its header's text with Header on, else its letters. */
    const columns = $derived(
        area
            ? Array.from({ length: Math.min(area.right - area.left + 1, 500) }, (_, i) => {
                  const c = area.left + i;
                  const name = header ? shown(view.value(area.top, c)) : '';
                  return { value: String(c), label: name ? `${name} (${columnName(c)})` : t('Column {letter}', { letter: columnName(c) }) };
              })
            : []
    );
    const options = $derived([{ value: '', label: t('None') }, ...columns]);
    const WAYS = $derived([
        { value: 'up', label: t('Ascending'), icon: 'lucide:arrow-down-a-z' },
        { value: 'down', label: t('Descending'), icon: 'lucide:arrow-down-z-a' }
    ]);

    const close = () => (view.dialog = null);

    function sort() {
        const chosen = keys.filter((k): k is SortKey => k !== null);
        close();
        void sortRows(view, chosen, header, area);
    }

</script>

<Modal open title={t('Sort')} size="sm" onclose={close}>
    <div class="sd">
        {#each keys as key, i (i)}
            <div class="sd-key">
                <Select
                    label={t('Sort Key {n}', { n: i + 1 })}
                    options={i === 0 ? columns : options}
                    value={key ? String(key.column) : ''}
                    onchange={(o) => {
                        keys[i] = o?.value ? { column: Number(o.value), descending: key?.descending ?? false } : null;
                    }}
                />
                <SegmentedControl
                    aria_label={t('Order')}
                    options={WAYS}
                    value={key?.descending ? 'down' : 'up'}
                    disabled={!key}
                    icon_only
                    onchange={(v) => {
                        if (key) keys[i] = { ...key, descending: v === 'down' };
                    }}
                />
            </div>
        {/each}
        <Checkbox label={t('Range contains column labels')} checked={header} onchange={(v) => (header = v)} />
    </div>
    {#snippet footer()}
        <div class="sd-actions">
            <Button variant="outline" onclick={close}>{t('Cancel')}</Button>
            <Button icon="lucide:arrow-down-wide-narrow" disabled={!area || !keys[0]} onclick={sort}>{t('Sort')}</Button>
        </div>
    {/snippet}
</Modal>

<style>

    .sd {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-sm);
    }

    .sd-key {
        display:     flex;
        align-items: flex-end;
        gap:         var(--space-xs);
    }

    .sd-key > :global(:first-child) { flex: 1; }

    .sd-actions {
        display:         flex;
        width:           100%;
        justify-content: flex-end;
        gap:             var(--space-xs);
    }

</style>
