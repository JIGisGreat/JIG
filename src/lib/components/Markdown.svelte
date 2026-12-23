<!-- Markdown, rendered (GitHub's flavour: tables, task lists, fenced code). Raw HTML in the text is
     shown as text, never run, and only http(s) and mailto links are made, so text from a model or
     a file can't put anything on the page. Links open in a new tab. A picture from the web loads
     only when it's clicked, as a button naming its host, so text a model wrote can't send what it
     read to a server by fetching a picture's address, unless Preferences › Interface › Pictures
     from the Web allows its site or every site (`web-pictures.svelte.ts`). A picture `resolve` gives a source for is shown at once
     (the app's `enginePicture`, for pictures on the engine's machine), and one that can't be found
     says so. `compact` sizes it for dense UIs such as chat replies. A page of documents (the Docs
     editor's) gives `anchors`, each heading's GitHub anchor as `data-anchor`, `breaks={false}`, and
     `follows` with `onfollow`, the links it follows in place rather than in a new tab. A published
     page of a site gives `site`, which makes its own links (relative, `/about/`, a page kept by
     what it is) into addresses opened in the same tab; nothing else gives it. A `chart`
     fence of ECharts options in JSON is drawn as a chart (`markdown-charts.ts`, the Chart component
     loaded with the first one). -->
<script lang="ts">

    import { Marked, type Tokens } from 'marked';
    import { SvelteSet } from 'svelte/reactivity';
    import { t, tip } from '#lib/i18n/i18n.svelte.ts';
    import { markBidiHtml } from '#lib/utils/bidi.ts';
    import { escapeHtml } from '#lib/utils/escape_html.ts';
    import { markdownParts } from './markdown-charts.ts';
    import { pictureAllowed, pictureHost, pictureShown, printing } from './web-pictures.svelte.ts';

    interface Props {
        /** The Markdown text. */
        source:   string;
        /** Dense UIs: the compact font size and tighter spacing. */
        compact?: boolean;
        /** Where a picture is shown from at once, and what it's called if it isn't found; null
         *  leaves it a button that loads it. For text the user keeps, such as a task's notes. */
        resolve?: (href: string) => { src: string; where: string } | null;
        /** A line break in the text is one on the page, as chat has it; false for GitHub's. */
        breaks?:  boolean;
        /** Headings carry their GitHub anchor (`data-anchor`), as the docs site makes them. */
        anchors?: boolean;
        /** The links followed in place, by `onfollow`, whatever they point at. */
        follows?: (href: string) => boolean;
        onfollow?: (href: string) => void;
        /** A published page's own links: the address a link goes to in the same tab, or null for
         *  one that isn't the site's, which is then made only if it's the web's or an email's. */
        site?: (href: string) => string | null;
        /** Its body text's own type, colour and alignment as an inline style, over its own; its
         *  headings keep their sizes relative to it (a layout's Markdown). */
        style?: string;
    }

    let {
        source,
        compact = false,
        resolve,
        breaks = true,
        anchors = false,
        follows,
        onfollow,
        site,
        style,
    }: Props = $props();

    const ENTITIES: Record<string, string> = { amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'" };

    /** GitHub's anchor for a heading, from its rendered HTML, as `scripts/release/docs.mjs` and
        the engine's `doc_set.anchor` make it: the text lower case, punctuation dropped, spaces
        made hyphens, and `-1`, `-2`… after a repeat. */
    function slug(html: string, seen: Map<string, number>): string {
        const base = html
            .replace(/<[^>]*>/g, '')
            .replace(/&(amp|lt|gt|quot|#39);/g, (_, name: string) => ENTITIES[name])
            .toLowerCase()
            .replace(/[^\p{L}\p{N}\s_-]/gu, '')
            .replace(/\s/g, '-');
        const count = seen.get(base) ?? 0;
        seen.set(base, count + 1);
        return count ? `${base}-${count}` : base;
    }

    const safe = (href: string) => (/^(https?:|mailto:)/i.test(href.trim()) ? href.trim() : null);

    /** Pictures clicked to load, by address: kept as the text grows while a reply streams. */
    const loaded = new SvelteSet<string>();

    let root = $state<HTMLDivElement>();

    // One listener for every picture's button, as they're drawn from the HTML.
    $effect(() => {
        const el = root;
        if (!el) return;
        const click = (e: MouseEvent) => {
            const button = (e.target as Element).closest<HTMLElement>('button.md-picture');
            if (!button?.dataset.src) return;
            loaded.add(button.dataset.src);
            pictureShown(button.dataset.src);
        };
        // A picture `resolve` gave that isn't there says so, in its place (errors don't bubble).
        const missing = (e: Event) => {
            const img = e.target;
            if (!(img instanceof HTMLImageElement) || !img.dataset.where) return;
            const note = document.createElement('div');
            note.className = 'md-missing';
            note.textContent = img.alt ? t('Picture not found: “{name}”', { name: img.alt }) : t('Picture not found');
            note.dataset.tooltip = img.dataset.where;
            img.replaceWith(note);
        };
        // A link followed in place.
        const follow = (e: MouseEvent | KeyboardEvent) => {
            if (e instanceof KeyboardEvent && e.key !== 'Enter') return;
            const a = (e.target as Element).closest<HTMLElement>('a[data-follow]');
            if (!a) return;
            e.preventDefault();
            onfollow?.(a.dataset.follow ?? '');
        };
        el.addEventListener('click', click);
        el.addEventListener('click', follow);
        el.addEventListener('keydown', follow);
        el.addEventListener('error', missing, true);
        return () => {
            el.removeEventListener('click', click);
            el.removeEventListener('click', follow);
            el.removeEventListener('keydown', follow);
            el.removeEventListener('error', missing, true);
        };
    });

    /** Each render's anchors so far, for repeats. */
    let seen = new Map<string, number>();

    const md = $derived(new Marked({
        gfm: true,
        breaks,
        renderer: {
            heading(token: Tokens.Heading) {
                const text = this.parser.parseInline(token.tokens);
                // Its anchor without raw HTML, which is shown as text here but read as tags by
                // GitHub and the engine (`doc_set.plain`).
                const at = anchors ? ` data-anchor="${escapeHtml(slug(this.parser.parseInline(token.tokens.filter((x) => x.type !== 'html')), seen))}"` : '';
                return `<h${token.depth}${at}>${text}</h${token.depth}>\n`;
            },
            html(token: Tokens.HTML | Tokens.Tag) {
                return escapeHtml(token.text);
            },
            link(token: Tokens.Link) {
                const text = this.parser.parseInline(token.tokens);
                // No href: the page's own path, opened in a new tab, would be the window's URL.
                if (follows?.(token.href)) return `<a role="link" tabindex="0" data-follow="${escapeHtml(token.href)}">${text}</a>`;
                const title = token.title ? ` title="${escapeHtml(token.title)}"` : '';
                const own = site?.(token.href);
                if (own) return `<a href="${escapeHtml(own)}"${title}>${text}</a>`;
                const href = safe(token.href);
                if (!href) return text;
                return `<a href="${escapeHtml(href)}"${title} target="_blank" rel="noopener noreferrer">${text}</a>`;
            },
            image(token: Tokens.Image) {
                const shown = resolve?.(token.href);
                if (shown) {
                    const where = escapeHtml(shown.where);
                    return `<img src="${escapeHtml(shown.src)}" alt="${escapeHtml(token.text)}" data-where="${where}" data-tooltip="${where}" loading="lazy">`;
                }
                const href = safe(token.href);
                if (!href || href.startsWith('mailto:')) return escapeHtml(token.text);
                if (!loaded.has(href) && !pictureAllowed(href)) {
                    // Rendered by Render Layout: an empty frame, its address in its answer.
                    if (printing.on) return `<span class="md-picture-frame" role="img" aria-label="${escapeHtml(token.text)}"></span>`;
                    const host = pictureHost(href);
                    const label = token.text ? t('Show picture “{name}” from {host}', { name: token.text, host }) : t('Show picture from {host}', { host });
                    return `<button type="button" class="md-picture" data-src="${escapeHtml(href)}">${escapeHtml(label)}</button>`;
                }
                return `<img src="${escapeHtml(href)}" alt="${escapeHtml(token.text)}" loading="lazy" referrerpolicy="no-referrer">`;
            }
        }
    }));

    /** The charts drawn, by their text, so one isn't drawn again as a reply streams on after it. */
    const kept = new Map<string, Record<string, unknown>>();

    const parts = $derived.by(() => {
        seen = new Map();
        // Bidirectional controls in the text are shown rather than obeyed (`utils/bidi.ts`).
        const mark = (code: string) => tip('Control character {code}', { code });
        return markdownParts(md, source ?? '', kept).map((p) => ('html' in p ? { ...p, html: markBidiHtml(p.html, mark) } : p));
    });

    /** The Chart component, loaded with the first chart. */
    const chartComponent = () => import('./Chart.svelte');

</script>

<div class="md" class:md--compact={compact} {style} bind:this={root}>
    {#each parts as part, i (i)}
        {#if 'html' in part}
            <!-- eslint-disable-next-line svelte/no-at-html-tags -- HTML in the text is escaped above -->
            <div class="md-part">{@html part.html}</div>
        {:else}
            <div class="md-chart" translate="no">
                {#await chartComponent() then { default: Chart }}<Chart option={part.chart} />{/await}
            </div>
        {/if}
    {/each}
</div>

<style>

    .md {
        --md-font-size: var(--font-size-md);
        --md-gap:       var(--space-sm);

        display:        flex;
        flex-direction: column;
        gap:            var(--md-gap);
        min-width:      0;
        color:          var(--colour-text-primary);
        font-family:    var(--font-family-body);
        font-size:      var(--md-font-size);
        line-height:    var(--font-leading-relaxed);
        overflow-wrap:  anywhere;
    }

    /* A run of text between charts: its elements are the column's own. */
    .md-part { display: contents; }

    .md-chart { min-inline-size: 0; }

    .md--compact {
        --md-font-size: var(--font-size-sm);
        --md-gap:       var(--space-xs);
    }

    /* The base layer styles these elements for pages; here they follow the text around them. */
    .md :global(:is(p, span, li, td, th, a, strong, em, del)) {
        font-family: inherit;
        font-size:   inherit;
        line-height: inherit;
    }

    .md :global(p)  { margin: 0; padding: 0; color: inherit; }
    .md :global(.bidi-mark) { color: var(--colour-feedback-error); font-weight: var(--font-weight-bold); cursor: help; }
    .md :global(a)  { color: var(--colour-text-link); text-decoration: underline; }
    .md :global(a[data-follow]) { cursor: pointer; }
    .md :global(a[data-follow]:focus-visible) { outline: none; box-shadow: var(--shadow-focus-ring); }

    .md :global(:is(h1, h2, h3, h4, h5, h6)) {
        margin:      var(--space-2xs) 0 0;
        color:       inherit;
        font-family: inherit;
        line-height: var(--font-leading-tight, 1.3);
    }

    .md :global(h1) { font-size: 1.5em; }
    .md :global(h2) { font-size: 1.3em; }
    .md :global(h3) { font-size: 1.15em; }
    .md :global(:is(h4, h5, h6)) { font-size: 1em; }

    .md :global(:is(ul, ol)) {
        display:             flex;
        flex-direction:      column;
        gap:                 var(--space-3xs);
        margin:              0;
        padding-inline-start:        1.4em;
        list-style-position: outside;
        color:               inherit;
        font-size:           inherit;
    }

    /* The base layer puts a list's markers inside; here they hang outside, so an item that's a
       paragraph keeps its marker on its first line. */
    .md :global(li) {
        margin:              0;
        padding:             0;
        color:               inherit;
        list-style-position: outside;
    }

    .md :global(li > :is(ul, ol)) { margin-top: var(--space-3xs); }
    .md :global(li:has(> input[type='checkbox'])) { list-style: none; margin-inline-start: -1.4em; }

    .md :global(code) {
        padding:       0.1em 0.3em;
        border:        none;
        border-radius: var(--radius-sm);
        background:    var(--colour-bg-subtle);
        color:         var(--colour-text-primary);
        font-family:   var(--font-family-mono);
        font-size:     0.9em;
    }

    .md :global(pre) {
        margin:      0;
        padding:     var(--space-sm);
        overflow-x:  auto;
        border:      var(--border-width-sm) solid var(--colour-border-default);
        border-radius: var(--radius-md);
        background:  var(--colour-bg-subtle);
        font-size:   0.9em;
        line-height: var(--font-leading-normal);
    }

    .md :global(pre code) {
        padding:    0;
        background: none;
        font-size:  inherit;
    }

    .md :global(blockquote) {
        margin:        0;
        padding:       var(--space-2xs) var(--space-sm);
        border-inline-start:   var(--border-width-lg) solid var(--colour-border-strong, var(--colour-border-default));
        border-radius: 0;
        background:    none;
        color:         var(--colour-text-secondary);
    }

    .md :global(blockquote p) { font-family: inherit; font-style: normal; color: inherit; }

    .md :global(table) {
        width:           auto;
        min-width:       0;
        border-collapse: collapse;
        font-size:       inherit;
    }

    .md :global(:is(th, td)) {
        padding: var(--space-3xs) var(--space-xs);
        border:  var(--border-width-sm) solid var(--colour-border-default);
        text-align: start;
    }

    /* A heading as it's written, not the base layer's capitals for a page's tables. */
    .md :global(th) {
        background:     var(--colour-bg-subtle);
        color:          inherit;
        font-weight:    var(--font-weight-semibold);
        text-transform: none;
        letter-spacing: normal;
    }

    .md :global(hr) {
        width:      100%;
        margin:     0;
        border:     none;
        border-top: var(--border-width-sm) solid var(--colour-border-default);
    }

    .md :global(img) { max-width: 100%; border-radius: var(--radius-md); }

    .md :global(.md-missing) {
        align-self:    flex-start;
        padding:       var(--space-3xs) var(--space-xs);
        border:        var(--border-width-sm) dashed var(--colour-border-default);
        border-radius: var(--radius-md);
        color:         var(--colour-text-tertiary);
    }

    .md :global(button.md-picture) {
        align-self:    flex-start;
        padding:       var(--space-3xs) var(--space-xs);
        border:        var(--border-width-sm) dashed var(--colour-border-default);
        border-radius: var(--radius-md);
        background:    var(--colour-bg-subtle);
        color:         var(--colour-text-secondary);
        font:          inherit;
        text-align:    start;
        cursor:        pointer;
    }

    .md :global(.md-picture-frame) {
        display:       block;
        width:         100%;
        height:        6rem;
        border:        var(--border-width-sm) dashed var(--colour-border-default);
        border-radius: var(--radius-md);
    }

    .md :global(button.md-picture:hover) { color: var(--colour-text-primary); }
    .md :global(button.md-picture:focus-visible) { outline: none; box-shadow: var(--shadow-focus-ring); }

</style>
