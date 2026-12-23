<!-- The Dashboard editor's toolbar (T), in Edit mode: what its Add menu offers (./dashboard-add.ts)
     as the Node Editor's toolbar lists it (#lib/app/AddList.svelte), a search over sections that
     fold, kept with the area: Widgets first, then workflows and the editors by their groups. Each
     is dragged onto the dashboard, or clicked to place it where there's room. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import AddList from '#lib/app/AddList.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { addItems, addSections, dragType } from './dashboard-add.ts';
    import type { DashboardView } from './dashboard-view.svelte.ts';

    interface Props {
        dv: DashboardView;
    }

    let { dv }: Props = $props();

    const sections = $derived(addSections(addItems(dv)));

</script>

<AddList
    {sections}
    closed={dv.space.closed}
    onfold={(key, closed) => { dv.space.closed = { ...dv.space.closed, [key]: closed }; }}
    icon="lucide:plus"
    onadd={(_, entry) => (entry as MenuButtonItem).onclick?.()}
    drag_type={dragType}
    drag_data={(_, entry) => entry.id}
    tooltip={(entry) => dragType('', entry)
        ? (entry.description ? tip('{description}\nClick to place it, or drag it onto the dashboard.', { description: entry.description }) : tip('Click to place it, or drag it onto the dashboard.'))
        : (entry.description ?? '')}
    search_label={t('Search')}
    empty={t('Nothing matches')}
/>
