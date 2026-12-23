<!-- A chart or graph from an Apache ECharts option (docs/graph/charts.md#the-chart-component):
     cleaned first (`chart-clean.ts`), so a chart from an agent or a file can't run or fetch
     anything, given JIG's defaults (`chart-defaults.ts`) and drawn in the theme's colours
     (`chart-theme.ts`), read again when the look changes. ECharts is loaded when the first chart
     is shown (`echarts.ts`). A picture from the web in it waits for *Show pictures*, as one in
     Markdown does; on the print page it's left out, with no button (`printing`). -->
<script lang="ts">

    import { onMount, untrack } from 'svelte';
    import { SvelteSet } from 'svelte/reactivity';
    import type { ECharts } from 'echarts/core';
    import Button from './Button.svelte';
    import { cleanChart } from './chart-clean.ts';
    import { withDefaults } from './chart-defaults.ts';
    import { loadMaps, mapsIn, shipped, withMaps } from './chart-maps.ts';
    import { localLook, lookKey } from './chart-look.svelte.ts';
    import { canvasScale } from './canvas-scale.svelte.ts';
    import { chartTheme } from './chart-theme.ts';
    import { drawingChart } from './chart-drawing.ts';
    import { reduced } from './motion.svelte.ts';
    import { pictureAllowed, pictureHost, pictureShown, printing } from './web-pictures.svelte.ts';
    import { listOf } from '#lib/utils/list.ts';
    import { t } from '#lib/i18n/i18n.svelte.ts';

    interface Props {
        /** The chart: an ECharts option, as the `chart` type holds one. */
        option: unknown;
        /** Its height, a CSS length; it's as wide as its container. */
        height?: string;
        /** What the chart shows, for screen readers, over ECharts' own description. */
        aria_label?: string;
        /** Told how long the chart took to draw, in milliseconds, each time it's drawn. */
        ondrawn?: (ms: number) => void;
    }

    let { option, height = '16rem', aria_label, ondrawn }: Props = $props();

    let box: HTMLDivElement;
    let chart = $state.raw<ECharts | null>(null);
    let addMap: ((name: string, geoJSON: Record<string, unknown>) => void) | null = null;
    let failed = $state('');
    /** Whether any of it is in view: one out of view takes a new look when it comes back. */
    let inView = $state(true);

    /** Pictures from the web shown by a click here, by address. */
    const shown = new SvelteSet<string>();

    const cleaned = $derived(cleanChart(option, (href) => shown.has(href) || pictureAllowed(href)));
    const hosts = $derived(cleaned ? [...new Set(cleaned.held.map(pictureHost))] : []);
    /** Resolution Scale, which the theme's text grows with: a title's and a legend's room too. */
    const scale = $derived(canvasScale().k);

    /** Says it's drawn, for a page that's printed (`chart-drawing.ts`). */
    let settled = () => {};

    function showPictures(): void {
        for (const href of cleaned?.held ?? []) {
            shown.add(href);
            pictureShown(href);
        }
    }

    onMount(() => {
        let gone = false;
        let made: ECharts | null = null;
        settled = drawingChart();
        const resize = new ResizeObserver(() => made?.resize());
        const seen = new IntersectionObserver((entries) => (inView = entries[entries.length - 1].isIntersecting));
        seen.observe(box);
        import('./echarts.ts').then((echarts) => {
            if (gone) return;
            const { init } = echarts;
            addMap = echarts.addMap;
            made = init(box, chartTheme(box), { renderer: 'canvas' });
            resize.observe(box);
            chart = made;
        }).catch((e: unknown) => {
            failed = String(e);
            settled();
        });
        return () => {
            gone = true;
            settled();
            resize.disconnect();
            seen.disconnect();
            made?.dispose();
            chart = null;
        };
    });

    // Drawn again whenever the option, a picture shown, Reduce Motion or Resolution Scale changes.
    $effect(() => {
        const c = chart;
        if (c && !cleaned) settled();
        if (!c || !cleaned) return;
        const option = cleaned.option;
        const defaulted = withDefaults(option, reduced(), {
            spread: [t('Lowest'), t('Lower quartile'), t('Median'), t('Upper quartile'), t('Highest')],
            count: t('Count')
        }, scale);
        // A label given is what screen readers hear, in place of ECharts' description of the data.
        if (aria_label) {
            const aria = (defaulted.aria ?? {}) as Record<string, unknown>;
            defaulted.aria = { ...aria, enabled: true, label: { ...(aria.label as object), description: aria_label } };
        }
        const words = { unplaced: (places: string[]) => t('Not on the map: {places}', { places: listOf(places) }) };
        const drawn = () => withMaps(defaulted, shipped, words);
        // A map's outlines are fetched the first time a chart names it, and it's drawn then.
        const loading = addMap ? loadMaps(mapsIn(option), addMap) : undefined;
        if (!loading) {
            untrack(() => draw(c, drawn()));
            return;
        }
        let current = true;
        loading.then(() => current && draw(c, drawn()));
        return () => {
            current = false;
        };
    });

    function draw(c: ECharts, drawn: Record<string, unknown>): void {
        const start = performance.now();
        const finished = () => {
            c.off('finished', finished);
            ondrawn?.(performance.now() - start);
            settled();
        };
        c.on('finished', finished);
        try {
            c.setOption(drawn, { notMerge: true });
            failed = '';
        } catch (e) {
            c.off('finished', finished);
            failed = e instanceof Error ? e.message : String(e);
            settled();
        }
    }

    // The theme's colours read again when the look changes (the first read is at `init`), by a
    // chart in view: one scrolled out of view, as most of a long chat's are, when it's back. On a
    // layout's page, its theme and side are the page's own too.
    const local = localLook();
    let look = '';
    $effect(() => {
        const key = `${lookKey()}|${local?.() ?? ''}`;
        const c = chart;
        if (!c || look === key) return;
        if (look && !inView) return;
        if (look) c.setTheme(chartTheme(box));
        look = key;
    });

</script>

<div class="chart">
    {#if hosts.length && !printing.on}
        <div class="chart-pictures">
            <Button size="sm" variant="ghost" icon="lucide:image" onclick={showPictures}>
                {t('Show pictures from {hosts}', { hosts: listOf(hosts) })}
            </Button>
        </div>
    {/if}
    <div
        class="chart-canvas"
        style:height
        bind:this={box}
        role="img"
        aria-label={aria_label}
        hidden={!cleaned || !!failed}
    ></div>
    {#if !cleaned}
        <div class="chart-note">{t('Not a chart: a chart is an object of ECharts options.')}</div>
    {:else if failed}
        <div class="chart-note" translate="no">{t('This chart couldn’t be drawn: {error}', { error: failed })}</div>
    {/if}
</div>

<style>

    .chart {
        display:        flex;
        flex-direction: column;
        gap:            var(--space-2xs);
        inline-size:    100%;
        min-inline-size: 0;
    }

    .chart-canvas {
        inline-size: 100%;
    }

    .chart-canvas[hidden] { display: none; }

    /* ECharts' tooltip is spans and divs inside the chart: the base layer's sizes off them. */
    .chart-canvas :global(span),
    .chart-canvas :global(div) {
        font-family: inherit;
        line-height: inherit;
    }

    .chart-pictures {
        display: flex;
    }

    .chart-note {
        color:     var(--colour-text-tertiary);
        font-size: var(--font-size-xs);
    }

</style>
