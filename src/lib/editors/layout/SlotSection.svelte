<!-- The Component tab's Slot, for a Page's own component when the Page is drawn in a Web Template,
     or a Web Template's in its parent (docs/library/sites/building-a-site.md#slots): which of the
     template's slots it fills, Content (or the first) when it names none. A change is an undo step,
     for every selected one on the page itself. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import Select from '#lib/components/Select.svelte';
    import { pageTemplate } from '#lib/editors/sites/page-template.ts';
    import { findLayout, setSlot, type LayoutComponent, type LayoutInfo } from './layouts.svelte.ts';
    import { slotKey, slotOf, slotsIn } from './slots.ts';

    interface Props {
        widget: LayoutInfo;
        c:      LayoutComponent;
        /** The selected, by id: all of them on the page itself change. */
        chosen: string[];
    }

    let { widget, c, chosen }: Props = $props();

    const under = $derived(pageTemplate(widget));
    const tdef = $derived(under ? findLayout(under.key) : undefined);
    const slots = $derived(tdef?.type === 'web_template' ? slotsIn(tdef.components) : []);
    const options = $derived([
        ...slots.map((s) => ({ value: slotKey(s), label: s })),
        // One it names that the template hasn't: kept until it's changed, drawn in Content.
        ...(c.slot && !slots.some((s) => slotKey(s) === slotKey(c.slot)) ? [{ value: slotKey(c.slot), label: t('{name} (not in the template)', { name: c.slot }) }] : [])
    ]);
    const value = $derived(c.slot && !slots.some((s) => slotKey(s) === slotKey(c.slot)) ? slotKey(c.slot) : slotOf(c.slot, slots));

    function change(key: string) {
        const name = slots.find((s) => slotKey(s) === key) ?? null;
        const ids = chosen.includes(c.id) ? chosen : [c.id];
        void setSlot(widget, ids, name);
    }

</script>

{#if slots.length}
    <Select compact label={t('Slot')} {options} {value} tooltip={tip('The slot of its web template it fills; one naming none fills Content, or the first')}
        onchange={(o) => o && o.value !== value && change(o.value)} />
{/if}
