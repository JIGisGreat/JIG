<!-- The Layout Editor (docs/editors/layout-editor/the-editor.md): the component tree in the
     toolbar (T), the layout live in the middle (a widget at its placed size, ./WidgetFrame.svelte; a
     page sized or flowing at a width, ./PageCanvas.svelte, a Layout's with its strip, ./PageStrip.svelte;
     a Page in its template, ./SlottedCanvas.svelte), its data sources run as on a dashboard, and the
     sidebar (N): the selected Component, the Data sources and the Layout. In Edit mode clicking
     selects (app/picking.svelte.ts); off, the controls work. -->
<script lang="ts">

    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { pushBack } from '#lib/app/open-editor.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar, { type SidebarTab } from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { typing } from '#lib/app/undo.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { refreshLibrary } from '#lib/editors/assets/library.svelte.ts';
    import { refreshSaved } from '#lib/graph/workflow.svelte.ts';
    import { webTemplateAbout } from '#lib/editors/sites/site-words.ts';
    import type { LayoutType } from './layout-types.ts';
    import { ComponentSelection } from './component-selection.svelte.ts';
    import { layoutBrowser } from './layout-browser.ts';
    import { layoutItems } from './layout-menu.ts';
    import { pageItems } from './page-menu.ts';
    import { setWidth, widthChoices, widthItems, sideItems, zoomItems, zoomKey, type Zoomable } from './page-view.ts';
    import { previewWidth } from './flow-view.ts';
    import ComponentPanel from './ComponentPanel.svelte';
    import ComponentTree from './ComponentTree.svelte';
    import DataPanel from './DataPanel.svelte';
    import LayoutEmpty from './LayoutEmpty.svelte';
    import LayoutPanel from './LayoutPanel.svelte';
    import PageBar from './PageBar.svelte';
    import PageCanvas from './PageCanvas.svelte';
    import PageStrip from './PageStrip.svelte';
    import SlottedCanvas from './SlottedCanvas.svelte';
    import { pageTemplate } from '#lib/editors/sites/page-template.ts';
    import { loadSites, sites } from '#lib/editors/sites/sites.svelte.ts';
    import Present from './Present.svelte';
    import WidgetFrame from './WidgetFrame.svelte';
    import { nudgeComponents, placeBoxes } from './place-edits.ts';
    import {
        createOfType, editedLayout, findLayout, isWidget, loadLayoutDoc, loadLayouts, previewStarter, showLayout, updateLayout, layoutDraft, layoutId, WidgetInstance, layouts, layoutSpace, type LayoutDoc, type LayoutInfo,
        type LayoutTab
    } from './layouts.svelte.ts';
    import { untrack } from 'svelte';
    import { findDraft, flushEdits } from '#lib/app/drafts.svelte.ts';
    import { onSave } from '#lib/app/saving.svelte.ts';
    import { hasSources } from './nesting.ts';
    import { overlayOpen } from '#lib/utils/overlay_open.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = layoutSpace(area);

    void loadLayouts();
    void refreshLibrary();
    void refreshSaved();

    $effect(() => {
        if (space.layout) void loadLayoutDoc(space.layout);
    });

    // It's edited as a draft, saved by hand (docs/editors/window/saving-and-undo.md#saving), which follows the
    // engine's version while it has nothing unsaved. Dashboards show the saved one meanwhile.
    const saved = $derived(space.layout ? layouts.full[layoutId(space.layout)] : undefined);
    $effect(() => {
        const w = saved;
        if (w) untrack(() => layoutDraft(w));
    });
    const draft = $derived(space.layout ? findDraft<LayoutDoc>(space.layout) : undefined);
    const shown = $derived(saved && draft ? editedLayout(saved, draft) : undefined);
    const listed = $derived(findLayout(space.layout));
    const drawable = $derived(!!shown);

    // A Layout's page shown, its components what's edited (`onPage`, docs/editors/layout-editor/pages.md#pages).
    const pageAt = $derived(shown?.type === 'layout' ? Math.max(0, shown.pages.findIndex((p) => p.id === space.page)) : -1);
    const onPage = $derived(pageAt >= 0 ? shown?.pages[pageAt] : undefined);
    const view = $derived(shown && onPage ? { ...shown, components: onPage.components, onPage: onPage.id } : shown);
    const selected = $derived(view?.components.find((c) => c.id === space.selected));

    // Its pages' Document Templates, drawn under them as they're saved, by key; their data sources
    // don't run here. One deleted, or not a template, draws nothing.
    const templateKeys = $derived([...new Set((shown?.pages ?? []).map((p) => p.template).filter((k): k is string => !!k))].join('\n'));
    $effect(() => {
        for (const k of templateKeys.split('\n')) if (k) void loadLayoutDoc(k);
    });
    const templates = $derived.by(() => {
        const out: Record<string, WidgetInstance> = {};
        for (const k of templateKeys.split('\n').filter(Boolean)) {
            const def = () => {
                const got = layouts.full[layoutId(k)];
                return got?.type === 'page_template' ? got : undefined;
            };
            out[k] = new WidgetInstance(def, () => ({}), `layout:${untrack(() => shownId)}/template/${k}`, () => previewStarter(def()!), [], true);
        }
        return out;
    });
    let canvas = $state<PageCanvas>();
    let slotted = $state<SlottedCanvas>();

    // A Page drawn in its Web Template, its own or its site's (docs/library/sites/building-a-site.md#slots).
    const web = $derived(pageTemplate(shown));
    // A page zooms; one that flows is previewed at a width too (docs/editors/layout-editor/web-pages.md#widths-and-zoom).
    const paged = $derived(!!shown && !isWidget(shown));
    const flows = $derived(paged && !view?.page);
    const zoomer = $derived<Zoomable | undefined>(paged ? (web ? slotted : canvas) : undefined);
    const width = $derived(previewWidth(space.width));
    $effect(() => void ((shown?.type === 'page' || shown?.type === 'web_template') && !sites.loaded && loadSites()));

    // Presenting its pages (docs/editors/layout-editor/pages.md#presenting), with the presenter window or not.
    let presenting = $state<{ notes: boolean } | null>(null);
    const presentable = $derived(!!(onPage && shown?.page));

    // svelte-ignore state_referenced_locally
    const sel = new ComponentSelection(space, () => view, (id) => select(id));

    $effect(() => onSave(area.id, () => void draft?.save()));

    // The canvas's runs and controls are the widget's own, apart from any dashboard's, and run
    // what's being built; a web template's empty values show samples (`WidgetInstance.samples`).
    const shownId = $derived(shown?.id);
    const inst = $derived(
        shownId
            ? new WidgetInstance(
                () => shown,
                () => ({}),
                `layout:${shownId}`,
                () => previewStarter(shown!), [], false, true
            )
            : null
    );

    // ── Actions ──────────────────────────────────────────────────────────────

    function show(key: string | null) {
        flushEdits(space.layout); space.layout = key;
        space.selected = null;
        space.page = null;
    }

    /** Show the page `by` before or after this one. */
    function turn(by: number) {
        const next = shown?.pages[pageAt + by];
        if (!next) return;
        sel.none();
        space.page = next.id;
    }

    /** A new layout shown here, with Back to the one shown before. */
    async function add(type: LayoutType = 'widget') {
        const made = await createOfType(type);
        if (!made) return;
        if (space.layout) pushBack(area, findLayout(space.layout)?.name);
        show(made.key);
        space.edit = true;
    }

    function select(id: string | null) {
        space.selected = id;
        if (id) space.tab = 'component';
    }

    // ── Menus ────────────────────────────────────────────────────────────────

    /** Blender's ID browser, as a mega menu (`layoutBrowser`). */
    const browse_menu = () => layoutBrowser(layouts.list, space.layout, show, row_items, new_items());

    const new_items = (): MenuButtonItem[] => [
        { id: 'new', label: t('New Widget'), icon: 'lucide:plus', onclick: () => void add() },
        { id: 'new-layout', label: t('New Layout'), icon: 'lucide:presentation', description: tip('Pages of one size, a deck’s slides or a brochure’s'), onclick: () => void add('layout') },
        { id: 'new-document-template', label: t('New Document Template'), icon: 'lucide:panels-top-left', description: tip('What a Layout’s pages are based on, drawn under them: a background, a header, page numbers'), onclick: () => void add('page_template') },
        { id: 'new-page', label: t('New Page'), icon: 'lucide:file', description: tip('A page of a site, published for people outside JIG to read'), onclick: () => void add('page') },
        { id: 'new-web-template', label: t('New Web Template'), icon: 'lucide:layout-template', description: webTemplateAbout(), onclick: () => void add('web_template') }
    ];

    function layout_items(): MenuButtonItem[] {
        return [
            ...new_items(),
            { id: 'save', label: t('Save'), icon: 'lucide:save', keys: t('Ctrl+S', null, 'key'), separator: true, disabled: !draft?.dirty, onclick: () => void draft?.save() },
            { id: 'revert', label: t('Revert'), icon: 'lucide:undo-dot', description: tip('Drop its unsaved changes'), disabled: !draft?.dirty, onclick: () => draft?.revert() },
            { id: 'close', label: t('Close'), icon: 'lucide:x', disabled: !space.layout, description: tip('Show no layout here; unsaved changes are kept'), onclick: () => show(null) },
            ...row_items(shown).map((i, n) => (n === 0 ? { ...i, separator: true } : i))
        ];
    }

    /** What acts on one layout: the Layout menu's for the one shown, and the browser's
        right-click for any. */
    const row_items = (w: LayoutInfo | undefined): MenuButtonItem[] =>
        layoutItems(w, { duplicated: (made) => show(made.key), deleted: (x) => { if (space.layout === x.key) space.layout = null; } });

    const view_items = (): MenuButtonItem[] => [
        { id: 'edit', label: t('Edit Mode'), keys: t('E', null, 'key'), checked: space.edit, disabled: !drawable, description: tip('Click to select components; off, the controls work'), onclick: () => (space.edit = !space.edit) },
        { id: 'refresh', label: t('Refresh'), icon: 'lucide:refresh-cw', keys: t('Ctrl+R', null, 'key'), disabled: !hasSources(shown), onclick: () => inst?.refresh() },
        ...(paged ? zoomItems(zoomer, flows) : []),
        ...(flows ? widthItems(space) : []), ...sideItems(shown),
        ...(presentable ? [
            { id: 'present', label: t('Present'), icon: 'lucide:presentation', separator: true, description: tip('Its pages full screen, from the one shown'), onclick: () => (presenting = { notes: false }) },
            { id: 'present-notes', label: t('Present with Notes'), icon: 'lucide:notebook-text', description: tip('With the notes and the next page in a second window'), onclick: () => (presenting = { notes: true }) }
        ] : []),
        ...(onPage ? [{ id: 'strip', label: t('Page Strip'), separator: true, checked: space.strip !== false, onclick: () => (space.strip = space.strip === false) }] : []),
        { id: 'toolbar', label: t('Toolbar'), keys: t('T', null, 'key'), separator: !onPage, checked: space.toolbar, onclick: () => (space.toolbar = !space.toolbar) },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) },
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    /** A Layout's page shown, what its right-click in the strip offers, there with the strip hidden. */
    function page_menu() {
        const w = shown, id = onPage?.id;
        if (!w || !id) return [];
        return [{ id: 'page', label: t('Page'), items: () => pageItems(w, id, id, (made) => { sel.none(); space.page = made; }) }];
    }

    const menus = () => [
        { id: 'layout', label: t('Layout'), items: layout_items },
        { id: 'view', label: t('View'), items: view_items },
        ...page_menu(),
        { id: 'add', label: t('Add'), items: () => sel.addItems(), searchable: true, disabled: !drawable }
    ];

    // ── Keys ─────────────────────────────────────────────────────────────────

    let pointer = { x: 0, y: 0 };

    function keydown(e: KeyboardEvent) {
        if (presenting || layout.hovered !== area.id || typing(e)) return;
        const key = e.key.toLowerCase();
        if (e.altKey) {
            // Alt+A selects nothing, as Blender's canvases have it, so Add puts the next at the top;
            // Alt+H shows what's hidden, as Blender's does.
            if ((key !== 'a' && key !== 'h') || !space.edit) return;
            if (key === 'a') sel.none(); else sel.hide(true);
        } else if ((e.ctrlKey || e.metaKey) && key === 'r' && !e.shiftKey) inst?.refresh();
        else if (e.ctrlKey || e.metaKey) return;
        else if (e.key.startsWith('Arrow') && space.edit && view?.page && !e.altKey) {
            // Nudged a pixel, ten with Shift; a run of presses is one undo step.
            const by = e.shiftKey ? 10 : 1;
            const [dx, dy] = { ArrowLeft: [-by, 0], ArrowRight: [by, 0], ArrowUp: [0, -by], ArrowDown: [0, by] }[e.key] ?? [0, 0];
            if (!nudgeComponents(view, sel.pk.chosen, dx, dy)) return;
        }
        else if (key === 'a' && e.shiftKey && drawable) openContextMenu(pointer.x, pointer.y, sel.addItems(), t('Add'), true);
        else if (key === 'd' && e.shiftKey && space.edit) void sel.duplicate();
        else if (e.shiftKey) return;
        else if (key === 'e' && drawable) space.edit = !space.edit;
        else if (key === 'a' && drawable && space.edit) sel.pk.selectAll(true);
        else if (key === 'n') space.sidebar = !space.sidebar;
        else if (key === 't') space.toolbar = !space.toolbar;
        else if ((e.key === 'PageUp' || e.key === 'PageDown') && onPage) turn(e.key === 'PageUp' ? -1 : 1);
        else if ((key === 'x' || key === 'delete') && space.edit) sel.remove();
        else if (key === 'h' && space.edit) sel.hide(false);
        else if (key === 'escape' && space.selected && !overlayOpen()) sel.none();
        else if (!paged || !zoomKey(key, zoomer)) return;
        e.preventDefault();
    }

    const TABS: (SidebarTab & { value: LayoutTab })[] = $derived([{ value: 'component', label: t('Component'), icon: 'lucide:square-mouse-pointer' }, { value: 'data', label: t('Data'), icon: 'lucide:database' }, { value: 'layout', label: t('Layout'), icon: 'lucide:app-window' }]);

