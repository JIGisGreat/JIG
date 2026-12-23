<!-- A List parameter's Item Fields
     (docs/editors/layout-editor/interface-and-bindings.md#list-parameters), in the Layout tab and a
     dashboard's Parameters: what each item holds, a field a name and what it holds (Text, Link,
     Picture or Icon), added, removed and moved as the items are. None, and each item is text. A
     field renamed is renamed in the default's items too, so they keep their values, or by
     `onrename`, a layout's, in every value given the parameter (field-rename.svelte.ts). -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import ListInput from '#lib/components/ListInput.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { FIELD_KINDS, moved, renamedField, type ListItemField } from '#lib/graph/list-items.ts';
    import type { LayoutParameter } from './layout-types.ts';

    interface Props {
        param:    LayoutParameter;
        /** The fields changed, and the default with them. */
        onchange: (change: Partial<LayoutParameter>, name: string) => void;
        /** A field renamed, by what renames it wherever the parameter's values are. */
        onrename?: (from: string, to: string) => void;
    }

    let { param, onchange, onrename }: Props = $props();

    const fields = $derived(param.fields ?? []);
    const KIND_LABELS = $derived<Record<string, string>>({ text: t('Text'), link: t('Link'), picture: t('Picture'), icon: t('Icon') });
    const KINDS = $derived(FIELD_KINDS.map((k) => ({ value: k, label: KIND_LABELS[k] })));

    const set = (next: ListItemField[], name: string) => onchange({ fields: next }, name);

    /** A name not taken by another field. */
    function free(base: string): string {
        const taken = new Set(fields.map((f) => f.name.toLowerCase()));
        let n = fields.length + 1;
        let name = base;
        while (taken.has(name.toLowerCase())) name = `${base} ${n++}`;
        return name;
    }

    function rename(i: number, input: HTMLInputElement) {
        const v = input.value.trim().replace(/\s+/g, ' ');
        const old = fields[i].name;
        if (!v || v === old || fields.some((f, j) => j !== i && f.name.toLowerCase() === v.toLowerCase())) {
            input.value = old;
            return;
        }
        if (onrename) return onrename(old, v);
        onchange(
            { fields: fields.map((f, j) => (j === i ? { ...f, name: v } : f)), default: renamedField(param.default, old, v) },
            t('Rename Field')
        );
    }

    const blurOnEnter = (e: KeyboardEvent) => {
        e.stopPropagation();
        if (e.key === 'Enter') (e.currentTarget as HTMLInputElement).blur();
    };

</script>

<ListInput
    label={t('Item Fields')}
    count={fields.length}
    rows={4}
    empty={t('None: each item is text')}
    onadd={() => set([...fields, { name: free(fields.length ? t('Field') : t('Title')), kind: 'text' }], t('Add Field'))}
    onremove={(i) => set(fields.filter((_, j) => j !== i), t('Remove Field'))}
    onmove={(i, by) => set(moved(fields, i, by), t('Move Field'))}
>
    {#snippet row(i)}<span translate="no">{fields[i].name}</span>&nbsp;<span class="lf-kind">({KIND_LABELS[fields[i].kind ?? 'text']})</span>{/snippet}
    {#snippet detail(i)}
        {#key `${i}/${fields[i].name}`}
            <TextField compact label={t('Name')} value={fields[i].name} onblur={(e) => rename(i, e.currentTarget as HTMLInputElement)} onkeydown={blurOnEnter} />
        {/key}
        <Select compact label={t('Holds')} options={KINDS} value={fields[i].kind ?? 'text'}
            onchange={(o) => o && o.value !== (fields[i].kind ?? 'text') && set(fields.map((f, j) => (j === i ? { ...f, kind: o.value as ListItemField['kind'] } : f)), t('Change Field'))} />
    {/snippet}
</ListInput>

<style>

    .lf-kind { color: var(--colour-text-tertiary); }

</style>
