<!-- Alt+Q's Quick Menu (docs/editors/preferences/interface.md#pies): the design system's pie round
     the pointer, the wedges of the editor type under it or Global's (`quick-menu.svelte.ts`), each
     where Preferences puts it; picking one runs its command, or in the Node Editor places its node
     where the pie opened. Drawn by the window. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import PieMenu from '#lib/components/PieMenu.svelte';
    import { quickEntries } from './quick-menu.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        x:       number;
        y:       number;
        area:    string | null;
        onclose: () => void;
    }

    let { x, y, area, onclose }: Props = $props();

    // Built as it opens, as a menu's items are, so a wedge picked doesn't move the others.
    const entries = untrack(() => quickEntries(area, { x, y }));
    const items = entries.map((e) => e?.item ?? null);

    function pick(id: string) {
        entries.find((e) => e?.item.id === id)?.run?.();
    }

</script>

<PieMenu {x} {y} {items} title={t('Quick Menu')} hold="KeyQ" onpick={(item) => pick(item.id)} {onclose}>
    {#snippet empty()}{t('Nothing here yet: right-click a menu item and choose Add to Quick Menu, or set it in Preferences › Interface › Pies')}{/snippet}
</PieMenu>
