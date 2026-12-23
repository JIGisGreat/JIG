<!-- Shift+A and the header's Add (docs/editors/node-editor/editing.md#placing-nodes): the engine's
     domains down the side, the one chosen laid out whole, the node pointed at described beside it,
     and type-to-search over every node. A mega menu where Blender's cascades: its domains are too
     big for submenus. Opens on the domain last shown. -->
<script lang="ts" module>

    /** The domain last shown, by id, as Blender opens a menu on the submenu last used. */
    const last = { tab: '' };

</script>

<script lang="ts">

    import MegaMenu from '#lib/components/MegaMenu.svelte';
    import AddMenuDetails from './AddMenuDetails.svelte';
    import { useEditor } from './context.ts';
    import { addItems, mapLeaves } from './add-items.ts';
    import { nodeIcon } from './icons.ts';
    import { nodeDef } from './registry.svelte.ts';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** Screen position the menu is centred on, or opens under from the header's Add. */
        x:       number;
        y:       number;
        /** The header's button that opened it, if one did. */
        owner?:  HTMLElement;
        /** Gets a node type id, or `group:<definition id>` for an existing group. */
        onpick:  (type: string) => void;
        onclose: () => void;
    }

    let { x, y, owner, onpick, onclose }: Props = $props();

    const editor = useEditor();
    // Each node with its header's icon, as it'll look placed.
    const items = $derived(mapLeaves(addItems(editor), (leaf) => {
        const def = leaf.icon ? undefined : nodeDef(leaf.id);
        return def ? { ...leaf, icon: nodeIcon(def) } : leaf;
    }));

    /** A node picked, or an item of one's right-click menu, which does its own. */
    const picked = (item: MenuButtonItem) => (item.onclick ? item.onclick() : onpick(item.id));

</script>

<MegaMenu
    title={t('Add')}
    search_placeholder={t('Search nodes…')}
    empty_label={t('No matching nodes')}
    {x}
    {y}
    corner={!!owner}
    {items}
    {owner}
    tab={last.tab}
    ontab={(id) => (last.tab = id)}
    onpick={picked}
    {onclose}
>
    {#snippet details(item, path)}<AddMenuDetails {item} {path} />{/snippet}
</MegaMenu>
