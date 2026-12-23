<!-- An item list's section in the Node tab (docs/graph/nodes/item-lists.md): its + and its items,
     each moved, removed and, for a list of its own types, retyped. NodePanel draws it for a list
     outside the node's panels, NodeValues inside its panel's fold
     (docs/graph/nodes/menus-and-panels.md#panels). -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import MenuButton, { type MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import Select from '#lib/components/Select.svelte';
    import TextField from '#lib/components/TextField.svelte';
    import { useEditor } from './context.ts';
    import { described, socketType, typeLabel } from './registry.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import type { ItemsDescriptor } from './types.ts';

    interface Props {
        /** The node's id. */
        node:  string;
        list:  ItemsDescriptor;
        /** A field list's fields not picked yet, for its + menu. */
        menu:  () => MenuButtonItem[];
    }

    let { node, list, menu }: Props = $props();

    const editor = useEditor();
    const items = $derived(editor.itemsOf(node, list.id));
    const stop = (e: KeyboardEvent) => e.stopPropagation();

</script>

<div class="sb-section">
    <div class="sb-section-head">
        <span data-tooltip={described(list.description)}>{t.node(list.name)}</span>
        {#if list.fields}
            <MenuButton icon="lucide:plus" aria_label={t('Add to {list}', { list: t.node(list.name) })} tooltip={tip('Add')} heading={t.node(list.name)} disabled={editor.readonly || items.length === list.fields.length} items={() => menu()} />
        {:else}
            <Button variant="ghost" size="sm" icon="lucide:plus" aria_label={t('Add to {list}', { list: t.node(list.name) })} tooltip={tip('Add')} disabled={editor.readonly} onclick={() => editor.addItem(node, list.id)} />
        {/if}
    </div>

    {#each items as item, i (item.id)}
        <div class="sb-entry">
            <div class="sb-row">
                <span class="sb-dot" style="--sb-dot: {socketType(item.type).colour}"></span>
                <div class="sb-grow">
                    {#if list.fields}
                        {@const field = list.fields.find((f) => f.id === item.id)}
                        <span data-tooltip={described(field?.description)}>{field ? t.node(field.name, undefined, field.context) : item.name}</span>
                    {:else if list.numbered}
                        <span>{i}</span>
                    {:else}
                        <TextField
                            compact
                            aria_label={t('Item name')}
                            disabled={editor.readonly}
                            value={item.name}
                            onchange={(e) => editor.updateItem(node, list.id, item.id, { name: (e.currentTarget as HTMLInputElement).value })}
                            onkeydown={stop}
                        />
                    {/if}
                </div>
                <Button variant="ghost" size="sm" icon="lucide:chevron-up" aria_label={t('Move up')} disabled={editor.readonly || i === 0} onclick={() => editor.moveItem(node, list.id, item.id, -1)} />
                <Button variant="ghost" size="sm" icon="lucide:chevron-down" aria_label={t('Move down')} disabled={editor.readonly || i === items.length - 1} onclick={() => editor.moveItem(node, list.id, item.id, 1)} />
                <Button variant="ghost" size="sm" icon="lucide:trash-2" aria_label={t('Remove {item}', { item: item.name })} disabled={editor.readonly} onclick={() => editor.removeItem(node, list.id, item.id)} />
            </div>
            {#if !list.fields && !list.type_from}
            <div class="sb-row sb-row--indent">
                <Select
                    compact
                    label={t('Type')}
                    disabled={editor.readonly}
                    value={item.type}
                    options={list.types.map((type) => ({ value: type, label: typeLabel(socketType(type)) }))}
                    onchange={(o) => o && editor.updateItem(node, list.id, item.id, { type: o.value })}
                />
            </div>
            {/if}
        </div>
    {:else}
        <div class="sb-muted">{list.fields ? t('None. Use + to pick a field to change.') : list.numbered || list.menu ? t('None. Use + or Add {item} on the node.', { item: t.node(list.item_name) }) : list.output ? t('None. Use + or link out of the empty socket after the node’s outputs.') : t('None. Use + or link into the empty socket at the bottom of the node.')}</div>
    {/each}
</div>
