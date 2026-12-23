<!-- The Dashboard editor (docs/editors/dashboard/README.md): a dashboard's grid of workflow forms
     and area widgets (an editor in a widget) over its background. The header browses dashboards
     (New, Duplicate, Set as Home, Delete) and turns Edit mode on, where widgets are moved, resized,
     added from the toolbar (T, `DashboardTools.svelte`), Add (Shift+A, `DashboardAddMenu.svelte`)
     or the Resource Manager and set up in the sidebar (N), or wired in the Wiring view
     (`WiringView.svelte`). The sidebar's Editor Settings › View has the background, which is the
     dashboard's, not the area's. Home's area is one of these (docs/editors/dashboard/home.md). Its
     state is a DashboardView (dashboard-view.svelte.ts); a view-only one (a wall display's) has no
     Edit mode, and its sidebar only the parameters' values. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import Backdrop from '#lib/app/Backdrop.svelte';
    import type { AreaLeaf } from '#lib/app/layout.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import { browseMenu, headerMenus, keydown, placementItems } from './dashboard-menus.ts';
    import { DashboardView } from './dashboard-view.svelte.ts';
    import { dashboards, homeDashboard, loadDashboard, loadDashboards } from './dashboards.svelte.ts';
    import DashboardAddMenu from './DashboardAddMenu.svelte';
    import DashboardBackground from './DashboardBackground.svelte';
    import DashboardGrid from './DashboardGrid.svelte';
    import DashboardSettings from './DashboardSettings.svelte';
    import DashboardTools from './DashboardTools.svelte';
    import HomeChoice from './HomeChoice.svelte';
    import { nestViewOnly } from './area-widgets.svelte.ts';
    import { giveParams } from './params.svelte.ts';
    import PlacementPanel from './PlacementPanel.svelte';
    import WiringView from './WiringView.svelte';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const dv = new DashboardView(area);
    const { space } = dv;
    nestViewOnly(dv.view_only);

    $effect(() => {
        if (space.dashboard) void loadDashboard(space.dashboard);
    });

    // Its parameters' values here, for its placements (./params.svelte.ts).
    $effect(() => {
        if (dv.shown) giveParams(dv.shown.id, space.params ?? {});
    });

    const DASHBOARD_TAB = $derived({ value: 'dashboard', label: t('Dashboard'), icon: 'lucide:layout-dashboard' });

</script>

<svelte:window onkeydown={(e) => keydown(dv, e)} />

<AreaHeader {area} menus={() => headerMenus(dv)}>
    {#snippet centre()}
        <!-- Home doesn't list the dashboards (its sidebar's Home Shows chooses), and its name changes in the sidebar. -->
        <DataBlockSelector
            icon={dv.home || (dv.shown && homeDashboard() === dv.shown.key) ? 'lucide:house' : 'lucide:layout-dashboard'}
            noun={t('dashboard')}
            heading={t('Dashboards')}
            browser={dv.home || dv.view_only ? undefined : () => browseMenu(dv)}
            onbrowse={() => void loadDashboards()}
            name={dv.shown?.name}
            onrename={dv.home || dv.view_only ? undefined : (n) => dv.shown && dv.commitText(dv.shown, 'name', n, t('Rename Dashboard'))}
            onnew={dv.home || dv.view_only ? undefined : () => void dv.add()}
        />
    {/snippet}
    {#snippet right()}
        {#if dv.shown}
            {@const shown = dv.shown}
            {#if !dv.view_only}
                <Button size="xs" compact variant={space.edit ? 'solid' : 'ghost'} icon="lucide:pencil-ruler" tooltip={tip('Edit mode: move, resize, add and remove widgets ({key})', { key: t('E', null, 'key') })} onclick={() => dv.setEdit(!space.edit)}>{t('Edit')}</Button>
            {/if}
            {#if space.edit}
                <Button size="xs" compact variant={space.view === 'wiring' ? 'solid' : 'ghost'} icon="lucide:cable" aria_label={t('Wiring')} tooltip={tip('Wiring: the widgets as nodes, their wires as links')} onclick={() => (space.view = space.view === 'wiring' ? 'grid' : 'wiring')} />
            {/if}
            <Button size="xs" compact variant="ghost" icon="lucide:refresh-cw" aria_label={t('Refresh all')} tooltip={tip('Run every workflow form and widget again ({key})', { key: t('Ctrl+R', null, 'key') })} disabled={!shown.placements.length} onclick={() => dv.refreshAll(shown)} />
        {/if}
        <HeaderToggles
            toolbar={dv.view_only ? undefined : { shown: space.edit && space.toolbar, disabled: !space.edit, onclick: () => (space.toolbar = !space.toolbar), tooltip: tip('Toolbar ({key}), in Edit mode', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="db" role="presentation" onpointermove={(e) => { dv.pointer.x = e.clientX; dv.pointer.y = e.clientY; }}>
    {#if space.edit && space.toolbar && dv.shown}
        <EditorToolbar {area} width="14rem" label={t('Workflows, widgets and editors')}>
            <DashboardTools {dv} />
        </EditorToolbar>
    {/if}

    <div class="db-main">
        {#if dv.shown && space.edit && space.view === 'wiring'}
            {#key dv.shown.id}
                <WiringView {dv} dashboard={dv.shown} />
            {/key}
        {:else if dv.shown}
            {@const shown = dv.shown}
            <Backdrop {...dv.backdrop} />
            <div class="db-scroll nowheel">
                {#if shown.placements.length || space.edit}
                    <DashboardGrid
                        dashboard={shown}
                        host={area.id}
                        edit={space.edit}
                        selected={space.selected}
                        onselect={(id) => (space.selected = id)}
                        items={(p) => placementItems(dv, p)}
                        onplaced={dv.view_only ? undefined : (id) => dv.placed(id)}
                        revealed={dv.revealed}
                    />
                {:else}
                    <div class="db-empty">
                        <Icon icon="lucide:layout-dashboard" size="2rem" colour="var(--colour-text-tertiary)" />
                        <div>{t('Nothing on “{name}” yet.', { name: shown.name })}</div>
                        {#if !dv.view_only}
                            <div class="db-hint">{t('Turn on Edit and place workflows (each shows its inputs as a form, a Run button and its results), widgets of your own, or editors (Tasks, a Chat, the Info log…). Drag them from the toolbar or the Resource Manager.')}</div>
                            <Button size="sm" variant="outline" icon="lucide:pencil-ruler" onclick={() => dv.setEdit(true)}>{t('Edit')}</Button>
                        {/if}
                    </div>
                {/if}
            </div>
        {:else}
            <div class="db-empty">
                <Icon icon={dv.home ? 'lucide:house' : 'lucide:layout-dashboard'} size="2rem" colour="var(--colour-text-tertiary)" />
                {#if space.dashboard && dashboards.loaded && !dv.listed}
                    <div>{t('That dashboard is gone.')}</div>
                {:else if dv.home}
                    <div>{t('Home shows a dashboard of your choice.')}</div>
                {:else}
                    <div>{t('Choose a dashboard to show.')}</div>
                {/if}
                {#if dv.view_only && dv.home && !space.dashboard}
                    <div class="db-hint">{t('Choose it in Preferences › Interface › Home.')}</div>
                {:else if dv.view_only}
                    <!-- A wall shows the dashboard its address names, and makes none. -->
                {:else if dashboards.list.length}
                    <div class="db-choose">
                        {#each dashboards.list as d (d.id)}
                            <Button size="sm" variant="ghost" icon={d.icon || 'lucide:layout-dashboard'} onclick={() => dv.show(d.key)}>{d.name}</Button>
                        {/each}
                    </div>
                {:else if dashboards.loaded}
                    <div class="db-hint">{t('A dashboard is a grid of workflow forms, widgets and editors, with a picture behind them if you like.')}</div>
                {/if}
                {#if !dv.view_only}
                    <Button size="sm" variant="outline" icon="lucide:plus" onclick={() => void dv.add()}>{t('New Dashboard')}</Button>
                {/if}
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar
            {area}
            tabs={space.edit && dv.shown ? [{ value: 'widget', label: t('Widget'), icon: 'lucide:app-window-mac' }, DASHBOARD_TAB] : [DASHBOARD_TAB]}
            tab={dv.tab}
            ontab={(tab) => (space.tab = tab as 'widget' | 'dashboard')}
            onclose={() => (space.sidebar = false)}
            view={dv.shown && !dv.view_only ? dashboard_view : undefined}
            background={false}
        >
            {#if !dv.shown}
                <!-- A phone's Home shows what the desktop's chose, and chooses nothing. -->
                {#if dv.home && !dv.view_only}
                    <div class="db-side"><HomeChoice /></div>
                {:else}
                    <div class="esb-empty">{t('No dashboard shown.')}</div>
                {/if}
            {:else if dv.tab === 'dashboard'}
                {#key dv.shown.id}
                    <DashboardSettings {dv} shown={dv.shown} />
                {/key}
            {:else if dv.selected}
                {#key dv.selected.id}
                    <PlacementPanel dashboard={dv.shown} placement={dv.selected} select={(id) => dv.placed(id)} />
                {/key}
            {:else}
                <div class="esb-empty">{t('Click a widget to select it.')}</div>
            {/if}
        </EditorSidebar>
    {/if}

    {#if dv.add_menu}
        <DashboardAddMenu {dv} x={dv.add_menu.x} y={dv.add_menu.y} owner={dv.add_menu.owner} onclose={() => (dv.add_menu = null)} />
    {/if}

    {#snippet dashboard_view()}
        {#if dv.shown}
            <DashboardBackground {dv} shown={dv.shown} />
        {/if}
    {/snippet}
</div>

<style>

    .db {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .db-main {
        position:   relative;
        flex:       1;
        min-width:  0;
        overflow:   hidden;
    }

    .db-scroll {
        position:   absolute;
        inset:      0;
        overflow-y: auto;
        padding:    var(--space-sm);
    }

    .db-empty {
        position:        relative;
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        height:          100%;
        max-width:       28rem;
        margin:          0 auto;
        padding:         var(--space-md);
        text-align:      center;
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-xs);
    }

    .db-hint { color: var(--colour-text-tertiary); }

    .db-choose {
        display:         flex;
        flex-wrap:       wrap;
        justify-content: center;
        gap:             var(--space-2xs);
    }

    .db-side {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

</style>
