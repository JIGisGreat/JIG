<!-- The 3D Viewer (docs/editors/3d-viewer.md), Blender's 3D Viewport for looking: a 3D file, a run's
     geometry result picked in the header, or the geometry a Preview showed last while it follows
     them. The body is `View3DCanvas.svelte`, loaded with three.js only once there's something to
     draw; getting around is `navigation.svelte.ts` with its gizmo `NavGizmo.svelte`, the sidebar's
     tabs `View3DSidebar.svelte`, the menus `view3d-menus.ts`. 3D files dropped from a File
     Browser open here. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { locale, rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { onDataChange, report } from '#lib/app/engine.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import { canvasZoom, counterScale } from '#lib/app/canvas/zoom.svelte.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import ProgressBar from '#lib/components/ProgressBar.svelte';
    import SegmentedControl from '#lib/components/SegmentedControl.svelte';
    import ViewTransformPanel from '#lib/colour/ViewTransformPanel.svelte';
    import { chooseFile } from '../files/file-dialog.svelte.ts';
    import { FILE_DRAG_TYPE, baseName, parent, canShowInFileBrowser, showInFileBrowser } from '../files/files.svelte.ts';
    import { Navigation } from './navigation.svelte.ts';
    import NavGizmo from './NavGizmo.svelte';
    import type { ModelInfo, SceneApi } from './scene-model.ts';
    import { isMaterial, viewRef } from '#lib/graph/preview-summary.ts';
    import View3DSidebar from './View3DSidebar.svelte';
    import { Pointer, viewKey } from './view3d-input.ts';
    import { browseMenu, colourItems, geometryMenu, overlayItems, selectMenu, shadingChoices, viewMenu, type Viewer } from './view3d-menus.ts';
    import { describe, GEOMETRY_EXTENSIONS, isGeometryPath, remember, shownIn, showViewable, view3dSpace, type GeometryInfo, type Opened, type Shading } from './view3d-space.svelte.ts';
    import { axisView, type Vec3 } from './view3d-view.ts';
    import { viewLabel } from './view-label.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = view3dSpace(area);
    // svelte-ignore state_referenced_locally
    const nav = new Navigation(space);
    const shown = $derived(shownIn(space));
    /** A material is shown, on the preview sphere: the browser is headed for it. */
    const material = $derived(isMaterial(shown.geometry));
    const api: SceneApi = {};

    let model = $state.raw<ModelInfo | null>(null);
    let info = $state<GeometryInfo | null>(null);
    let error = $state('');
    /** How often the file shown has changed on disk, so it's read again. */
    let changes = $state(0);

    // Something else shown: nothing drawn or known of it yet, framed once it's drawn.
    $effect(() => {
        void shown.value;
        untrack(() => {
            model = null;
            error = '';
            if (!space.pose) nav.reset();
        });
    });

    // What it is, for the sidebar and Statistics.
    $effect(() => {
        const value = shown.value;
        const path = shown.path;
        void changes;
        info = null;
        if (!value) return;
        if (path) untrack(() => remember({ path, geometry: null, from: space.from }));
        let gone = false;
        void describe(value).then((got) => { if (!gone) info = got; });
        return () => { gone = true; };
    });

    $effect(() => watchShown(shown.path ? [shown.path] : []));

    $effect(() => onDataChange((c) => {
        if (shown.path && (c.what === '*' || (c.what === 'files' && c.paths?.includes(shown.path)))) changes++;
    }));

    $effect(() => () => nav.flush());

    function drawn(got: ModelInfo | null) {
        model = got;
        error = '';
        if (!got) return;
        space.selected = space.selected.filter((i) => i < got.parts.length);
        if (nav.unframed) nav.frame(got.min, got.max, false);
    }

    // ── Acting on it ─────────────────────────────────────────────────────────

    function ask_open() {
        chooseFile({
            title: t('Open Geometry'),
            action: t('Open'),
            action_icon: 'lucide:folder-open',
            mode: 'open',
            extensions: GEOMETRY_EXTENSIONS,
            start: (space.path && parent(space.path)) || undefined,
            onpick: (path) => showViewable(area, { path, geometry: null, from: { name: baseName(path) } })
        });
    }

    function close() {
        space.path = null;
        space.geometry = null;
        space.from = null;
        space.follow = false;
        space.pose = null;
        space.selected = [];
    }

    function frameSelected() {
        if (!model) return;
        const boxes = space.selected.map((i) => model!.parts[i]).filter(Boolean);
        if (!boxes.length) return frameAll();
        // Reduced, not spread: a file's parts can be more than a call takes arguments.
        const min = [0, 1, 2].map((k) => boxes.reduce((m, b) => Math.min(m, b.min[k]), Infinity)) as Vec3;
        const max = [0, 1, 2].map((k) => boxes.reduce((m, b) => Math.max(m, b.max[k]), -Infinity)) as Vec3;
        nav.frame(min, max);
    }

    function frameAll() {
        if (model) nav.frame(model.min, model.max);
    }

    /** A part chosen: alone, or with Shift added and taken away again, the active one last. */
    function pick(part: number | null, extend: boolean) {
        if (part === null) {
            if (!extend) space.selected = [];
            return;
        }
        const others = space.selected.filter((i) => i !== part);
        const active = space.selected[space.selected.length - 1] === part;
        space.selected = extend ? (active ? others : [...others, part]) : [part];
    }

    // svelte-ignore state_referenced_locally
    const viewer: Viewer = {
        area: area.id,
        space,
        nav,
        get shown() { return shown; },
        get parts() { return model?.parts.length ?? 0; },
        open: ask_open,
        close,
        frameAll,
        frameSelected,
        toggleOrtho: () => { space.ortho = !space.ortho; },
        showOpened: (o: Opened) => showViewable(area, o),
        follow: () => {
            space.follow = true;
            space.pose = null;
            space.selected = [];
        },
        select: (parts) => { space.selected = parts; }
    };

    function context(e: MouseEvent) {
        if (!shown.value || pointer.moved) return;
        e.preventDefault();
        e.stopPropagation();
        openContextMenu(e.clientX, e.clientY, [
            ...viewMenu(viewer).filter((i) => ['all', 'selected', 'viewpoint'].includes(i.id)),
            ...(shown.path && canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', separator: true, onclick: () => shown.path && void showInFileBrowser(shown.path, false) }] : [])
        ], t('View'));
    }

    const zoom = canvasZoom();
    const pointer = new Pointer(nav, api, pick);

    function keydown(e: KeyboardEvent) {
        if (layout.hovered === area.id) viewKey(viewer, e);
    }

    // ── Dropping 3D files from a File Browser ────────────────────────────────

    let dropping = $state(false);

    function dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
        dropping = true;
    }

    function drop(e: DragEvent) {
        dropping = false;
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        const paths = JSON.parse(e.dataTransfer.getData(FILE_DRAG_TYPE) || '[]') as string[];
        const found = paths.find(isGeometryPath);
        if (found) showViewable(area, { path: found, geometry: null, from: { name: baseName(found) } });
        else report('info', rpt('Only 3D files open here: glTF, GLB, OBJ and USD.'), {}, 3000);
    }

    const label = $derived(viewLabel(axisView(nav.pose.az, nav.pose.el), space.ortho));
    const active = $derived(model && space.selected.length ? model.parts[space.selected[space.selected.length - 1]]?.name : '');
    const num = (n: number) => n.toLocaleString(locale());

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [
    { id: 'view', label: t('View'), items: () => viewMenu(viewer) },
    { id: 'select', label: t('Select'), items: () => selectMenu(viewer) },
    { id: 'geometry', label: t('Geometry'), items: () => geometryMenu(viewer) }
]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:box"
            noun={material ? t('material') : t('geometry')}
            heading={material ? t('Material') : t('Geometry')}
            browser={() => browseMenu(viewer)}
            name={space.follow ? t('Preview') : shown.from?.name || undefined}
            tooltip={shown.path ?? (shown.geometry ? viewRef(shown.geometry) : undefined)}
            onopen={ask_open}
            open_title={tip('Open a 3D file')}
            onclose={shown.value ? close : undefined}
        />
    {/snippet}
    {#snippet right()}
        <MenuButton size="xs" compact icon="lucide:layers" aria_label={t('Overlays')} tooltip={tip('Viewport Overlays')} heading={t('Overlays')} items={() => overlayItems(viewer)} />
        <SegmentedControl compact icon_only aria_label={t('Shading')} options={shadingChoices()} value={space.shading} onchange={(v) => (space.shading = v as Shading)} />
        {#if space.shading === 'solid'}
            <MenuButton size="xs" compact icon="lucide:palette" aria_label={t('Colour')} tooltip={tip('Solid shading’s Colour')} heading={t('Colour')} items={() => colourItems(viewer)} />
        {/if}
        <ViewTransformPanel settings={space} onchange={(c) => Object.assign(space, c)} />
        <Button
            size="xs" compact
            variant={space.follow ? 'solid' : 'ghost'}
            icon="lucide:eye"
            aria_label={t('Follow Previews')}
            tooltip={tip('Follow Previews: show the geometry a Preview showed last')}
            onclick={() => (space.follow ? (space.follow = false) : viewer.follow())}
        />
        <HeaderToggles
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="v3" class:is-dropping={dropping} role="presentation" ondragover={dragover} ondragleave={() => (dropping = false)} ondrop={drop}>
    <div
        class="v3-body"
        bind:clientWidth={nav.width}
        bind:clientHeight={nav.height}
        role="presentation"
        onpointerdown={(e) => shown.value && pointer.down(e)}
        onpointermove={(e) => pointer.move(e)}
        onpointerup={(e) => pointer.up(e)}
        onpointercancel={() => pointer.cancel()}
        onwheel={(e) => shown.value && pointer.wheel(e)}
        oncontextmenu={context}
    >
        {#if error}
            <div class="v3-empty">
                <EmptyState icon="lucide:box" title={t('It can’t be shown')} description={error} />
            </div>
        {:else if shown.value}
            <div class="v3-surface" style={counterScale(zoom.settled)}>
                {#await import('./View3DCanvas.svelte') then { default: Canvas3D }}
                    <Canvas3D {area} {nav} value={shown.value} {changes} {api} onmodel={drawn} onerror={(why) => { model = null; error = why; }} />
                {/await}
            </div>
            {#if !model}
                <div class="v3-empty"><div class="v3-reading"><ProgressBar indeterminate aria_label={t('Reading the geometry…')} /></div></div>
            {/if}
            <div class="v3-text" translate="no">
                <div class="v3-label" translate="yes">{label}</div>
                {#if active}<div class="v3-active">{active}</div>{/if}
                {#if space.stats && model}
                    <dl class="v3-stats" translate="yes">
                        <dt>{t('Objects')}</dt><dd>{space.selected.length ? `${num(space.selected.length)} / ${num(model.parts.length)}` : num(model.parts.length)}</dd>
                        {#if info}
                            <dt>{t('Vertices')}</dt><dd>{num(info.points)}</dd>
                            <dt>{t('Edges')}</dt><dd>{num(info.edges)}</dd>
                            <dt>{t('Faces')}</dt><dd>{num(info.faces)}</dd>
                        {/if}
                        <dt>{t('Triangles')}</dt><dd>{num(model.triangles)}</dd>
                    </dl>
                {/if}
            </div>
            <NavGizmo {nav} ortho={space.ortho} onortho={viewer.toggleOrtho} />
        {:else}
            <div class="v3-empty">
                <EmptyState
                    icon="lucide:box"
                    title={space.follow ? t('No Preview has shown geometry yet') : t('No geometry open')}
                    description={space.follow ? tip('Run a workflow with a Preview of geometry, and it shows here.') : tip('Open a glTF, GLB or OBJ file, follow Previews, or drop one here from a File Browser.')}
                >
                    {#snippet actions()}
                        <Button size="sm" icon="lucide:folder-open" onclick={ask_open}>{t('Open…')}</Button>
                    {/snippet}
                </EmptyState>
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'geometry', label: material ? t('Material') : t('Geometry'), icon: material ? 'lucide:paint-bucket' : 'lucide:box' }, { value: 'view', label: t('View'), icon: 'lucide:eye' }]} tab={space.tab} ontab={(v) => (space.tab = v)} onclose={() => (space.sidebar = false)} width="18rem">
            <View3DSidebar
                {area}
                tab={space.tab}
                {shown} {material}
                {info}
                {model}
                onpick={pick}
                onshow={canShowInFileBrowser() ? () => shown.path && void showInFileBrowser(shown.path, false) : undefined}
            />
        </EditorSidebar>
    {/if}
</div>


<style>

    .v3 {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .v3.is-dropping {
        outline:        var(--border-width-md) dashed var(--colour-accent);
        outline-offset: calc(-1 * var(--border-width-md));
    }

    .v3-body {
        position:     relative;
        overflow:     hidden;
        flex:         1;
        min-width:    0;
        background:   var(--colour-bg-subtle);
        touch-action: none;
    }

    .v3-body :global(canvas), .v3-surface { position: absolute; inset: 0; }

    .v3-empty {
        position:        absolute;
        inset:           0;
        display:         flex;
        align-items:     safe center;
        justify-content: safe center;
        padding:         var(--space-xl);
        overflow:        auto;
        pointer-events:  none;
    }

    .v3-empty :global(button) { pointer-events: auto; }

    .v3-reading { width: min(20rem, 100%); }

    .v3-text {
        position:          absolute;
        inset-block-start: var(--space-sm);
        inset-inline-start: var(--space-md);
        display:           flex;
        flex-direction:    column;
        gap:               var(--space-3xs);
        color:             var(--colour-text-secondary);
        font-size:         var(--font-size-xs);
        pointer-events:    none;
        text-shadow:       0 0 0.2rem var(--colour-bg-subtle);
    }

    .v3-label { color: var(--colour-text-primary); }

    .v3-stats {
        display:               grid;
        grid-template-columns: auto auto;
        gap:                   0 var(--space-sm);
        margin:                var(--space-xs) 0 0;
        padding:               0;
        border:                none;
    }

    .v3-stats dt,
    .v3-stats dd {
        margin:    0;
        padding:   0;
        border:    none;
        font-size: var(--font-size-xs);
        font-weight: normal;
    }

    .v3-stats dd { font-variant-numeric: tabular-nums; text-align: end; }

</style>
