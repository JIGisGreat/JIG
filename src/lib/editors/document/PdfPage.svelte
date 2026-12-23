<!-- One page of a PDF in a Document Viewer (docs/editors/document-viewer.md#pdfs): drawn by pdf.js on
     a canvas at the screen's resolution, its text over it in a layer that can be selected and
     copied, and the words found marked in it, and its links within the PDF over that, which go
     to their place; a link out of it isn't followed. Drawn again when the zoom changes, the old
     drawing kept until the new one is ready. -->
<script lang="ts">

    import { untrack } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { pieces, type Item } from './pdf-find.ts';
    import { PDF_TO_CSS, type PdfViewer } from './pdf-viewer.svelte.ts';

    interface Props {
        v:      PdfViewer;
        number: number;
    }

    let { v, number }: Props = $props();

    /** The most pixels a page's canvas has, as pdf.js's viewer limits it. */
    const MAX_PIXELS = 2 ** 24;

    let box = $state<HTMLDivElement>();
    let layer = $state<HTMLDivElement>();
    /** The text layer's strings, once drawn: what the marks are cut from. */
    let strings = $state.raw<string[] | null>(null);
    let divs: HTMLElement[] = [];

    const size = $derived(v.sizes[number - 1] ?? [612, 792]);
    const top = $derived(v.offsets[number - 1] ?? 0);

    type Viewport = ReturnType<Awaited<ReturnType<NonNullable<typeof v.doc>['getPage']>>['getViewport']>;

    /** The page's links to places in the PDF, each a link over where it's drawn that goes there.
        A link to the web, a file or a script isn't drawn, so it isn't followed
        (docs/editors/document-viewer.md#pdfs). */
    async function internalLinks(viewport: Viewport, viewer: PdfViewer): Promise<HTMLElement[]> {
        const out: HTMLElement[] = [];
        for (const { rect, place } of await viewer.links(number)) {
            const [x1, y1] = viewport.convertToViewportPoint(rect[0], rect[1]);
            const [x2, y2] = viewport.convertToViewportPoint(rect[2], rect[3]);
            const link = document.createElement('a');
            link.className = 'pp-link';
            link.href = `#page=${place.page}`;
            link.setAttribute('aria-label', t('Go to page {n}', { n: place.page }));
            Object.assign(link.style, {
                left: `${Math.min(x1, x2)}px`, top: `${Math.min(y1, y2)}px`,
                width: `${Math.abs(x2 - x1)}px`, height: `${Math.abs(y2 - y1)}px`
            });
            link.addEventListener('click', (e) => {
                e.preventDefault();
                viewer.goToPlace(place);
            });
            out.push(link);
        }
        return out;
    }

    $effect(() => {
        const zoom = v.zoom;
        const doc = v.doc;
        const lib = v.lib;
        const viewer = v;
        if (!doc || !lib || !box || !layer) return;
        let cancelled = false;
        let task: { cancel(): void } | null = null;
        let text: { cancel(): void } | null = null;
        void (async () => {
            const page = await doc.getPage(number);
            if (cancelled) return;
            const raw = page.getViewport({ scale: 1 });
            untrack(() => v.sized(number, raw.width, raw.height));
            const viewport = page.getViewport({ scale: zoom * PDF_TO_CSS });
            const ratio = Math.min(devicePixelRatio || 1, Math.sqrt(MAX_PIXELS / (viewport.width * viewport.height)));
            const canvas = document.createElement('canvas');
            canvas.width = Math.floor(viewport.width * ratio);
            canvas.height = Math.floor(viewport.height * ratio);
            const render = page.render({ canvas, viewport, transform: ratio === 1 ? undefined : [ratio, 0, 0, ratio, 0, 0] });
            task = render;
            await render.promise;
            if (cancelled) return;
            box!.querySelector('canvas')?.remove();
            box!.prepend(canvas);
            const content = await v.text(number);
            if (cancelled) return;
            const div = document.createElement('div');
            div.className = 'pp-text';
            const drawn = new lib.TextLayer({ textContentSource: content, container: div, viewport });
            text = drawn;
            await drawn.render();
            if (cancelled) return;
            const links = await internalLinks(viewport, viewer);
            if (cancelled) return;
            layer!.replaceChildren(div, ...links);
            divs = drawn.textDivs;
            strings = drawn.textContentItemsStr.slice();
        })().catch(() => undefined); // a drawing cancelled, or a page that can't be: left blank
        return () => {
            cancelled = true;
            task?.cancel();
            text?.cancel();
        };
    });

    /** The hits on this page, and which of them is the one shown. */
    const mine = $derived.by(() => {
        const list = v.hits.flatMap((h, i) => (h.page === number ? [{ h, i }] : []));
        return { matches: list.map((m) => m.h), current: list.findIndex((m) => m.i === v.current) };
    });

    let marked: number[] = [];

    $effect(() => {
        const items = strings;
        const { matches, current } = mine;
        if (!items) return;
        for (const i of marked) if (divs[i]) divs[i].textContent = items[i];
        const cut = pieces(matches, items.map((str): Item => ({ str })));
        for (const [i, list] of cut) {
            const div = divs[i];
            if (!div) continue;
            const str = items[i];
            const parts: Node[] = [];
            let at = 0;
            for (const [from, to, n] of list) {
                if (from > at) parts.push(document.createTextNode(str.slice(at, from)));
                const mark = document.createElement('mark');
                mark.className = n === current ? 'pp-hit pp-hit--current' : 'pp-hit';
                mark.textContent = str.slice(from, to);
                parts.push(mark);
                at = to;
            }
            if (at < str.length) parts.push(document.createTextNode(str.slice(at)));
            div.replaceChildren(...parts);
        }
        marked = [...cut.keys()];
    });

    // The hit shown, scrolled into view once each time it's moved to.
    let revealed = 0;
    $effect(() => {
        const r = v.reveal;
        if (!strings || mine.current < 0 || r === revealed) return;
        revealed = r;
        layer?.querySelector('.pp-hit--current')?.scrollIntoView({ block: 'center', inline: 'nearest' });
    });

</script>

<div
    class="pp"
    bind:this={box}
    style:inset-block-start="{top}px"
    style:inline-size="{size[0] * PDF_TO_CSS * v.zoom}px"
    style:block-size="{size[1] * PDF_TO_CSS * v.zoom}px"
    style:--total-scale-factor={v.zoom * PDF_TO_CSS}
    data-page={number}
>
    <div class="pp-layer" bind:this={layer}></div>
</div>

<style>

    /* Placed by the viewer at its top, centred. */
    .pp {
        position:         absolute;
        inset-inline:     0;
        margin-inline:    auto;
        background:       white;
        box-shadow:       var(--shadow-md);
        --scale-round-x:  1px;
        --scale-round-y:  1px;
    }

    .pp :global(canvas) {
        position:   absolute;
        inset:      0;
        inline-size: 100%;
        block-size:  100%;
    }

    .pp-layer {
        position: absolute;
        inset:    0;
    }

    /* pdf.js's text layer, as its viewer styles it: the text where the page draws it, unseen
       but for what's selected and found. */
    .pp :global(.pp-text) {
        position:        absolute;
        inset:           0;
        overflow:        clip;
        line-height:     1;
        text-align:      initial;
        letter-spacing:  normal;
        word-spacing:    normal;
        text-size-adjust: none;
        forced-color-adjust: none;
        transform-origin: 0 0;
        z-index:         0;
        --min-font-size: 1;
        --text-scale-factor: calc(var(--total-scale-factor) * var(--min-font-size));
        --min-font-size-inv: calc(1 / var(--min-font-size));
    }

    .pp :global(.pp-text :is(span, br)) {
        position:         absolute;
        color:            transparent;
        white-space:      pre;
        cursor:           text;
        transform-origin: 0% 0%;
        user-select:      text;
        /* The window's resets size bare spans; these are the PDF's. */
        font-size:        calc(var(--text-scale-factor) * var(--font-height));
        line-height:      1;
    }

    .pp :global(.pp-text > :not(.markedContent)) {
        z-index:       1;
        --font-height: 0;
        --scale-x:     1;
        --rotate:      0deg;
        transform:     rotate(var(--rotate)) scaleX(var(--scale-x)) scale(var(--min-font-size-inv));
    }

    .pp :global(.pp-text ::selection) {
        background: color-mix(in srgb, AccentColor, transparent 50%);
        color:      transparent;
    }

    .pp :global(.pp-text br::selection) { background: transparent; }

    .pp :global(.pp-text .endOfContent) {
        display:     block;
        position:    absolute;
        inset:       100% 0 0;
        z-index:     0;
        cursor:      default;
        user-select: none;
    }

    .pp :global(.pp-text.selecting .endOfContent) { inset-block-start: 0; }

    /* A link within the PDF, over the text where the page draws it. */
    .pp :global(.pp-link) {
        position:      absolute;
        z-index:       2;
        border-radius: var(--radius-xs);
        cursor:        pointer;
    }

    .pp :global(.pp-link:hover) {
        background: color-mix(in srgb, var(--colour-primary) 15%, transparent);
    }

    .pp :global(.pp-link:focus-visible) {
        outline:    none;
        box-shadow: var(--shadow-focus-ring);
    }

    .pp :global(.pp-hit) {
        margin:        -1px;
        padding:       1px;
        border-radius: var(--radius-xs);
        background:    color-mix(in srgb, var(--colour-state-highlight) 60%, transparent);
        color:         transparent;
    }

    .pp :global(.pp-hit--current) {
        background: color-mix(in srgb, var(--colour-primary) 55%, transparent);
    }

</style>
