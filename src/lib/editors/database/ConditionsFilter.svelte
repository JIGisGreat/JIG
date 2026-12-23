<!-- The Database editor's filter: conditions on the records' fields, all of which a record meets to
     be listed (docs/editors/database.md). Inside the header's FilterButton. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';

    import Button from '#lib/components/Button.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import type { DatabaseView } from './database-view.svelte.ts';
    import { COMPARISONS, type Condition } from './database.svelte.ts';

    interface Props {
        dv: DatabaseView;
    }

    let { dv }: Props = $props();

    const space = $derived(dv.space);
    const field_options = $derived(dv.all_columns.filter((c) => c !== 'id').map((c) => ({ value: c, label: c })));

    function addCondition() {
        space.conditions = [...space.conditions, { field: field_options[0]?.value ?? '', op: '=', value: '' }];
    }

    function setCondition(i: number, change: Partial<Condition>) {
        space.conditions = space.conditions.map((c, j) => (j === i ? { ...c, ...change } : c));
        space.page = 1;
    }

    function removeCondition(i: number) {
        space.conditions = space.conditions.filter((_, j) => j !== i);
        space.page = 1;
    }

    function fieldKeys(e: KeyboardEvent) {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    }

</script>

<div class="de-filter">
    {#each space.conditions as c, i (i)}
        <div class="de-condition">
            <div class="de-cond-field">
                <TextField compact aria_label={t('Field')} placeholder={t('field')} value={c.field}
                    onchange={(e) => setCondition(i, { field: (e.currentTarget as HTMLInputElement).value })}
                    onkeydown={fieldKeys} />
            </div>
            <div class="de-cond-op">
                <Select compact aria_label={t('Comparison')} options={COMPARISONS} value={c.op} onchange={(o) => o && setCondition(i, { op: o.value })} />
            </div>
            {#if c.op !== 'exists' && c.op !== 'missing'}
                <div class="de-cond-value">
                    <TextField compact aria_label={t('Value')} placeholder={t('value')} value={c.value}
                        onchange={(e) => setCondition(i, { value: (e.currentTarget as HTMLInputElement).value })}
                        onkeydown={fieldKeys} />
                </div>
            {/if}
            <Button size="xs" compact variant="ghost" icon="lucide:x" aria_label={t('Remove condition')} onclick={() => removeCondition(i)} />
        </div>
    {/each}
    <div class="de-filter-actions">
        <Button size="xs" compact variant="ghost" icon="lucide:plus" onclick={addCondition}>{t('Add Condition')}</Button>
        {#if field_options.length}
            <div class="de-hint">{t('Fields here: {fields}', { fields: field_options.map((f) => f.value).join(', ') })}</div>
        {/if}
    </div>
</div>

<style>

    .de-filter {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
    }

    .de-condition {
        display:     flex;
        align-items: center;
        gap:         var(--space-2xs);
    }

    .de-cond-field { width: 8rem; }
    .de-cond-op    { width: 8rem; }
    .de-cond-value { width: 10rem; }

    .de-filter-actions {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
    }

    .de-hint { color: var(--colour-text-tertiary); font-size: var(--font-size-xs); }

</style>
