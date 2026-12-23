<!-- An area's Editor Type menu (docs/editors/window/area-header.md): the editor types in their
     groups (`editorMenu`, as Add Workspace's Editor tab lists them), every one shown at once in
     columns, as Blender's are, under a search, with what the one pointed at does beside them.
     The area's own is checked. -->
<script lang="ts">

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
    onpick={(item) => (item as MenuButtonItem).onclick?.()}
    {onclose}
>
    {#snippet details(item: PopupMenuItem | null, path: string)}
        <MenuDetails {item} {path} none={t('Point at an editor to see what it’s for.')} />
    {/snippet}
</MegaMenu>
