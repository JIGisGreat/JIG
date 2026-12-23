<!-- The Database editor's Graph view (docs/editors/database.md#graph): records as points coloured
     by table, edges as lines with their table's name, from a record or a table (`graph-data.svelte.ts`).
     Click a point or a line to show its record in the sidebar; double-click a point to add the
     records its edges reach; drag to move one, the wheel to zoom. Drawn by ECharts' force layout,
     in the charts' colours (`chart-theme.ts`), loaded when the view is first shown. -->
<script lang="ts">

    import { onMount, untrack } from 'svelte';
    import type { ECharts } from 'echarts/core';
    import { t } from '#lib/i18n/i18n.svelte.ts';
    import { chartTheme } from '#lib/components/chart-theme.ts';
    import { lookKey } from '#lib/components/chart-look.svelte.ts';
    import { reduced } from '#lib/components/motion.svelte.ts';
    import Icon from '#lib/components/Icon.svelte';
    import { cssHex } from '#lib/utils/css_colour.ts';
    import { escapeHtml } from '#lib/utils/escape_html.ts';
    import type { DatabaseView } from './database-view.svelte.ts';
    import { database, tablesOf } from './database.svelte.ts';
    import { GRAPH_CAP, GraphData, tableOf } from './graph-data.svelte.ts';
    import { pointContext } from './database-menus.ts';
    import { nameOf } from './record-name.ts';

    interface Props {
        dv: DatabaseView;
    }

    let { dv }: Props = $props();

    // svelte-ignore state_referenced_locally
    const { space } = dv;
    const data = new GraphData();
    const from = $derived(space.graph_from || space.table || '');

    let box: HTMLDivElement;
    let chart = $state.raw<ECharts | null>(null);
    let failed = $state('');

    // svelte-ignore state_referenced_locally
    dv.drawn = (id) => data.records.has(id) || data.edges.has(id);

    // Read again when the start or the database changes.
    $effect(() => {
        void database.changes;
        const [f, db] = [from, space.database];
        if (f && dv.ready) untrack(() => void data.load(f, db));
    });

    onMount(() => {
        let gone = false;
        let made: ECharts | null = null;
        const resize = new ResizeObserver(() => made?.resize());
        import('#lib/components/echarts.ts').then(({ init }) => {
            if (gone) return;
            made = init(box, chartTheme(box), { renderer: 'canvas' });
            made.on('click', (p) => {
                const id = (p.data as { rid?: string } | undefined)?.rid;
                if (id) [space.selected, space.sidebar] = [id, true];
            });
            made.on('contextmenu', (p) => {
                const id = (p.data as { rid?: string } | undefined)?.rid;
                const e = (p.event as { event?: MouseEvent } | undefined)?.event;
                if (!id || !e) return;
                space.selected = id;
                void pointContext(dv, id, e);
            });
            made.on('dblclick', (p) => {
                const id = (p.data as { rid?: string } | undefined)?.rid;
                if (id && p.dataType === 'node') void data.open(id, space.database);
            });
            resize.observe(box);
            chart = made;
        }).catch((e: unknown) => (failed = String(e)));
        return () => {
            gone = true;
            resize.disconnect();
            made?.dispose();
            chart = null;
            dv.drawn = () => false;
        };
    });

    // A graph with more edges than this is crowded: see `option()`.
    const CROWDED = 40;

    // Each table's colour is its place among the database's tables, so it keeps it as the graph changes.
    const tables = $derived.by(() => {
        const known = tablesOf(space.database).filter((x) => !x.relation).map((x) => x.name);
        const more = [...new Set([...data.records.keys()].map(tableOf))].filter((x) => !known.includes(x)).sort();
        return [...known, ...more];
    });
    const ids = $derived([...data.records.keys()]);

    function option(): Record<string, unknown> {
        const present = new Set(ids.map(tableOf));
        // Any labelLayout hands every label, edges' too, to ECharts' label manager, which places them
        // once and again only on a zoom, so they stay behind when the graph is panned or a point is
        // dragged. So a graph with room for its names has none; a crowded one hides node labels that
        // overlap and gives up its edge names.
        const crowded = data.edges.size > CROWDED;
        return {
            tooltip: { trigger: 'item', confine: true },
            legend: [{ type: 'scroll', top: 0, data: tables.filter((x) => present.has(x)) }],
            series: [{
                type: 'graph',
                layout: 'force',
                roam: true,
                draggable: true,
                selectedMode: 'single',
                categories: tables.map((name) => ({ name })),
                force: { repulsion: 220, edgeLength: [70, 150], gravity: 0.06, layoutAnimation: !reduced() },
                label: { show: true, position: 'right', fontSize: 11 },
                labelLayout: crowded ? { hideOverlap: true } : {},
                edgeSymbol: ['none', 'arrow'],
                edgeSymbolSize: 6,
                autoCurveness: true,
                edgeLabel: { show: !crowded, fontSize: 10, formatter: (p: { data: { table: string } }) => p.data.table },
                lineStyle: { width: 1, opacity: 0.7 },
                emphasis: { focus: 'adjacency', edgeLabel: { show: !crowded } },
                select: { itemStyle: { borderColor: cssHex('var(--colour-text-primary)', box), borderWidth: 3 } },
                data: ids.map((id) => ({
                    id,
                    rid: id,
                    name: nameOf(data.records.get(id)) ?? id,
                    category: tables.indexOf(tableOf(id)),
                    symbolSize: id === from ? 18 : 11,
                    tooltip: { formatter: () => `${escapeHtml(id)}<br>${escapeHtml(nameOf(data.records.get(id)) ?? '')}` }
                })),
                edges: [...data.edges.values()].map((e) => ({
                    source: String(e.in),
                    target: String(e.out),
                    rid: e.id,
                    table: tableOf(e.id),
                    tooltip: { formatter: () => `${escapeHtml(tableOf(e.id))}<br>${escapeHtml(String(e.in))} → ${escapeHtml(String(e.out))}` }
                }))
            }]
        };
    }

    // Drawn again as what's shown changes; points already placed keep their places.
    $effect(() => {
        const c = chart;
        if (!c) return;
        const o = option();
        untrack(() => {
            try {
                c.setOption(o);
                failed = '';
            } catch (e) {
                failed = e instanceof Error ? e.message : String(e);
            }
        });
    });

    // The record selected is the sidebar's.
    $effect(() => {
        const c = chart;
        const i = ids.indexOf(space.selected ?? '');
        if (!c) return;
        c.dispatchAction({ type: 'unselect', seriesIndex: 0, dataIndex: ids.map((_, n) => n) });
        if (i >= 0) c.dispatchAction({ type: 'select', seriesIndex: 0, dataIndex: i });
    });

    // The theme's colours read again when the look changes.
    let look = '';
    $effect(() => {
        const key = lookKey();
        const c = chart;
        if (!c || look === key) return;
        if (look) c.setTheme(chartTheme(box));
        look = key;
    });

