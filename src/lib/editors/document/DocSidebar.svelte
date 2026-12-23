<!-- The Document Viewer's sidebar (N, docs/editors/document-viewer.md#layout): the document's
     details: its file's name, path, kind, size and date modified; a PDF's pages and what its
     properties say (title, author, subject, the program that made it), a document's title as the
     engine read it; and Show in File Browser and Edit as Markdown. -->
<script lang="ts">

    import Button from '#lib/components/Button.svelte';
    import { bytes } from '#lib/utils/bytes.ts';
    import { locale, t } from '#lib/i18n/i18n.svelte.ts';
    import { baseName, canShowInFileBrowser, fileInfo, fmtDate, showInFileBrowser, type FileEntry } from '../files/files.svelte.ts';
    import { canEditAsMarkdown } from './as-markdown.ts';
    import { editAsMarkdown } from './edit-markdown.svelte.ts';
    import { HtmlViewer } from './html-viewer.svelte.ts';
    import type { PdfViewer } from './pdf-viewer.svelte.ts';

    interface Props {
        path: string;
        v:    PdfViewer | HtmlViewer | null;
    }

    let { path, v }: Props = $props();

    let info = $state<FileEntry | null>(null);
    $effect(() => {
        const p = path;
        let gone = false;
        info = null;
        fileInfo(p).then((i) => !gone && (info = i), () => undefined);
        return () => (gone = true);
    });

    /** What a PDF's properties say, as pdf.js reads them. */
    let meta = $state<Record<string, string>>({});
    $effect(() => {
        const doc = v && !(v instanceof HtmlViewer) ? v.doc : null;
        let gone = false;
        meta = {};
        doc?.getMetadata().then((m) => {
            if (gone) return;
            const found: Record<string, string> = {};
            for (const [k, value] of Object.entries(m.info as Record<string, unknown>)) if (typeof value === 'string' && value.trim()) found[k] = value.trim();
            meta = found;
        }, () => undefined);
        return () => (gone = true);
    });

    const pages = $derived(v && !(v instanceof HtmlViewer) ? v.doc?.numPages ?? null : null);
    const title = $derived(v instanceof HtmlViewer ? v.title : meta.Title);
    /** Its kind, a PDF known by its type as well as its name. */
    const kind = $derived(pages !== null ? 'PDF' : (path.split('.').pop() ?? '').toUpperCase());

</script>

<dl class="ds-props">
    <div><dt>{t('Name')}</dt><dd translate="no">{info?.name ?? baseName(path)}</dd></div>
    <div><dt>{t('Path')}</dt><dd class="ds-path" translate="no">{path}</dd></div>
    <div><dt>{t('Kind')}</dt><dd>{kind}</dd></div>
    {#if info}
        {#if info.size !== null}<div><dt>{t('Size')}</dt><dd>{bytes(info.size)}</dd></div>{/if}
        <div><dt>{t('Modified')}</dt><dd>{fmtDate(info.modified)}</dd></div>
    {/if}
    {#if pages !== null}
        <div><dt>{t('Pages')}</dt><dd>{pages.toLocaleString(locale())}</dd></div>
    {/if}
    {#if title}<div><dt>{t('Title')}</dt><dd translate="no">{title}</dd></div>{/if}
    {#if meta.Author}<div><dt>{t('Author')}</dt><dd translate="no">{meta.Author}</dd></div>{/if}
    {#if meta.Subject}<div><dt>{t('Subject')}</dt><dd translate="no">{meta.Subject}</dd></div>{/if}
    {#if meta.Creator}<div><dt>{t('Made with')}</dt><dd translate="no">{meta.Creator}</dd></div>{/if}
    {#if meta.Producer}<div><dt>{t('Producer')}</dt><dd translate="no">{meta.Producer}</dd></div>{/if}
</dl>
<div class="ds-actions">
    {#if canShowInFileBrowser()}
        <Button size="xs" compact variant="outline" icon="lucide:folder-search" onclick={() => void showInFileBrowser(path, false)}>{t('Show in File Browser')}</Button>
    {/if}
    {#if canEditAsMarkdown(path)}
        <Button size="xs" compact variant="outline" icon="lucide:file-pen-line" onclick={() => void editAsMarkdown(path)}>{t('Edit as Markdown')}</Button>
    {/if}
</div>

<style>

    .ds-props {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-3xs);
        margin:         0;
        padding:        0;
        border:         none;
    }

    .ds-props > div {
        display:               grid;
        grid-template-columns: 5.5rem 1fr;
        gap:                   var(--space-xs);
    }

    .ds-props dt,
    .ds-props dd {
        margin:    0;
        padding:   0;
        border:    none;
        font-size: var(--font-size-xs);
    }

    .ds-props dt { color: var(--colour-text-tertiary); font-weight: normal; }
    .ds-path     { word-break: break-all; }

    .ds-actions {
        display:        flex;
        flex-direction: column;
        align-items:    flex-start;
        gap:            var(--space-2xs);
        margin-top:     var(--space-sm);
    }

</style>
