<!-- A Word or LibreOffice document (docs/editors/document-viewer.md#word-and-libreoffice-documents),
     in a Document Viewer or its Full Screen: the page the engine writes from it, cleaned, in the
     theme's fonts and colours at the viewer's text size, its found words marked; or why it can't
     be shown, or a spinner while it's read. Every block is laid out: `content-visibility: auto`
     on 20,000 paragraphs made each frame of a scroll take 70 ms rather than 16. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import Icon from '#lib/components/Icon.svelte';
    import Spinner from '#lib/components/Spinner.svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import type { HtmlViewer } from './html-viewer.svelte.ts';

    interface Props {
        v:      HtmlViewer;
        name:   string;
        /** Take the keys as it opens, so the arrows and Page Down scroll it. */
        focus?: boolean;
    }

    let { v, name, focus = false }: Props = $props();

    // The document's nodes put in the page once, then scrolled to where it opens.
    $effect(() => {
        const page = v.page, doc = v.doc;
        if (!page || !doc) return;
        page.replaceChildren(doc.cloneNode(true));
        untrack(() => requestAnimationFrame(() => v.started()));
    });

    $effect(() => {
        if (focus && v.doc && v.scroller) v.scroller.focus({ preventScroll: true });
    });

    // Scrolling and Ctrl+wheel heard for the viewer shown, and no longer once it's gone: Full
    // Screen's page scrolls as it fades out, after it's been destroyed.
    $effect(() => {
        const viewer = v, s = v.scroller;
        if (!s) return;
        const scroll = () => viewer.scrolled();
        const wheel = (e: WheelEvent) => {
            if (!(e.ctrlKey || e.metaKey)) return;
            e.preventDefault();
            viewer.zoomTo(viewer.stepped(e.deltaY < 0 ? 1 : -1));
        };
        s.addEventListener('scroll', scroll, { passive: true });
        s.addEventListener('wheel', wheel, { passive: false });
        return () => {
            s.removeEventListener('scroll', scroll);
            s.removeEventListener('wheel', wheel);
        };
    });

</script>

{#if v.doc}
    <div class="hp" bind:this={v.scroller} tabindex="-1" role="document" aria-label={name}>
        <div class="hp-page" bind:this={v.page} style:font-size="{v.zoom}rem"></div>
    </div>
{:else if v.error}
    <div class="hp-centre">
        <Icon icon="lucide:file-x" size="1.5rem" />
        <div>{t("{name} can't be shown.", { name })}</div>
        <div class="hp-muted" translate="no">{v.error}</div>
    </div>
{:else}
    <div class="hp-centre"><Spinner /></div>
{/if}

<style>

    .hp {
        flex:       1;
        min-height: 0;
        overflow:   auto;
        outline:    none;
        background: var(--colour-bg-subtle);
    }

    .hp-page {
        max-inline-size: 46em;
        margin-inline:   auto;
        margin-block:    var(--space-lg);
        padding:         var(--space-xl) var(--space-2xl);
        line-height:     1.6;
        color:           var(--colour-text-primary);
        background:      var(--colour-bg-surface);
        border:          var(--border-width-sm) solid var(--colour-border-default);
        border-radius:   var(--radius-md);
        overflow-wrap:   anywhere;
    }

    /* The document's own elements, which the base layer would style as the window's. */
    .hp-page :global(:is(h1, h2, h3, h4, h5, h6)) {
        margin-block:  1.2em 0.5em;
        line-height:   1.25;
        font-weight:   var(--font-weight-semibold);
        color:         var(--colour-text-primary);
    }

    .hp-page :global(h1) { font-size: 1.8em; }
    .hp-page :global(h2) { font-size: 1.45em; }
    .hp-page :global(h3) { font-size: 1.2em; }
    .hp-page :global(:is(h4, h5, h6)) { font-size: 1em; }

    .hp-page :global(:is(p, ul, ol, blockquote, pre, table)) {
        margin-block: 0 0.8em;
        font-size:    1em;
    }

    .hp-page :global(:is(ul, ol)) {
        padding-inline-start: 1.6em;
        border:               none;
        list-style:           revert;
    }

    .hp-page :global(li) {
        font-size: 1em;
        border:    none;
        padding:   0;
    }

    .hp-page :global(blockquote) {
        margin-inline:        0;
        padding-inline-start: 1em;
        border-inline-start:  0.25em solid var(--colour-border-default);
        color:                var(--colour-text-secondary);
    }

    .hp-page :global(pre) {
        padding:       0.75em 1em;
        overflow:      auto;
        background:    var(--colour-bg-subtle);
        border-radius: var(--radius-sm);
    }

    .hp-page :global(code) {
        font-family: var(--font-family-mono);
        font-size:   0.875em;
    }

    .hp-page :global(table) {
        display:         block;
        overflow-x:      auto;
        border-collapse: collapse;
    }

    .hp-page :global(:is(th, td)) {
        font-size:      1em;
        padding:        0.25em 0.75em;
        border:         var(--border-width-sm) solid var(--colour-border-default);
        vertical-align: top;
        text-align:     start;
    }

    .hp-page :global(th) {
        font-size:      1em;
        text-transform: none;
        letter-spacing: normal;
        font-weight:    var(--font-weight-semibold);
        background:  var(--colour-bg-subtle);
    }

    .hp-page :global(img) {
        max-inline-size: 100%;
        block-size:      auto;
    }

    .hp-page :global(hr) {
        border:           none;
        border-block-end: var(--border-width-sm) solid var(--colour-border-default);
        margin-block:     1.5em;
    }

    .hp-page :global(a) { color: var(--colour-text-link); }

    /* Found words, as a PDF's are marked. Inside the page only: a bare `::highlight()` is every
       element's, and restyling all of them slowed opening a big graph by a third (H85). */
    .hp-page :global(::highlight(doc-found)) {
        background: color-mix(in srgb, var(--colour-state-highlight) 60%, transparent);
    }

    .hp-page :global(::highlight(doc-current)) {
        background: color-mix(in srgb, var(--colour-primary) 55%, transparent);
    }

    .hp-centre {
        flex:            1;
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-sm);
        padding:         var(--space-xl);
        text-align:      center;
    }

    .hp-muted { color: var(--colour-text-tertiary); }

</style>
