<!-- The Image Viewer (docs/editors/image-viewer.md), Blender's Image Editor for viewing: a file, an
     image resource or a run's image result picked in the header, or the image a Preview showed
     last while it follows them, as Blender's follows the Viewer node. The body is
     `ImageCanvas.svelte` (zoom, pan, Display Channels, Sample), the sidebar `ImageSidebar.svelte`,
     the menus `image-menus.ts`, the view transform `#lib/colour/ViewTransformPanel.svelte`, the
     toolbar's Sample and Annotate tools `ImageTools.svelte` over the image's annotation layers
     (`image-annotations.svelte.ts`, listed in the sidebar's View tab by `AnnotationLayers.svelte`). A file is read into the engine's images as Load Image reads it
     (an EXR's layer, picked in the header), and again when it changes; pictures dropped from a
     File Browser open here. A Marks input's Draw opens its picture in the pop-up one to mark it
     for Segment (`marking.svelte.ts`): Point and Box at the top of the toolbar, the marks drawn
     by `MarkLayer.svelte`. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import { openContextMenu } from '#lib/app/context-menu.svelte.ts';
    import { onDataChange, report } from '#lib/app/engine.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import MenuButton from '#lib/components/MenuButton.svelte';
    import { imageItems, imageView, isImage } from '#lib/graph/images.svelte.ts';
    import { importImage, loadImages, imageResources } from '#lib/editors/assets/images.svelte.ts';
    import { choosePicture, IMAGE_EXTENSIONS } from '../files/file-dialog.svelte.ts';
    import { FILE_DRAG_TYPE, parent, canShowInFileBrowser, showInFileBrowser } from '../files/files.svelte.ts';
    import ViewTransformPanel from '#lib/colour/ViewTransformPanel.svelte';
    import ImageCanvas from './ImageCanvas.svelte';
    import ImageSidebar from './ImageSidebar.svelte';
    import ImageTools from './ImageTools.svelte';
    import AnnotationLayers from './AnnotationLayers.svelte';
    import { ImageAnnotations } from './image-annotations.svelte.ts';
    import { MarkEditing, markingIn } from './marking.svelte.ts';
    import { browseMenu, channelChoices, channelItems, imageMenu, viewMenu, type Viewer } from './image-menus.ts';
    import { describe, imageSpace, isFloat, isPicturePath, loadFile, remember, shownIn, showFile, showOpened, showRef, type ImageInfo } from './image-space.svelte.ts';
    import { NO_INSETS, readInsets, watchInsets, type Insets } from '#lib/app/region-insets.ts';
    import { all, clampZoom, fitted, ratio, zoomed, type Size } from './image-view.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = imageSpace(area);
    const shown = $derived(shownIn(space));
    // svelte-ignore state_referenced_locally
    const notes = new ImageAnnotations({ get: () => space.annotation ?? '', set: (name) => { space.annotation = name; } });

    // The image's annotation layers: a file's by its path, else its reference's.
    $effect(() => notes.show(shown.path ?? shown.ref));
    $effect(() => onDataChange((c) => notes.heard(c)));

    // Marking for Segment, while this is the pop-up showing the picture marked.
    const target = $derived(markingIn(area.id, shown.ref));
    // svelte-ignore state_referenced_locally
    const marks = new MarkEditing(() => markingIn(area.id, shown.ref));

    let info = $state<ImageInfo | null>(null);
    let size = $state<Size | null>(null);
    let failed = $state(false);
    /** How often the file shown has changed on disk, so it's read in again. */
    let changes = $state(0);

    // A file: read into the engine's images, as Load Image reads it, and again when it changes.
    $effect(() => {
        const path = space.follow ? null : space.path;
        const layer = space.layer;
        void changes;
        if (!path) return;
        let gone = false;
        untrack(() => remember({ path, ref: null, from: space.from }));
        void loadFile(path, layer).then((got) => {
            if (gone || !got) return;
            const { ref, ...rest } = got;
            space.ref = ref;
            info = rest;
        });
        return () => { gone = true; };
    });

    $effect(() => watchShown(shown.path ? [shown.path] : []));

    $effect(() => onDataChange((c) => {
        if (shown.path && (c.what === '*' || (c.what === 'files' && c.paths?.includes(shown.path)))) changes++;
    }));

    // What a reference is, for the sidebar; a file's came with it.
    $effect(() => {
        const ref = shown.ref;
        failed = false;
        if (!ref || shown.path) return;
        info = null;
        let gone = false;
        void describe(ref).then((got) => {
            if (gone) return;
            info = got;
            failed = !got;
        });
        return () => { gone = true; };
    });

    $effect(() => {
        if (!imageResources.loaded) void loadImages();
    });

    // ── Acting on it ─────────────────────────────────────────────────────────

    function ask_open() {
        choosePicture({
            title: t('Open Image'),
            action: t('Open'),
            action_icon: 'lucide:folder-open',
            extensions: IMAGE_EXTENSIONS,
            start: (space.path && parent(space.path)) || undefined,
            onpick: (value) => {
                if (isImage(value)) showRef(area, value, null);
                else showFile(area, value);
            }
        });
    }

    function save_as() {
        if (!shown.ref) return;
        imageView.name = shown.from?.name || undefined;
        imageView.saving = shown.ref;
    }

    function close() {
        space.path = null;
        space.ref = null;
        space.from = null;
        space.follow = false;
        space.zoom = null;
        info = null;
    }

    /** The area's size, for Home and zooming about the centre. */
    let body = $state<HTMLDivElement>();
    const view_size = (): Size => ({ width: body?.clientWidth ?? 0, height: body?.clientHeight ?? 0 });
    /** What the toolbar and sidebar cover of it while they overlap, followed as they change. */
    let inset = $state<Insets>(NO_INSETS);
    $effect(() => {
        const row = body?.parentElement;
        if (row) return watchInsets(row, (i) => (inset = i));
    });
    const insets = () => readInsets(body?.parentElement);

    function set(v: { zoom: number; x: number; y: number }) {
        space.zoom = v.zoom;
        space.x = v.x;
        space.y = v.y;
    }

    /** The view as it's drawn, Home's while the area has none of its own. */
    const current = () => (size ? (space.zoom === null ? all(size, view_size(), insets()) : { zoom: space.zoom, x: space.x, y: space.y }) : null);

    // svelte-ignore state_referenced_locally
    const viewer: Viewer = {
        area: area.id,
        space,
        get shown() { return shown; },
        open: ask_open,
        saveAs: save_as,
        close,
        home: (exact) => {
            if (!size) return;
            if (exact) set(fitted(size, view_size(), insets()));
            else space.zoom = null;
        },
        zoomTo: (zoom) => { const v = current(); if (v) set(zoomed(v, zoom, view_size())); },
        zoomBy: (step) => { const v = current(); if (v) set(zoomed(v, clampZoom(v.zoom * step), view_size())); },
        showOpened: (o) => showOpened(area, o),
        follow: () => {
            space.follow = true;
            space.zoom = null;
        }
    };

    const zoom_label = $derived.by(() => {
        void space.zoom;
        void size;
        const v = current();
        return v ? ratio(v.zoom) : '';
    });

    function context(e: MouseEvent) {
        if (!shown.ref) return;
        e.preventDefault();
        e.stopPropagation();
        const ref = shown.ref;
        openContextMenu(e.clientX, e.clientY, [
            ...(target ? marks.items(e) : []),
            ...imageItems(ref).filter((i) => i.id === 'copy' || i.id === 'keep'),
            { id: 'save_as', label: t('Save As…'), icon: 'lucide:save', onclick: save_as },
            ...(notes.layers.length ? [{ id: 'delete_annotations', label: t('Delete Annotations'), icon: 'lucide:eraser', onclick: () => notes.clear() }] : []),
            { id: 'channels', label: t('Display Channels'), separator: true, children: channelItems(viewer) }
        ], t('Image'));
    }

    // ── Keys ─────────────────────────────────────────────────────────────────

    const typing = (el: EventTarget | null) => el instanceof HTMLElement && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));

    function keydown(e: KeyboardEvent) {
        if (notes.annotating.polygon && notes.annotating.keydown(e)) return;
        if (layout.hovered !== area.id || e.defaultPrevented || imageView.shown || typing(e.target)) return;
        if (notes.key && notes.annotating.keydown(e)) return;
        const ctrl = e.ctrlKey || e.metaKey;
        const key = e.key.toLowerCase();
        const digit = /^(?:Numpad|Digit)([1248])$/.exec(e.code)?.[1];
        if (e.altKey && !ctrl && !e.shiftKey && key === 'o') ask_open();
        else if (e.altKey && e.shiftKey && !ctrl && key === 's') save_as();
        else if (ctrl || e.altKey) return;
        else if (e.key === 'Home') viewer.home(e.shiftKey);
        else if (digit && !e.shiftKey) viewer.zoomTo(1 / Number(digit));
        else if (e.code === 'NumpadAdd' || e.key === '+' || e.key === '=') viewer.zoomBy(1.25);
        else if (e.code === 'NumpadSubtract' || e.key === '-') viewer.zoomBy(1 / 1.25);
        else if (key === 'n' && !e.shiftKey) space.sidebar = !space.sidebar;
        else if (key === 't' && !e.shiftKey) space.toolbar = !space.toolbar;
        else return;
        e.preventDefault();
    }

    // ── Dropping pictures from a File Browser ────────────────────────────────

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
        const found = paths.find(isPicturePath);
        if (found) showFile(area, found);
        else report('info', rpt('Only pictures open here: PNG, JPEG, WebP, GIF, BMP, TIFF and EXR.'), {}, 3000);
    }

    // ── An EXR file's layers ─────────────────────────────────────────────────

    const layers = $derived(shown.path && info?.layers && info.layers.length > 1 ? info.layers : []);
    const layer_name = (name: string) => name || t('Unnamed', null, 'layer');
    const layer_items = () => layers.map((name) => ({
        id: `layer:${name}`, label: layer_name(name), checked: (info?.layer ?? '') === name, onclick: () => { space.layer = name; }
    }));

    const channel = $derived(channelChoices().find((c) => c.value === space.channels) ?? channelChoices()[0]);

