<!-- The File Browser's sidebar (N): the selected file's details (what Load File's Metadata output
     holds) and a preview of text, images, a PDF's first page and a 3D file's thumbnail. With
     nothing selected, the
     folder's. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { onWall } from '#lib/app/wall/wall-mode.svelte.ts';
    import { browserDraws, fileIcon, isImage, isText, rawUrl, readText, sniffText, type FileEntry } from './files.svelte.ts';
    import { shown as keyedAddress } from '#lib/app/picture-urls.ts';
    import { isPdf, pdfInfo, pdfPageUrl, type PdfInfo } from './pdf-view.ts';
    import { isDocument, openDocument } from '../document/documents.svelte.ts';
    import { isPicturePath } from '../image/image-space.svelte.ts';
    import { isMediaPath } from '../video/video-space.svelte.ts';
    import { isSequencePath } from '../sequencer/sequencer-space.svelte.ts';
    import { geometryPicture } from '../view3d/thumbnails.svelte.ts';
    import { isGeometryPath } from '../view3d/view3d-space.svelte.ts';
    import { locale, t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { bytes } from '#lib/utils/bytes.ts';

    interface Props {
        entry:  FileEntry | null;
        folder: FileEntry | null;
        /** How many are selected. */
        count:  number;
        onopen: (entry: FileEntry) => void;
    }

    let { entry, folder, count, onopen }: Props = $props();

    const shown = $derived(entry ?? (count ? null : folder));
    /** A 3D file's thumbnail, once it's drawn. */
    const model = $derived(entry?.kind === 'file' && isGeometryPath(entry.path) ? geometryPicture(entry, 512) : undefined);

    /** Text previews read at most this much. */
    const PREVIEW_BYTES = 256 * 1024;
    const PREVIEW_CHARS = 4000;

    let preview = $state<string | null>(null);
    let preview_error = $state<string | null>(null);
    let pdf = $state<PdfInfo | null>(null);
    /** The picture the browser wouldn't draw (one too large to decode, or damaged), as the file was
        then: its path, modified time and size. A changed file, or another selection, tries again. */
    let unseen = $state<string | null>(null);

    /** Why a picture the browser can't draw has no preview; View is named only where there's a View
     *  button (not on a wall) and the Image Viewer opens the kind. */
    function undrawn(e: FileEntry): string {
        const kind = e.extension.toUpperCase();
        return isPicturePath(e.path) && !onWall()
            ? t("No preview: {kind} pictures can't be drawn here. View opens it in the Image Viewer.", { kind })
            : t("No preview: {kind} pictures can't be drawn here.", { kind });
    }
    const version = (e: FileEntry) => `${e.path}|${e.modified}|${e.size}`;

    /** What kind of thing it is: a folder, its type, or a file of its extension. */
    const kind = (e: FileEntry) => (e.kind === 'folder' ? t('Folder') : e.mime || (e.extension ? t('{extension} file', { extension: e.extension.toUpperCase() }) : t('File')));

    // A new selection tries its picture again, even one that failed before.
    $effect(() => {
        void entry?.path;
        unseen = null;
    });

    $effect(() => {
        const e = entry;
        preview = null;
        preview_error = null;
        pdf = null;
        if (e && isPdf(e)) {
            let cancelled = false;
            pdfInfo(e.path).then(
                (r) => { if (!cancelled) pdf = r; },
                (err) => { if (!cancelled) preview_error = err instanceof Error ? err.message : String(err); }
            );
            return () => { cancelled = true; };
        }
        if (e) void sniffText([e]);
        if (!e || !isText(e)) return;
        if ((e.size ?? 0) > PREVIEW_BYTES) {
            preview_error = t('Too big to preview here.');
            return;
        }
        let cancelled = false;
        readText(e.path).then(
            (r) => { if (!cancelled) preview = r.text.length > PREVIEW_CHARS ? r.text.slice(0, PREVIEW_CHARS) + '\n…' : r.text; },
            (err) => { if (!cancelled) preview_error = err instanceof Error ? err.message : String(err); }
        );
        return () => { cancelled = true; };
    });

    const when = (iso: string) => new Date(iso).toLocaleString(locale(), { dateStyle: 'medium', timeStyle: 'short' });

</script>

<div class="fs win-chrome nowheel">
    {#if shown}
        <div class="fs-title">
            <Icon icon={fileIcon(shown)} size="1.1rem" colour={shown.kind === 'folder' ? 'var(--colour-primary)' : 'currentColor'} />
            <div class="fs-name" data-tooltip={shown.name}>{shown.name}</div>
        </div>

        {#if entry && isImage(entry) && !browserDraws(entry)}
            <div class="fs-muted">{undrawn(entry)}</div>
        {:else if entry && isImage(entry) && unseen !== version(entry)}
            <!-- The version is read from the picture: the error can come after the sidebar has gone (the
                 file opened in another editor), when its props can no longer be read. -->
            <div class="fs-image"><img src={keyedAddress(rawUrl(entry.path))} alt={entry.name} data-version={version(entry)} onerror={(e) => (unseen = (e.currentTarget as HTMLImageElement).dataset.version ?? null)} /></div>
        {:else if entry && isImage(entry) && !isPicturePath(entry.path)}
            <!-- A kind only some browsers draw (HEIC, JXL), and this one didn't. -->
            <div class="fs-muted">{undrawn(entry)}</div>
        {:else if entry && isImage(entry)}
            <div class="fs-muted">{t('No preview: the picture is too large to draw here, or damaged.')}</div>
        {:else if entry && pdf}
            <button class="fs-image fs-page" onclick={() => void openDocument(entry.path, true)} data-tooltip={tip('View')}>
                <img src={keyedAddress(pdfPageUrl(entry, 512))} alt={entry.name} />
            </button>
        {:else if entry && model}
            <button class="fs-image fs-page fs-model" onclick={() => onopen(entry)} data-tooltip={tip('View')}>
                <img src={model} alt={entry.name} />
            </button>
        {:else if preview !== null}
            <pre class="fs-text">{preview}</pre>
        {:else if preview_error}
            <div class="fs-muted">{preview_error}</div>
        {/if}

        <div class="fs-props">
            <div><div class="fs-k">{t('Path')}</div><div class="fs-v fs-path">{shown.path}</div></div>
            <div><div class="fs-k">{t('Kind')}</div><div class="fs-v">{shown.link ? t('{kind} (link)', { kind: kind(shown) }) : kind(shown)}</div></div>
            {#if shown.kind === 'folder'}
                {#if shown.items != null}<div><div class="fs-k">{t('Items')}</div><div class="fs-v">{shown.items.toLocaleString(locale())}</div></div>{/if}
            {:else}
                {#if pdf}
                    <div><div class="fs-k">{t('Pages')}</div><div class="fs-v">{pdf.pages.toLocaleString(locale())}</div></div>
                    {#if pdf.title}<div><div class="fs-k">{t('Title')}</div><div class="fs-v" translate="no">{pdf.title}</div></div>{/if}
                    {#if pdf.author}<div><div class="fs-k">{t('Author')}</div><div class="fs-v" translate="no">{pdf.author}</div></div>{/if}
                {/if}
                <div><div class="fs-k">{t('Size')}</div><div class="fs-v">{shown.size != null && shown.size >= 1024 ? t('{size} ({bytes} bytes)', { size: bytes(shown.size), bytes: shown.size }) : bytes(shown.size)}</div></div>
            {/if}
            <div><div class="fs-k">{t('Modified')}</div><div class="fs-v">{when(shown.modified)}</div></div>
            <div><div class="fs-k">{t('Created')}</div><div class="fs-v">{when(shown.created)}</div></div>
            {#if shown.target}<div><div class="fs-k">{t('Points to')}</div><div class="fs-v fs-path">{shown.target}</div></div>{/if}
            {#if shown.readonly}<div><div class="fs-k">{t('Access')}</div><div class="fs-v">{t('Read-only')}</div></div>{/if}
        </div>

        {#if entry}
            <div class="fs-actions">
                {#if entry.kind === 'folder'}
                    <Button size="xs" compact variant="outline" icon="lucide:folder-open" onclick={() => onopen(entry)}>{t('Open')}</Button>
                {:else if onWall()}
                    <!-- A wall display has no other editors to open it in
                         (docs/editors/dashboard/wall-display.md). -->
                {:else if isGeometryPath(entry.path)}
                    <Button size="xs" compact variant="outline" icon="lucide:box" onclick={() => onopen(entry)}>{t('Open in 3D Viewer')}</Button>
                {:else if isSequencePath(entry.path)}
                    <Button size="xs" compact variant="outline" icon="lucide:film" onclick={() => onopen(entry)}>{t('Open in Video Sequencer')}</Button>
                {:else if isText(entry)}
                    <Button size="xs" compact variant="outline" icon="lucide:file-text" onclick={() => onopen(entry)}>{t('Open in Text Editor')}</Button>
                {:else if isDocument(entry) || isPicturePath(entry.path) || isMediaPath(entry.path)}
                    <Button size="xs" compact variant="outline" icon="lucide:book-open" onclick={() => onopen(entry)}>{t('View')}</Button>
                {/if}
            </div>
            <div class="fs-muted">{t('Drag it onto a node editor to add a {node} node for it.', { node: t.node(entry.kind === 'folder' ? 'Load Folder' : 'Load File') })}</div>
        {/if}
    {:else if count > 1}
        <div class="fs-muted">{t(['{n} item selected.', '{n} items selected.'], { n: count })}</div>
    {:else}
        <div class="fs-muted">{t('Nothing selected.')}</div>
    {/if}
</div>

<style>

    .fs {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-xs);
    }

    .fs-title {
        display:     flex;
        align-items: center;
        gap:         var(--space-xs);
        font-weight: var(--font-weight-semibold);
    }

    .fs-name {
        overflow:      hidden;
        text-overflow: ellipsis;
        white-space:   nowrap;
    }

    .fs-image {
        display:         flex;
        justify-content: center;
        border-radius:   var(--radius-md);
        background:      var(--colour-bg-surface);
        overflow:        hidden;
    }

    /* A PDF's first page, or a 3D file's thumbnail, which opens it. */
    .fs-page {
        padding:    var(--space-xs);
        border:     none;
        cursor:     zoom-in;
    }

    .fs-page img { box-shadow: var(--shadow-sm); }

    .fs-model img { box-shadow: none; }

    .fs-page:focus-visible {
        outline:    none;
        box-shadow: var(--shadow-focus-ring);
    }

    .fs-image img {
        max-width:  100%;
        max-height: 14rem;
        object-fit: contain;
    }

    .fs-text {
        margin:        0;
        padding:       var(--space-xs);
        max-height:    16rem;
        overflow:      auto;
        border:        none;
        border-radius: var(--radius-md);
        background:    var(--colour-bg-surface);
        font-family:   var(--font-family-mono);
        font-size:     var(--font-size-xs);
        white-space:   pre-wrap;
        word-break:    break-word;
    }

    .fs-props {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
    }

    .fs-props > div {
        display:               grid;
        grid-template-columns: 4.5rem 1fr;
        gap:                   var(--space-xs);
    }

    .fs-k    { color: var(--colour-text-tertiary); }
    .fs-path { word-break: break-all; }

    .fs-actions {
        display: flex;
        gap:     var(--space-xs);
    }

    .fs-muted { color: var(--colour-text-tertiary); }

</style>