</script>

<svelte:window onkeydown={keydown} onpointermove={(e) => { if (layout.hovered === area.id) pointer = { x: e.clientX, y: e.clientY }; }} />

<AreaHeader {area} {menus}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:app-window"
            noun={t('layout')}
            heading={t('Layouts')}
            browser={browse_menu}
            onbrowse={() => void loadLayouts()}
            name={shown?.name}
            onrename={(n) => shown && void updateLayout(shown, { name: n }, t('Rename Layout'))}
            dirty={draft?.dirty}
            onsave={() => void draft?.save()}
            onnew={() => void add()}
            onclose={() => show(null)}
            close_title={tip('Close this layout: unsaved changes are kept')}
        />
    {/snippet}
    {#snippet right()}
        {#if flows}
            <SegmentedControl compact icon_only aria_label={t('Width')} options={widthChoices()} value={width ?? 'area'} onchange={(v) => setWidth(space, v)} />
        {/if}
        {#if drawable && shown}
            <Button size="xs" compact variant={space.edit ? 'solid' : 'ghost'} icon="lucide:pencil-ruler" tooltip={tip('Edit mode: click to select components; off, the controls work ({key})', { key: t('E', null, 'key') })} onclick={() => (space.edit = !space.edit)}>{t('Edit')}</Button>
            {#if presentable}
                <Button size="xs" compact variant="ghost" icon="lucide:presentation" tooltip={tip('Show its pages full screen, from the one shown; the View menu has them with the notes')} onclick={() => (presenting = { notes: false })}>{t('Present')}</Button>
            {/if}
            <Button size="xs" compact variant="ghost" icon="lucide:refresh-cw" aria_label={t('Refresh')} tooltip={tip('Run every data source again ({key})', { key: t('Ctrl+R', null, 'key') })} disabled={!hasSources(shown)} onclick={() => inst?.refresh()} />
        {/if}
        <HeaderToggles
            toolbar={{ shown: space.toolbar, onclick: () => (space.toolbar = !space.toolbar), tooltip: tip('Toolbar: the components ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="we">
    {#if space.toolbar && shown && drawable}
        <EditorToolbar {area} width="15rem" label={t('Components')}>
            <ComponentTree widget={view ?? shown} {sel} />
        </EditorToolbar>
    {/if}

    <div class="we-main">
        <div class="we-canvas">
            {#if view && shown && inst && isWidget(shown)}
                <WidgetFrame w={view} {inst} edit={space.edit} marked={sel.pk.marked} onselect={(id, e) => (id ? sel.click(e, id) : sel.none())} onmenu={(e, id) => sel.menu(e, id)} />
            {:else if view && shown && inst && web}
                <SlottedCanvas {inst} w={view} template={web.key} own={web.own} edit={space.edit} marked={sel.pk.marked}
                    onselect={(id, e) => (id ? sel.click(e, id) : sel.none())} onmenu={(e, id) => sel.menu(e, id)}
                    onslot={(name) => (sel.slot = name)} onopen={(k) => void showLayout(k)}
                    bind:this={slotted} {width} zoom={space.flow_zoom ?? null} onzoom={(z) => (space.flow_zoom = z)} />
            {:else if view && shown && inst}
                {#key `${shown.id}/${onPage?.id ?? ''}`}
                    <PageCanvas bind:this={canvas} {inst} w={view} size={view.page}
                        template={onPage?.template ? templates[onPage.template] : undefined}
                        number={pageAt + 1} count={shown.pages.length || 1} edit={space.edit} marked={sel.pk.marked}
                        zoom={(view.page ? space.zoom : space.flow_zoom) ?? null}
                        {width}
                        onzoom={(z) => { if (view.page) space.zoom = z; else space.flow_zoom = z; }}
                        onselect={(id, e) => (id ? sel.click(e, id) : sel.none())}
                        onmenu={(e, id) => sel.menu(e, id)}
                        onplace={(boxes, name) => void placeBoxes(view, boxes, name)}
                    />
                {/key}
                {#if view.page || onPage}
                    <PageBar size={view.page} at={onPage ? pageAt : -1} count={shown.pages.length} onturn={turn} />
                {/if}
                {#if presenting && shown.page}
                    <Present w={shown} size={shown.page} {inst} {templates} start={pageAt} notes={presenting.notes} onstop={(id) => { presenting = null; if (id) space.page = id; }} />
                {/if}
            {:else}
                <LayoutEmpty gone={!!space.layout && layouts.loaded && !listed} onshow={show} onadd={(type) => void add(type)} />
            {/if}
        </div>
        {#if shown && inst && onPage && space.strip !== false}
            <PageStrip w={shown} {inst} {templates} current={onPage.id} onshow={(id) => { sel.none(); space.page = id; }} />
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar
            {area}
            width="22rem"
            tabs={drawable ? TABS : []}
            tab={space.tab}
            ontab={(tab) => (space.tab = tab as LayoutTab)}
            onclose={() => (space.sidebar = false)}
        >
            {#if !view || !inst}
                <div class="esb-empty">{t('No layout shown.')}</div>
            {:else if space.tab === 'data'}
                <DataPanel widget={view} {inst} />
            {:else if space.tab === 'layout'}
                <LayoutPanel widget={view} />
            {:else if selected}
                {#key selected.id}
                    <ComponentPanel widget={view} c={selected} chosen={sel.pk.chosen} ondata={() => (space.tab = 'data')} />
                {/key}
            {:else}
                <div class="esb-empty">{space.edit ? t('Click a component, on the canvas or in the toolbar, to select it.') : t('Turn on Edit and click a component to select it.')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>

<style>

    .we {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .we-main {
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        overflow:       hidden;
    }

    .we-canvas {
        position:   relative;
        flex:       1;
        min-height: 0;
    }

</style>