</script>

<div class="gv">
    <div class="gv-canvas" bind:this={box} role="img" aria-label={t('A graph of records and their edges')}></div>
    {#if !from}
        <div class="gv-empty">
            <Icon icon="lucide:waypoints" size="2rem" colour="var(--colour-text-tertiary)" />
            <div>{t('Pick a table or a record to start the graph from.')}</div>
        </div>
    {/if}
    <div class="gv-bar">
        {#if data.error || failed}
            <div class="gv-error" translate="no">{data.error || failed}</div>
        {:else}
            <div>{t(['{n} record', '{n} records'], { n: data.records.size })}</div>
            <div>{t(['{n} edge', '{n} edges'], { n: data.edges.size })}</div>
            {#if data.left}
                <div class="gv-left">{t('{n} more not shown: the graph draws at most {cap} records', { n: data.left, cap: GRAPH_CAP })}</div>
            {/if}
            <div class="gv-grow"></div>
            <div class="gv-hint">{t('Double-click a record for its neighbours')}</div>
        {/if}
    </div>
</div>

<style>

    .gv {
        position:       relative;
        display:        flex;
        flex-direction: column;
        flex:           1;
        min-height:     0;
    }

    .gv-canvas {
        flex:       1;
        min-height: 0;
    }

    .gv-empty {
        position:        absolute;
        inset:           0;
        display:         flex;
        flex-direction:  column;
        align-items:     center;
        justify-content: center;
        gap:             var(--space-xs);
        color:           var(--colour-text-secondary);
        font-size:       var(--font-size-sm);
        pointer-events:  none;
    }

    .gv-bar {
        display:        flex;
        align-items:    center;
        gap:            var(--space-sm);
        padding:        var(--space-3xs) var(--space-sm);
        border-block-start: var(--border-width-sm) solid var(--colour-border-default);
        color:          var(--colour-text-secondary);
        font-size:      var(--font-size-xs);
    }

    .gv-grow { flex: 1; }

    .gv-left { color: var(--colour-text-primary); }

    .gv-hint { color: var(--colour-text-tertiary); }

    .gv-error { color: var(--colour-feedback-error-text); }

    /* ECharts' tooltip is spans and divs inside the chart: the base layer's sizes off them. */
    .gv-canvas :global(span),
    .gv-canvas :global(div) {
        font-family: inherit;
        line-height: inherit;
    }

</style>
