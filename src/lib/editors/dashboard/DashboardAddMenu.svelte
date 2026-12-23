<!-- A dashboard's Add (docs/editors/dashboard/dashboards.md#layout), on Shift+A and the header's
     Add in Edit mode: Widgets, Workflows and Editors (./dashboard-add.ts) as a mega menu's tabs, as
     the Node Editor's is, with a search over all of them and what the one pointed at is beside
     them. Opens on the tab last shown. -->
<script lang="ts" module>

    /** The tab last shown, by id. */
    const last = { tab: '' };

</script>

<script lang="ts">

    import MegaMenu from '#lib/components/MegaMenu.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import type { PopupMenuItem } from '#lib/components/popup-menu.ts';
    import MenuDetails from '#lib/components/MenuDetails.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { addItems } from './dashboard-add.ts';
    import type { DashboardView } from './dashboard-view.svelte.ts';

    interface Props {
        dv:      DashboardView;
        /** Where it's centred, or its top corner under `owner`, the header's Add. */
        x:       number;
        y:       number;
        owner?:  HTMLElement;
        onclose: () => void;
    }

    let { dv, x, y, owner, onclose }: Props = $props();

    const items = $derived(addItems(dv));

</script>

<MegaMenu
    title={t('Add')}
    search_placeholder={t('Search…')}
    empty_label={t('Nothing matches')}
    {x}
    {y}
    corner={!!owner}
    {items}
    {owner}
    tab={last.tab}
    ontab={(id) => (last.tab = id)}
    onpick={(item) => (item as MenuButtonItem).onclick?.()}
    {onclose}
>
    {#snippet details(item: PopupMenuItem | null, path: string)}
        <MenuDetails {item} {path} none={t('Point at something to see what it is.')} />
    {/snippet}
</MegaMenu>
