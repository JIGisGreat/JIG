<!-- A Link List's items edited as a list (docs/editors/layout-editor/components/links.md#links), as a
     List's are (#lib/graph/widgets/ListWidget.svelte): each a Label and a Link (./LinkField.svelte:
     a web address or a page of the site), added, removed and moved up or down. An item's other
     fields (Icon, Badge) are kept as they are; one that was text becomes a Label and a Link. -->
<script lang="ts">

    import { t } from '#lib/i18n/i18n.svelte.ts';
    import ListWidget from '#lib/graph/widgets/ListWidget.svelte';
    import LinkField from './LinkField.svelte';
    import { linkRows } from './link-rows.ts';

    interface Props {
        layout:  string;
        label:   string;
        value:   unknown;
        /** Typed, settling before it's kept. */
        ontype:  (items: unknown[]) => void;
        /** Added, removed, moved or picked, kept at once. */
        onpick:  (items: unknown[]) => void;
    }

    let { layout, label, value, ontype, onpick }: Props = $props();

    const fields = $derived([{ name: 'label', label: t('Label') }, { name: 'link', label: t('Link'), kind: 'link' as const }]);

</script>

<ListWidget {label} value={linkRows(value)} {fields} {ontype} {onpick}>
    {#snippet link(name, v, set)}
        <LinkField {layout} label={name} value={v} ontype={(x) => set(x, false)} onpick={(x) => set(x, true)} />
    {/snippet}
</ListWidget>
