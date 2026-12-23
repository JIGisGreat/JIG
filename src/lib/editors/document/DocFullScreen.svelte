<!-- A Document Viewer's Full Screen (docs/editors/document-viewer.md#full-screen): its document over
     the whole window where it's being read, as a browser's PDF viewer shows one; Escape, after a
     menu or a field, or Exit Full Screen gives the place back to the area. Mounted once in the
     window. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { fade } from 'svelte/transition';
    import Button from '#lib/components/Button.svelte';
    import Icon from '#lib/components/Icon.svelte';
    import { layout } from '#lib/app/layout.svelte.ts';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { portal } from '#lib/utils/portal.ts';
    import HtmlControls from './HtmlControls.svelte';
    import HtmlPages from './HtmlPages.svelte';
    import PdfControls from './PdfControls.svelte';
    import PdfPages from './PdfPages.svelte';
    import { docKey, typing } from './doc-keys.ts';
    import { baseName } from '../files/files.svelte.ts';
    import { changes, closeFullScreen, fullScreen, placeOf, showing, viewerFor, type Place } from './documents.svelte.ts';
    import { HtmlViewer } from './html-viewer.svelte.ts';
    import type { PdfViewer } from './pdf-viewer.svelte.ts';

    let v = $state<PdfViewer | HtmlViewer | null>(null);
    const pdf = $derived(v && !(v instanceof HtmlViewer) ? v : null);
    const html = $derived(v instanceof HtmlViewer ? v : null);

    const name = $derived(fullScreen.path ? baseName(fullScreen.path) : '');

    /** Where the document was read and what was being found in it, as it changed while shown. */
    let kept: { path: string; place: Place; query: string } | null = null;

    // Shown from the area's viewer, without reading it again; read again as it changes, there,
    // what was being found found again.
    $effect(() => {
        const path = fullScreen.path;
        if (!path) return;
        void changes[path];
        const stop = showing(path);
        const viewer = untrack(() => {
            const again = kept?.path === path ? kept : null;
            kept = null;
            return again
                ? viewerFor({ path, pdf: fullScreen.pdf, place: again.place, query: again.query })
                : viewerFor({ path, pdf: fullScreen.pdf, place: fullScreen.place, from: fullScreen.from });
        });
        v = viewer;
        return () => {
            kept = untrack(() => (fullScreen.path === path ? { path, place: placeOf(viewer), query: viewer.query } : null));
            stop();
            viewer.close();
            v = null;
        };
    });

    function close() {
        closeFullScreen(v ? placeOf(v) : fullScreen.place);
    }

    // Keys go to the area under the pointer (layout.hovered). While this is up, that's it, so no
    // area's shortcuts act behind it, and the area that had them gets them back after.
    const AREA = 'document-full-screen';
    let before: string | null = null;
    $effect(() => {
        if (!fullScreen.path) return;
        untrack(() => {
            before = layout.hovered === AREA ? before : layout.hovered;
            layout.hovered = AREA;
        });
        return () => untrack(() => {
            if (layout.hovered === AREA) layout.hovered = before;
        });
    });

    // Leaving the browser's full screen by its own means (Esc, F11) leaves this too.
    $effect(() => {
        if (!fullScreen.path) return;
        let entered = !!document.fullscreenElement;
        const changed = () => {
            if (document.fullscreenElement) entered = true;
            else if (entered) close();
        };
        document.addEventListener('fullscreenchange', changed);
        return () => document.removeEventListener('fullscreenchange', changed);
    });

    function keydown(e: KeyboardEvent) {
        if (!fullScreen.path || !v) return;
        // The keys that opened it leave it, as an area shown full screen is left.
        if ((e.ctrlKey || e.metaKey) && e.altKey && !e.shiftKey && e.code === 'Space') {
            e.preventDefault();
            e.stopPropagation();
            if (!e.repeat) close();
            return;
        }
        if (e.key !== 'Escape') return void docKey(v, e, true);
        // Escape closes a menu open over it, then leaves a field, then closes it.
        if ((e.target as HTMLElement | null)?.closest?.('[role="menu"]')) return;
        if (typing(e)) (e.target as HTMLElement).blur();
        else close();
        e.preventDefault();
        e.stopPropagation();
    }

</script>

<svelte:window onkeydowncapture={keydown} />

{#if fullScreen.path && v}
    <div class="fs win-chrome" use:portal role="dialog" aria-modal="true" aria-label={name} transition:fade={{ duration: 120 }}>
        <div class="fs-bar">
            <Icon icon="lucide:file-text" size="1rem" />
            <div class="fs-name" translate="no" data-tooltip={fullScreen.path}>{name}</div>
            {#if pdf}<PdfControls v={pdf} />{:else if html}<HtmlControls v={html} />{/if}
            <Button compact variant="ghost" size="sm" icon="lucide:minimize" tooltip={tip('Exit Full Screen ({key})', { key: t('Esc', null, 'key') })} onclick={close} />
        </div>
        {#if pdf}<PdfPages v={pdf} {name} focus />{:else if html}<HtmlPages v={html} {name} focus />{/if}
    </div>
{/if}

<style>

    .fs {
        position:       fixed;
        inset:          0;
        z-index:        var(--z-modal);
        display:        flex;
        flex-direction: column;
        background:     var(--colour-bg-subtle);
        font-family:    var(--font-family-body);
    }

    .fs-bar {
        display:          flex;
        align-items:      center;
        flex-wrap:        wrap;
        gap:              var(--space-sm);
        padding:          var(--space-2xs) var(--space-sm);
        font-size:        var(--control-compact-font-size);
        background:       var(--colour-bg-surface);
        border-block-end: var(--border-width-sm) solid var(--colour-border-default);
    }

    .fs-name {
        flex:            1;
        min-inline-size: 6rem;
        overflow:        hidden;
        text-overflow:   ellipsis;
        white-space:     nowrap;
        font-weight:     var(--font-weight-semibold);
    }

</style>
