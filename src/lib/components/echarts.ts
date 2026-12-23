/* Apache ECharts as charts use it (docs/graph/charts.md#the-chart-component): only the series
   and components JIG's charts are made of, drawn on a canvas, with word clouds
   (`echarts-wordcloud`) and JIG's own series (`chart-series.ts`). Imported by `Chart.svelte` when a
   chart is first shown, so the window doesn't load it until then. */

import { init, registerCustomSeries, registerMap, use, type ECharts } from 'echarts/core';
import {
	BarChart, CustomChart, GaugeChart, GraphChart, HeatmapChart, LineChart, MapChart, ParallelChart, PictorialBarChart,
	PieChart, RadarChart, SankeyChart, ScatterChart, SunburstChart, ThemeRiverChart, TreeChart, TreemapChart
} from 'echarts/charts';
import {
	AriaComponent, DataZoomComponent, DatasetComponent, GeoComponent, GridComponent, LegendComponent, MarkAreaComponent,
	MarkLineComponent, MarkPointComponent, ParallelComponent, RadarComponent, SingleAxisComponent, TitleComponent,
	TooltipComponent, TransformComponent, VisualMapComponent
} from 'echarts/components';
import { LabelLayout } from 'echarts/features';
import { CanvasRenderer } from 'echarts/renderers';
import 'echarts-wordcloud';
import { SERIES } from './chart-series.ts';

use([
	BarChart, CustomChart, GaugeChart, GraphChart, HeatmapChart, LineChart, MapChart, ParallelChart, PictorialBarChart,
	PieChart, RadarChart, SankeyChart, ScatterChart, SunburstChart, ThemeRiverChart, TreeChart, TreemapChart,
	AriaComponent, DataZoomComponent, DatasetComponent, GeoComponent, GridComponent, LegendComponent, MarkAreaComponent,
	MarkLineComponent, MarkPointComponent, ParallelComponent, RadarComponent, SingleAxisComponent, TitleComponent,
	TooltipComponent, TransformComponent, VisualMapComponent,
	LabelLayout, CanvasRenderer
]);

for (const [name, renderItem] of Object.entries(SERIES)) registerCustomSeries(name, renderItem);

/** A map's outlines, GeoJSON, under the name an option gives `map` (`chart-maps.ts`). */
export const addMap = (name: string, geoJSON: Record<string, unknown>) => registerMap(name, geoJSON as unknown as Parameters<typeof registerMap>[1]);

export { init, type ECharts };
