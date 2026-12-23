<!-- The Document Viewer (docs/editors/document-viewer.md), after a browser's PDF viewer: a PDF in an
     area, beside any other editor, its pages scrolled, zoomed and searched and their text
     selected (`PdfPages.svelte`, `PdfControls.svelte` over a `PdfViewer` per area); or a Word or
     LibreOffice document as the engine reads it, in the theme (`HtmlPages.svelte`,
     `HtmlControls.svelte` over an `HtmlViewer`). The header picks the file (Open through the
     file dialog, the ones opened this session in its browser); Full Screen shows it over the
     window (`DocFullScreen.svelte`). The toolbar (T) is its outline (`doc-outline.svelte.ts`),
     the sidebar (N) its details (`DocSidebar.svelte`). The area keeps where it's read. Documents dropped from a
     File Browser open here. A DOCX or ODT is edited as Markdown (`as-markdown.ts`), what
     Markdown leaves out of it asked about first. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { rpt, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import AreaHeader from '#lib/app/AreaHeader.svelte';
    import EditorSidebar from '#lib/app/EditorSidebar.svelte';
    import EditorToolbar from '#lib/app/EditorToolbar.svelte';
    import HeaderToggles from '#lib/app/HeaderToggles.svelte';
    import Outline from '#lib/components/Outline.svelte';
    import { areaMenu } from '#lib/app/area-menu.ts';
    import { report } from '#lib/app/engine.svelte.ts';
    import { layout, type AreaLeaf } from '#lib/app/layout.svelte.ts';
    import { watchShown } from '#lib/app/watched.ts';
    import Button from '#lib/components/Button.svelte';
    import DataBlockSelector from '#lib/components/DataBlockSelector.svelte';
    import { openedFiles } from '#lib/app/browser-entries.ts';
    import EmptyState from '#lib/components/EmptyState.svelte';
    import type { MenuButtonItem } from '#lib/components/MenuButton.svelte';
    import { chooseFile } from '../files/file-dialog.svelte.ts';
    import { baseName, FILE_DRAG_TYPE, parent, canShowInFileBrowser, showInFileBrowser } from '../files/files.svelte.ts';
    import { canEditAsMarkdown } from './as-markdown.ts';
    import { editAsMarkdown } from './edit-markdown.svelte.ts';
    import HtmlControls from './HtmlControls.svelte';
    import HtmlPages from './HtmlPages.svelte';
    import PdfControls from './PdfControls.svelte';
    import PdfPages from './PdfPages.svelte';
    import { docKey, typing } from './doc-keys.ts';
    import { DocOutline } from './doc-outline.svelte.ts';
    import DocSidebar from './DocSidebar.svelte';
    import { changes, DOCUMENT_TYPES, docSpace, fullScreen, goBackTo, isDocument, isPdfIn, opened, placeOf, ready, remember, showFullScreen, showIn, showing, viewerFor } from './documents.svelte.ts';
    import { HtmlViewer } from './html-viewer.svelte.ts';
    import type { PdfViewer } from './pdf-viewer.svelte.ts';

    interface Props {
        area: AreaLeaf;
    }

    let { area }: Props = $props();

    // svelte-ignore state_referenced_locally
    const space = docSpace(area);
    const name = $derived(space.path ? baseName(space.path) : '');

    let v = $state<PdfViewer | HtmlViewer | null>(null);

    /** What was being found in the document read last, found again when it's read again. */
    let kept: { path: string; query: string } | null = null;

    // Another file, or this one changed: opened where the area was reading it, and what was
    // being found in it found again. One shown as the window opens joins those opened.
    $effect(() => {
        const path = space.path;
        if (!path) return;
        void changes[path];
        const stop = showing(path);
        const viewer = untrack(() => {
            remember(path);
            const query = kept?.path === path ? kept.query : '';
            return viewerFor({ path, pdf: isPdfIn(space), place: { page: space.page, at: space.at ?? 0 }, query });
        });
        v = viewer;
        return () => {
            kept = { path, query: viewer.query };
            stop();
            viewer.close();
            v = null;
        };
    });

    // Its file, watched for changes made outside JIG.
    $effect(() => watchShown(space.path ? [space.path] : []));

    // Where it's read kept in the area, once it's shown.
    $effect(() => {
        if (!v || !ready(v)) return;
        const { page, at } = placeOf(v);
        untrack(() => {
            if (page !== space.page) space.page = page;
            if (at !== space.at) space.at = at;
        });
    });

    // The outline (T), read once the document is, while the toolbar shows it
    // (docs/editors/document-viewer.md#outline).
    let outline = $state<DocOutline | null>(null);
    $effect(() => {
        if (!space.outline || !v?.doc) return;
        const o = new DocOutline(v);
        outline = o;
        untrack(() => void o.load());
        return () => {
            o.close();
            outline = null;
        };
    });
    const outline_at = $derived(outline ? outline.at() : -1);
    const outline_empty = $derived(!outline || outline.loading ? t('Loading…') : !(v instanceof HtmlViewer) ? t('This PDF has no bookmarks.') : t('No headings in this document.'));
    const toggle_outline = () => (space.outline = !space.outline);
    const toggle_sidebar = () => (space.sidebar = !space.sidebar);

    function ask_open() {
        chooseFile({
            title: t('Open Document'),
            action: t('Open'),
            action_icon: 'lucide:folder-open',
            mode: 'open',
            extensions: DOCUMENT_TYPES.map((x) => `.${x}`),
            start: (space.path && parent(space.path)) || undefined,
            onpick: (path) => showIn(area, path)
        });
    }

    function close() {
        space.path = null;
        space.page = 1;
        space.at = 0;
    }

    function full_screen() {
        if (!space.path || !v?.doc) return;
        showFullScreen(space.path, placeOf(v), v, (place) => goBackTo(v, place));
    }

    const file_items = (): MenuButtonItem[] => [
        { id: 'open', label: t('Open…'), icon: 'lucide:folder-open', keys: t('Alt+O', null, 'key'), onclick: ask_open },
        ...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', disabled: !space.path, onclick: () => space.path && void showInFileBrowser(space.path, false) }] : []),
        { id: 'markdown', label: t('Edit as Markdown'), icon: 'lucide:file-pen-line', separator: true, disabled: !canEditAsMarkdown(space.path), onclick: () => void editAsMarkdown(space.path) },
        { id: 'close', label: t('Close'), icon: 'lucide:x', separator: true, disabled: !space.path, onclick: close }
    ];

    const view_items = (): MenuButtonItem[] => [
        { id: 'outline', label: t('Outline'), keys: t('T', null, 'key'), checked: !!space.outline, onclick: toggle_outline },
        { id: 'sidebar', label: t('Sidebar'), keys: t('N', null, 'key'), checked: !!space.sidebar, onclick: toggle_sidebar },
        { id: 'full', label: t('Full Screen'), icon: 'lucide:maximize', keys: t('Ctrl+Alt+Space', null, 'key'), separator: true, disabled: !v?.doc, onclick: full_screen },
        ...(pdf ? fit_items(pdf) : []),
        { id: 'area', label: t('Area'), separator: true, children: areaMenu(area.id) }
    ];

    const pdf = $derived(v && !(v instanceof HtmlViewer) ? v : null);
    const html = $derived(v instanceof HtmlViewer ? v : null);

    const fit_items = (p: PdfViewer): MenuButtonItem[] => [
        { id: 'auto', label: t('Automatic'), separator: true, checked: p.fit === 'auto', disabled: !p.doc, onclick: () => p.fitTo('auto') },
        { id: 'width', label: t('Fit Width'), checked: p.fit === 'width', disabled: !p.doc, onclick: () => p.fitTo('width') },
        { id: 'page', label: t('Fit Page'), checked: p.fit === 'page', disabled: !p.doc, onclick: () => p.fitTo('page') }
    ];

    // The header's browser: the documents opened this session.
    const browse_menu = () => openedFiles(opened.paths, {
        icon: 'lucide:file-text',
        shown: space.path,
        show: (p) => showIn(area, p),
        context: (p) => [
            ...(canShowInFileBrowser() ? [{ id: 'show', label: t('Show in File Browser'), icon: 'lucide:folder-search', onclick: () => void showInFileBrowser(p, false) }] : []),
            { id: 'markdown', label: t('Edit as Markdown'), icon: 'lucide:file-pen-line', disabled: !canEditAsMarkdown(p), onclick: () => void editAsMarkdown(p) }
        ],
        empty: t('No documents opened')
    });

    // ── Keys ─────────────────────────────────────────────────────────────────

    function keydown(e: KeyboardEvent) {
        if (layout.hovered !== area.id || e.defaultPrevented || fullScreen.path) return;
        const ctrl = e.ctrlKey || e.metaKey;
        if (e.altKey && !ctrl && e.key.toLowerCase() === 'o') ask_open();
        else if (e.altKey && ctrl && !e.shiftKey && e.code === 'Space') { if (!e.repeat) full_screen(); }
        else if (!ctrl && !e.altKey && !e.shiftKey && !typing(e) && e.key.toLowerCase() === 't') toggle_outline();
        else if (!ctrl && !e.altKey && !e.shiftKey && !typing(e) && e.key.toLowerCase() === 'n') toggle_sidebar();
        else if (v) return void docKey(v, e);
        else return;
        e.preventDefault();
    }

    // ── Dropping files from a File Browser ───────────────────────────────────

    let dropping = $state(false);

    function dragover(e: DragEvent) {
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
        dropping = true;
    }

    /** The first document dropped is shown; the rest are said not to be. */
    function drop(e: DragEvent) {
        dropping = false;
        if (!e.dataTransfer?.types.includes(FILE_DRAG_TYPE)) return;
        e.preventDefault();
        const paths = JSON.parse(e.dataTransfer.getData(FILE_DRAG_TYPE) || '[]') as string[];
        const found = paths.find((p) => isDocument({ kind: 'file', extension: p.split('.').pop() ?? '', mime: '' }));
        if (found) showIn(area, found);
        else report('info', rpt('Only documents open here: PDF, DOCX, ODT, RTF and EPUB.'), {}, 3000);
    }

</script>

<svelte:window onkeydown={keydown} />

<AreaHeader {area} menus={() => [{ id: 'document', label: t('Document'), items: file_items }, { id: 'view', label: t('View'), items: view_items }]}>
    {#snippet centre()}
        <DataBlockSelector
            icon="lucide:file-text"
            noun={t('document')}
            heading={t('Documents')}
            browser={browse_menu}
            name={name || undefined}
            tooltip={space.path ?? undefined}
            onopen={ask_open}
            open_title={tip('Open a document')}
            onclose={space.path ? close : undefined}
        />
    {/snippet}
    {#snippet right()}
        {#if pdf}
            <PdfControls v={pdf} />
        {:else if html}
            <HtmlControls v={html} />
        {/if}
        {#if html && canEditAsMarkdown(space.path)}
            <Button size="xs" compact variant="ghost" icon="lucide:file-pen-line" tooltip={tip('Edit as Markdown, in the Text Editor')} onclick={() => void editAsMarkdown(space.path)} />
        {/if}
        {#if v}
            <Button size="xs" compact variant="ghost" icon="lucide:maximize" disabled={!v.doc} tooltip={tip('Full Screen ({key})', { key: t('Ctrl+Alt+Space', null, 'key') })} onclick={full_screen} />
        {/if}
        <HeaderToggles
            toolbar={{ shown: !!space.outline, onclick: toggle_outline, label: t('Outline'), tooltip: tip('Outline ({key})', { key: t('T', null, 'key') }) }}
            sidebar={{ shown: !!space.sidebar, onclick: toggle_sidebar }}
        />
    {/snippet}
</AreaHeader>

<div class="dv" class:is-dropping={dropping} role="presentation" ondragover={dragover} ondragleave={() => (dropping = false)} ondrop={drop}>
    {#if space.outline}
        <EditorToolbar {area} width="15rem" label={t('Outline')} onclose={toggle_outline}>
            {#if space.path}
                <Outline entries={outline?.entries ?? []} at={outline_at} ongo={(i) => outline?.go(i)} empty={outline_empty} aria_label={t('Outline')} />
            {:else}
                <div class="esb-empty">{t('No document open')}</div>
            {/if}
        </EditorToolbar>
    {/if}

    <div class="dv-body">
    {#if !space.path}
        <div class="dv-empty">
            <EmptyState icon="lucide:file-text" title={t('No document open')} description={tip('Open a PDF or a Word or LibreOffice document, or drop one here from a File Browser.')}>
                {#snippet actions()}
                    <Button size="sm" icon="lucide:folder-open" onclick={ask_open}>{t('Open…')}</Button>
                {/snippet}
            </EmptyState>
        </div>
    {:else if pdf}
        <PdfPages v={pdf} {name} />
    {:else if html}
        <HtmlPages v={html} {name} />
    {/if}
    </div>

    {#if space.sidebar}
        <EditorSidebar {area} tabs={[{ value: 'document', label: t('Document'), icon: 'lucide:file-text' }]} onclose={toggle_sidebar} width="16rem">
            {#if space.path}
                <DocSidebar path={space.path} {v} />
            {:else}
                <div class="esb-empty">{t('No document open')}</div>
            {/if}
        </EditorSidebar>
    {/if}
</div>


<style>

    .dv {
        display:    flex;
        flex:       1;
        min-height: 0;
    }

    .dv-body {
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-width:      0;
        min-height:     0;
    }

    .dv.is-dropping {
        outline:        var(--border-width-md) dashed var(--colour-accent);
        outline-offset: calc(-1 * var(--border-width-md));
    }

    .dv-empty {
        flex:            1;
        display:         flex;
        align-items:     center;
        justify-content: center;
        padding:         var(--space-xl);
    }

</style>
