<!-- An area's Editor Type menu (docs/editors/window/area-header.md): the editor types in their
     groups (`editorMenu`, as Add Workspace's Editor tab lists them), every one shown at once in
     columns, as Blender's are, under a search, with what the one pointed at does beside them.
     The area's own is checked. -->
<script lang="ts">

    import { tick } from 'svelte';
    import MegaMenu from '#lib/components/MegaMenu.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import type { PopupMenuItem } from '#lib/components/popup-menu.ts';
    import MenuDetails from '#lib/components/MenuDetails.svelte';
    import { editorMenu } from './editor-groups.ts';
    import { setAreaType, type AreaLeaf } from './layout.svelte.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        area:    AreaLeaf;
        /** Where its top corner opens: under `owner`, the header's button. */
        x:       number;
        y:       number;
        owner:   HTMLElement;
        onclose: () => void;
    }

    let { area, x, y, owner, onclose }: Props = $props();

    // The editor picked has a header of its own, so the button that opened the menu goes with the
    // old one: focus goes to the new one's, once it's drawn (its code may still be loading).
    function pick(item: PopupMenuItem) {
        // Read first: picking closes the menu, and with it what these were passed from.
        const id = area.id;
        const old = owner;
        (item as MenuButtonItem).onclick?.();
        let frames = 120;
        const give = async () => {
            await tick();
            const at = document.activeElement;
            if (at && at !== document.body && at.isConnected) {
                if (frames-- > 0 && old.contains(at)) requestAnimationFrame(give);
                return;
            }
            const button = document.querySelector<HTMLElement>(`[data-area="${id}"] .ah > .ah-side:first-child button`);
            if (button && button !== old) button.focus({ preventScroll: true });
            else if (frames-- > 0) requestAnimationFrame(give);
        };
        void give();
    }

    // One submenu, so MegaMenu lays its groups out whole without tabs.
    const items = $derived<MenuButtonItem[]>([
        { id: 'editor', label: t('Editor'), children: editorMenu((e) => setAreaType(area.id, e.type), area.type) }
    ]);

</script>

<MegaMenu
    title={t('Editor Type')}
    {x}
    {y}
    corner
    {items}
    {owner}
    onpick={pick}
    {onclose}
>
    {#snippet details(item: PopupMenuItem | null, path: string)}
        <MenuDetails {item} {path} none={t('Point at an editor to see what it’s for.')} />
    {/snippet}
</MegaMenu>
