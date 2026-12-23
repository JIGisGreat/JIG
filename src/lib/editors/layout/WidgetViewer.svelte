<!-- A Widget area (docs/editors/layout-editor/the-editor.md#a-widget-area), editor type
     `widgetview`: one widget, shown and working, filling the area, without a dashboard around it,
     as an agent takes a node without a workflow around it. Its parameters' values are the area's,
     set in the sidebar; its controls and runs are the area's for the session. Building it is the
     Widget Editor's. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';

    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';

    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { isWidgetArea, layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { ASSET_DRAG_TYPE } from '#lib/editors/assets/library.svelte.ts';
    import { interfaceInput } from '#lib/graph/registry.svelte.ts';
    import SocketWidget from '#lib/graph/SocketWidget.svelte';
    import { layoutBrowser } from './layout-browser.ts';
    import { layoutItems } from './layout-menu.ts';
    import WidgetView from './WidgetView.svelte';
    import { hasSources } from './nesting.ts';
    import {
        createLayout, findLayout, isWidget, loadLayouts, previewStarter, showLayout, LAYOUT_PREFIX, placeableLayout, WidgetInstance, layouts, widgetViewSpace
    } from './layouts.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = widgetViewSpace(area);

    void loadLayouts();

    // It shows widgets: a layout of another type is named, not drawn.
    const found = $derived(findLayout(space.widget));
    const shown = $derived(found && isWidget(found) ? found : undefined);

    // Its controls and runs are this area's: another area showing the same widget is apart.
    // svelte-ignore state_referenced_locally
    const inst = new WidgetInstance(
        () => findLayout(space.widget),
        () => space.values,
        `area:${area.id}`,
        () => previewStarter(findLayout(space.widget)!)
    );

    function show(key: string) {
        if (space.widget !== key) space.values = {};
        space.widget = key;
    }

    async function add() {
        const made = await createLayout();
        if (!made) return;
        show(made.key);
        void showLayout(made.key, true);
    }

    // ── Menus ────────────────────────────────────────────────────────────────

    /** Blender's ID browser, as a mega menu: the Layout Editor's, of widgets alone. */
    // A wall display has no Layout Editor to open one in or build a new one with.
    const browse_menu = () => layoutBrowser(layouts.list.filter(isWidget), space.widget, show, (w) => [
        ...(onWall() ? [] : [{ id: 'edit', label: t('Open in Layout Editor'), icon: 'lucide:pencil-ruler', onclick: () => void showLayout(w.key) }]),
        ...layoutItems(w, { duplicated: (made) => show(made.key), deleted: (x) => { if (space.widget === x.key) space.widget = null; } }).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
    ], onWall() ? [] : [
        { id: 'new', label: t('New Widget'), icon: 'lucide:plus', description: tip('Make one, show it here and build it in the Layout Editor'), onclick: () => void add() }
    ]);

    const view_items = (): MenuButtonItem[] => [
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', keys: t('Ctrl+R', null, 'key'), disabled: !hasSources(shown), onclick: () => inst.refresh() },
        ...(onWall() ? [] : [{ id: 'edit', label: t('Open in Layout Editor'), icon: 'lucide:pencil-ruler', disabled: !shown, onclick: () => shown && void showLayout(shown.key) }]),
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), separator: true, checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        // A widget on a canvas has no area options: its window's bar has them.
        ...(isWidgetArea(area.id) ? [] : [{ id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }])
    ];

    const menus = () => [{ id: 'view', label: t('View'), items: view_items }];

    // ── Keys and drops ───────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || typing(e) || e.altKey || e.shiftKey) return;
        const key = e.key.toLowerCase();
        if ((e.ctrlKey || e.metaKey) && key === 'r') inst.refresh();
        else if (e.ctrlKey || e.metaKey) return;
        else if (key === 'n') space.sidebar = !space.sidebar;
        else return;
        e.preventDefault();
    }

    // A widget dragged in from the Resource Manager is shown.
    let over = $state(false);

    function dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes(ASSET_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'link';
        over = true;
    }

    function drop(e: DragEvent) {
        over = false;
        const key = e.dataTransfer?.getData(ASSET_DRAG_TYPE);
        if (!key?.startsWith(LAYOUT_PREFIX)) return;
        e.preventDefault();
        if (placeableLayout(key)) show(key);
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} {menus}>
    {#snippet centre()}
        <DataBlockSelector
            icon={shown?.icon || 'lucide:app-window'}
            noun={t('widget')}
            heading={t('Widgets')}
            browser={browse_menu}
            onbrowse={() => void loadLayouts()}
            name={shown?.name}
            tooltip={shown ? shown.description || shown.name : undefined}
        />
    {/snippet}
    {#snippet right()}
        {#if shown}
            {#if !onWall()}<Button size="xs" compact variant="ghost" icon="lucide:pencil-ruler" aria_label={t('Open in Layout Editor')} tooltip={tip('Open it in the Layout Editor')} onclick={() => void showLayout(shown.key)} />{/if}
            <Button size="xs" compact variant="ghost" icon="lucide:refresh-cw" aria_label={t('Refresh')} tooltip={tip('Run its data sources again ({key})', { key: t('Ctrl+R', null, 'key') })} disabled={!hasSources(shown)} onclick={() => inst.refresh()} />
        {/if}
        <HeaderToggles sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar), tooltip: tip('Sidebar: its parameters ({key})', { key: t('N', null, 'key') }) }} />
    {/snippet}
</AreaHeader>

<div class="wvw">
    <div
        class="wvw-main"
        class:is-over={over}
        role="presentation"
        ondragover={dragover}
        ondragleave={() => (over = false)}
        ondrop={drop}
    >
        {#if shown}
            <div class="wvw-scroll nowheel">
                <WidgetView {inst} />
            </div>
        {:else}
            <div class="wvw-empty">
                <Icon icon="lucide:app-window" size="2rem" colour="var(--colour-text-tertiary)" />
                {#if found}
                    <div>{t('“{name}” isn’t a widget: a Widget area shows widgets.', { name: found.name })}</div>
                {:else if space.widget && layouts.loaded}
                    <div>{t('That widget is gone.')}</div>
                {:else}
                    <div>{t('Choose a widget to show, or drag one in from the Resource Manager.')}</div>
                {/if}
                {#if layouts.list.some(isWidget)}
                    <div class="wvw-choose">
                        {#each layouts.list.filter(isWidget) as w (w.id)}
                            <Button size="sm" variant="ghost" icon={w.icon || 'lucide:app-window'} onclick={() => show(w.key)}>{w.name}</Button>
                        {/each}
                    </div>
                {/if}
                {#if !onWall()}<Button size="sm" variant="outline" icon="lucide:plus" onclick={() => void add()}>{t('New Widget')}</Button>{/if}
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar
            {area}
            tabs={shown ? [{ value: 'widget', label: t('Widget'), icon: 'lucide:app-window-mac' }] : []}
            tab="widget"
            onclose={() => (space.sidebar = false)}
        >
            {#if !shown}
                <div class="esb-empty">{t('No widget shown.')}</div>
            {:else}
                <div class="wvw-side">
                    {#if shown.description}<div class="wvw-muted">{shown.description}</div>{/if}
                    {#each shown.parameters as prm (prm.id)}
                        {@const socket = interfaceInput({ id: prm.id, name: prm.name, type: prm.type, default: prm.default, description: prm.description }, { fields: prm.fields })}
                        <div data-tooltip={prm.description || undefined}>
                            <SocketWidget {socket} value={space.values[prm.id] ?? prm.default} onchange={(v) => { space.values[prm.id] = v; }} />
                        </div>
                    {:else}
                        <div class="wvw-muted">{t('It has no parameters to set.')}</div>
                    {/each}
                    {#if !onWall()}
                        <div>
                            <Button size="xs" compact variant="ghost" icon="lucide:pencil-ruler" onclick={() => void showLayout(shown.key)}>{t('Open in Layout Editor')}</Button>
                        </div>
                    {/if}
                </div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

<style>

    .wvw {
        display:    flex;
        flex:       1;
        min-height: 0;
    }


    .wvw-main {
        position:  relative;
        flex:      1;
        min-width: 0;
        overflow:  hidden;
    }

    .wvw-main.is-over { box-shadow: inset 0 0 0 var(--border-width-md) var(--colour-accent); }

    /* The widget pads itself, on its own background. */
    .wvw-scroll {
        position:       absolute;
        inset:          0;
        display:        flex;
        flex-direction: column;
        overflow-y:     auto;
    }

    .wvw-empty {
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

    .wvw-choose {
        display:         flex;
        flex-wrap:       wrap;
        justify-content: center;
        gap:             var(--space-2xs);
    }

    .wvw-side {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .wvw-muted { color: var(--colour-text-tertiary); }

</style>
