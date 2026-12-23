<!-- The print page (docs/editors/layout-editor/running-and-rendering.md#rendering): a layout's
     pages at their size, as Render Layout's own browser opens it, signed in by its one-time pass.
     It asks the engine what to draw (`/api/print`), draws it with the Layout Editor's components in
     its theme and side (`PrintPage.svelte`, docs/editors/layout-editor/pages.md#its-theme), and
     says on <html> when it's done, so the engine prints it: `data-print` is `ready` with
     `data-pages`, or `error` with `data-print-error`. A Layout's pages are drawn one after
     another, each over its Document Template, which is given the values of the layout's parameters of
     its names (`templates`, by key); another type is one page. Each copy of them (a mail merge's,
     one per item) has its own values and what the engine's runs of its data sources gave
     (docs/editors/layout-editor/running-and-rendering.md#filling), its pages numbered by
     themselves; it runs none. Nothing from the web is fetched: a picture, a video, a sound or a
     map from it is drawn as an empty frame, and its address left in `window.jigSkipped` for Render
     Layout's answer (`printing`). Its charts are drawn still, and it's done once they're drawn
     (`chart-drawing.ts`). Asked for charts instead (Make PDF's, docs/graph/charts.md#in-a-pdf), it
     draws each as SVG (`chart-svg.ts`) and leaves them in `window.jigCharts` for the engine to
     read, an SVG each or null for one that couldn't be drawn. -->
<script lang="ts">

    import { onMount, tick } from 'svelte';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { chartsDrawn } from '#lib/components/chart-drawing.ts';
    import { motion } from '#lib/components/motion.svelte.ts';
    import { printing } from '#lib/components/web-pictures.svelte.ts';
    import PrintPage from '#lib/editors/layout/PrintPage.svelte';
    import { applyFonts, loadFonts } from '#lib/editors/theme/fonts.svelte.ts';
    import { loadThemes } from '#lib/editors/theme/themes.svelte.ts';
    import { findLayout, loadLayoutDoc, loadLayouts, WidgetInstance, type LayoutPage } from '#lib/editors/layout/layouts.svelte.ts';
    import { still, type Gave, type Values } from '#lib/editors/layout/still.ts';

    interface Copy {
        values: Values;
        /** Each Document Template's parameters' values, by its key. */
        templates?: Record<string, Values>;
        sources?: Gave;
        /** What each Document Template's data sources gave, by its key. */
        template_sources?: Record<string, Gave>;
        /** What the widgets inside its Widget and Repeat components gave, by their path, and
            inside each Document Template's, by its key. */
        inner?: Record<string, Gave>;
        template_inner?: Record<string, Record<string, Gave>>;
    }

    interface Job {
        layout: string;
        copies: Copy[];
    }

    /** Charts to draw as SVG, each an ECharts option, at one size in CSS pixels. */
    interface Charts {
        charts: unknown[];
        width:  number;
        height: number;
    }

    /** A copy as it's drawn: the layout's instance and each Document Template's, by key (one that's
        missing, or isn't a template, has none). */
    interface Drawn {
        inst:      WidgetInstance;
        templates: Record<string, WidgetInstance>;
    }

    let job = $state<Job | null>(null);

    const def = $derived(job ? findLayout(job.layout) : undefined);

    let copies = $state.raw<Drawn[]>([]);

    /** What's drawn: a Layout's pages, or another type's components as one page. */
    const pages = $derived<LayoutPage[]>(def ? (def.type === 'layout' ? def.pages : [{ id: 'page', components: def.components, notes: '', template: null }]) : []);

    const root = document.documentElement;

    function said(state: 'ready' | 'error', why = '') {
        if (why) root.dataset.printError = why;
        root.dataset.print = state;
    }

    // Every picture loaded, or failed: what's drawn is what's printed.
    function pictures(): Promise<unknown> {
        const waiting = [...document.images].filter((img) => !img.complete);
        return Promise.all(waiting.map((img) => new Promise((done) => {
            img.addEventListener('load', done, { once: true });
            img.addEventListener('error', done, { once: true });
        })));
    }

    const frame = () => new Promise((done) => requestAnimationFrame(done));

    async function drawCharts(asked: Charts) {
        const { chartSvg } = await import('#lib/components/chart-svg.ts');
        await document.fonts.ready;
        const drawn: (string | null)[] = [];
        for (const option of asked.charts) drawn.push(await chartSvg(option, asked.width, asked.height).catch(() => null));
        (window as unknown as { jigCharts: (string | null)[] }).jigCharts = drawn;
        root.dataset.pages = String(drawn.length);
        said('ready');
    }

    onMount(async () => {
        root.setAttribute('data-theme', 'light');
        // A chart drawn still, at once, as a page is printed.
        motion.preferred = true;
        printing.on = true;
        try {
            const res = await fetch('/api/print');
            if (!res.ok) throw new Error(((await res.json().catch(() => null)) as { detail?: string } | null)?.detail ?? `engine responded ${res.status}`);
            const asked = (await res.json()) as Job | Charts;
            // The fonts added to JIG, for a theme that names them (docs/library/fonts.md), and the
            // themes a layout and its templates are drawn in.
            await Promise.all([loadFonts(), loadThemes()]);
            applyFonts();
            if ('charts' in asked) return await drawCharts(asked);
            const got = asked;
            const keys = [...new Set(got.copies.flatMap((c) => Object.keys(c.templates ?? {})))];
            await Promise.all([loadLayouts(), loadLayoutDoc(got.layout), ...keys.map((k) => loadLayoutDoc(k))]);
            const found = findLayout(got.layout);
            if (!found?.page) throw new Error(found ? `${found.name} has no page size` : `There's no layout ${got.layout}`);
            const templated = keys.filter((k) => findLayout(k)?.type === 'page_template');
            copies = got.copies.map((c, i) => ({
                inst: still(got.layout, c.values, c.sources, `print/${i}`, c.inner),
                templates: Object.fromEntries(templated.map((k) => [k, still(k, c.templates?.[k] ?? {}, c.template_sources?.[k], `print/${i}/${k}`, c.template_inner?.[k])]))
            }));
            const style = document.createElement('style');
            style.textContent = `@page { size: ${found.page.w}px ${found.page.h}px; margin: 0; }`;
            document.head.append(style);
            job = got;
            await tick();
            await document.fonts.ready;
            await pictures();
            await chartsDrawn();
            await frame();
            await frame();
            root.dataset.pages = String(pages.length * copies.length);
            (window as unknown as { jigSkipped: string[] }).jigSkipped = [...printing.skipped];
            said('ready');
        } catch (e) {
            said('error', e instanceof Error ? e.message : String(e));
        }
    });

</script>

<svelte:head>
    <title>{def ? def.name : t('Print')}</title>
</svelte:head>

{#if def?.page && copies.length}
    <div class="print" translate="no">
        {#each copies as copy, ci (ci)}
            {#each pages as p, i (p.id)}
                <PrintPage inst={copy.inst} size={def.page} components={p.components} number={i + 1} count={pages.length} template={p.template ? copy.templates[p.template] : undefined} />
            {/each}
        {/each}
    </div>
{/if}

<style>

    :global(html),
    :global(body) {
        margin:     0;
        padding:    0;
        background: none;
    }

    .print {
        display:        flex;
        flex-direction: column;
        width:          max-content;
    }

</style>
