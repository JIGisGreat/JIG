<!-- A List's widget (docs/graph/model.md#sockets-and-types): the design system's `ListInput`, its rows
     the items, and under them the selected one's fields, each edited as what it holds says
     (`../list-items.ts`): text, a link (the caller's own field, `link`, a site's pages in a
     layout; a web address otherwise), a picture (the file dialog, with the image resources) or an
     icon. A list of text has one field, the item itself. Typing settles in the caller (`ontype`);
     adding, removing, moving and picking are kept at once (`onpick`). -->
<script lang="ts">

    import type { Snippet } from 'svelte';
    import IconPicker from '#lib/components/IconPicker.svelte';
    import ListInput from '#lib/components/ListInput.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { asList, fieldOf, moved, newItem, replaced, rowText, withField, type ListItemField } from '../list-items.ts';
    import PathWidget from './PathWidget.svelte';

    interface Props {
        label:    string;
        value:    unknown;
        /** Its items' fields; none, a list of text. */
        fields?:  ListItemField[];
        /** How a link field is edited, given its label, value and what sets it (typed or picked). */
        link?:    Snippet<[string, string, (v: string, picked: boolean) => void]>;
        ontype:   (items: unknown[]) => void;
        onpick:   (items: unknown[]) => void;
        compact?: boolean;
    }

    let { label, value, fields = [], link, ontype, onpick, compact = true }: Props = $props();

    const items = $derived(asList(value));

    function set(i: number, name: string, v: string, picked: boolean) {
        const next = replaced(items, i, fields.length ? withField(items[i], fields, name, v) : v);
        (picked ? onpick : ontype)(next);
    }

    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<ListInput
    {label}
    {compact}
    count={items.length}
    onadd={() => onpick([...items, newItem(fields, t('Item {n}', { n: items.length + 1 }))])}
    onremove={(i) => onpick(items.filter((_, j) => j !== i))}
    onmove={(i, by) => onpick(moved(items, i, by))}
>
    {#snippet row(i)}<span class="lw-row" translate="no">{rowText(items[i], fields) || t('(empty)')}</span>{/snippet}
    {#snippet detail(i)}
        {#key i}
            {#if !fields.length}
                <TextField compact label={t('Text')} value={fieldOf(items[i], '', true)} oninput={(e) => set(i, '', (e.currentTarget as HTMLInputElement).value, false)} onkeydown={stop} />
            {:else}
                {#each fields as f (f.name)}
                    {@const v = fieldOf(items[i], f.name, f === fields[0])}
                    {@const name = f.label ?? f.name}
                    {#if f.kind === 'link' && link}
                        {@render link(name, v, (x, picked) => set(i, f.name, x, picked))}
                    {:else if f.kind === 'picture'}
                        <PathWidget compact label={name} value={v} subtype="file_path" picture="shown" onchange={(x) => set(i, f.name, x, false)} />
                    {:else if f.kind === 'icon'}
                        <IconPicker compact label={name} value={v} none={t('No Icon')} onchange={(x) => set(i, f.name, x, true)} />
                    {:else}
                        <TextField compact label={name} value={v} oninput={(e) => set(i, f.name, (e.currentTarget as HTMLInputElement).value, false)} onkeydown={stop} />
                    {/if}
                {/each}
            {/if}
        {/key}
    {/snippet}
</ListInput>

<style>

    .lw-row {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

</style>