</script>

<svelte:window onkeydown={keydown} onkeyup={(e) => notes.annotating.keyup(e)} onblur={() => notes.annotating.blur()} />

<AreaHeader {area} menus={() => [{ id: 'image', label: t('Image'), items: () => imageMenu(viewer) }, { id: 'view', label: t('View'), items: () => viewMenu(viewer) }]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:image"
            noun={t('image')}
            heading={t('Images')}
            browser={() => browseMenu(viewer)}
            name={space.follow ? t('Preview') : shown.from?.name || shown.ref || undefined}
            tooltip={shown.path ?? shown.ref ?? undefined}
            onopen={ask_open}
            open_title={tip('Open an image')}
            onclose={shown.ref || shown.path ? close : undefined}
        />
    {/snippet}
    {#snippet right()}
        {#if layers.length}
            <MenuButton size="xs" compact icon="lucide:layers" label={layer_name(info?.layer ?? '')} aria_label={t('Layer: {layer}', { layer: layer_name(info?.layer ?? '') })} tooltip={tip('Layer: which of the EXR file’s layers is shown')} heading={t('Layer')} items={layer_items} />
        {/if}
        {#if zoom_label}
            <div class="iv-zoom" data-tooltip={tip('Zoom: Home frames it, Numpad 1 is 1:1')}>{zoom_label}</div>
        {/if}
        <ViewTransformPanel settings={space} onchange={(c) => Object.assign(space, c)} />
        <MenuButton size="xs" compact icon={channel.icon} label={channel.label} aria_label={t('Display Channels: {channel}', { channel: channel.label })} tooltip={tip('Display Channels')} heading={t('Display Channels')} items={() => channelItems(viewer)} />
        <Button
            size="xs" compact
            variant={space.follow ? 'solid' : 'ghost'}
            icon="lucide:eye"
            aria_label={t('Follow Previews')}
            tooltip={tip('Follow Previews: show the image a Preview showed last')}
            onclick={() => (space.follow ? (space.follow = false) : viewer.follow())}
        />
        <HeaderToggles
            toolbar={{ shown: space.toolbar, onclick: () => (space.toolbar = !space.toolbar) }}
            sidebar={{ shown: space.sidebar, onclick: () => (space.sidebar = !space.sidebar) }}
        />
    {/snippet}
</AreaHeader>

<div class="iv" class:is-dropping={dropping} role="presentation" ondragover={dragover} ondragleave={() => (dropping = false)} ondrop={drop}>
    {#if space.toolbar}
        <EditorToolbar {area} width="13rem">
            <ImageTools {notes} marking={!!target} />
        </EditorToolbar>
    {/if}
    <div class="iv-body" bind:this={body}>
        {#if shown.ref && info && !failed}
            <ImageCanvas {area} {inset} ref={shown.ref} float={isFloat(info)} onsize={(s) => (size = s)} onfailed={() => (failed = true)} oncontextmenu={context} annotations={notes} marks={target ? marks : null} />
        {:else if failed}
            <div class="iv-empty">
                <EmptyState icon="lucide:image-off" title={t('The image is gone')} description={tip('Run the node that made it again, or open another.')} />
            </div>
        {:else if !shown.path && !shown.ref}
            <div class="iv-empty">
                <EmptyState
                    icon="lucide:image"
                    title={space.follow ? t('No Preview has shown an image yet') : t('No image open')}
                    description={space.follow ? tip('Run a workflow with a Preview of an image, and it shows here.') : tip('Open a picture or an image resource, follow Previews, or drop a picture here from a File Browser.')}
                >
                    {#snippet actions()}
                        <Button size="sm" icon="lucide:folder-open" onclick={ask_open}>{t('Open…')}</Button>
                    {/snippet}
                </EmptyState>
            </div>
        {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'image', label: t('Image'), icon: 'lucide:image' }, { value: 'view', label: t('View'), icon: 'lucide:eye' }]} tab={space.tab} ontab={(v) => (space.tab = v)} onclose={() => (space.sidebar = false)} width="16rem">
            {#if space.tab === 'view'}
                <AnnotationLayers {notes} />
            {:else}
                <ImageSidebar
                    ref={shown.ref}
                    path={shown.path}
                    from={shown.from}
                    follow={space.follow}
                    {info}
                    {size}
                    onshow={canShowInFileBrowser() ? () => shown.path && void showInFileBrowser(shown.path, false) : undefined}
                    onkeep={onWall() ? undefined : () => shown.ref && void importImage(shown.ref, null, shown.from?.name ?? '')}
                    onsave={save_as}
                />
            {/if}
        </EditorSidebar>
    {/if}
</div>


<style>

    .iv {
        display:   flex;
        flex:      1;
        min-height: 0;
    }

    .iv.is-dropping {
        outline:        var(--border-width-md) dashed var(--colour-accent);
        outline-offset: calc(-1 * var(--border-width-md));
    }

    .iv-body {
        position: relative;
        overflow: hidden;
        flex:     1;
        min-width: 0;
    }

    .iv-empty {
        position:        absolute;
        inset:           0;
        display:         flex;
        align-items:     safe center;
        justify-content: safe center;
        padding:         var(--space-xl);
        overflow:        auto;
    }

    .iv-zoom {
        min-width:   3rem;
        color:       var(--colour-text-secondary);
        font-size:   var(--font-size-xs);
        text-align:  end;
        font-variant-numeric: tabular-nums;
    }

</style>
