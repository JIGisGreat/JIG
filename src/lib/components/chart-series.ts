/* JIG's own ECharts series (docs/graph/charts.md#the-chart-component), registered by name, so a
   chart names one as text (`renderItem: 'violin'`) rather than with a function, which cleaning
   drops. Each draws one data item from its values and its series' `itemPayload`:

   - `span`: a bar from one value to another, `[category, from, to]`, across when `across` (a
     waterfall's steps, a Gantt chart's tasks).
   - `violin`: a density's outline, `outlines[i]` as `[value, width 0–1]`, round a box from the
     lower to the upper quartile and a line at the median, `[category, lowest, q1, median, q3,
     highest]`; side by side with the series' `slot` of `slots`.
   - `hexbin`: a hexagon at `[x, y, count]`, `rx` and `ry` across and up in the axes' units,
     coloured as the visual map says. */

import type { CustomSeriesRenderItem, CustomSeriesRenderItemAPI } from 'echarts';

type Point = [number, number];

/** A category's band on an axis, in pixels. */
const band = (api: CustomSeriesRenderItemAPI, across: boolean): number => {
	const size = api.size?.([1, 1]) as number[] | undefined;
	return size?.[across ? 1 : 0] ?? 0;
};

const coord = (api: CustomSeriesRenderItemAPI, at: [number, number]): Point => api.coord(at) as Point;

export const span: CustomSeriesRenderItem = (params, api) => {
	const across = !!params.itemPayload.across;
	const at = api.value(0) as number;
	const ends = [api.value(1), api.value(2)].map((v) => (typeof v === 'string' ? Date.parse(v) : (v as number)));
	const a = coord(api, across ? [ends[0], at] : [at, ends[0]]);
	const b = coord(api, across ? [ends[1], at] : [at, ends[1]]);
	const thick = band(api, across) * 0.6;
	const shape = across
		? { x: Math.min(a[0], b[0]), y: a[1] - thick / 2, width: Math.abs(b[0] - a[0]), height: thick, r: 2 }
		: { x: a[0] - thick / 2, y: Math.min(a[1], b[1]), width: thick, height: Math.abs(b[1] - a[1]), r: 2 };
	return { type: 'rect', shape, style: { fill: api.visual('color') as string } };
};

export const violin: CustomSeriesRenderItem = (params, api) => {
	const payload = params.itemPayload as { outlines?: [number, number][][]; slot?: number; slots?: number };
	const outline = payload.outlines?.[params.dataIndexInside] ?? [];
	const slots = Math.max(1, payload.slots ?? 1);
	const width = (band(api, false) * 0.9) / slots;
	const at = api.value(0) as number;
	const centre = coord(api, [at, api.value(3) as number])[0] - (band(api, false) * 0.9) / 2 + width * ((payload.slot ?? 0) + 0.5);
	const y = (v: number) => coord(api, [at, v])[1];
	const half = (width / 2) * 0.92;
	const right = outline.map(([v, w]): Point => [centre + w * half, y(v)]);
	const left = outline.map(([v, w]): Point => [centre - w * half, y(v)]).reverse();
	const colour = api.visual('color') as string;
	const box = Math.max(2, Math.min(8, width * 0.12));
	const [q1, median, q3] = [2, 3, 4].map((d) => y(api.value(d) as number));
	return {
		type: 'group',
		children: [
			{ type: 'polygon', shape: { points: [...right, ...left] }, style: { fill: colour, opacity: 0.35, stroke: colour, lineWidth: 1.5 } },
			{ type: 'line', shape: { x1: centre, y1: y(api.value(1) as number), x2: centre, y2: y(api.value(5) as number) }, style: { stroke: colour, lineWidth: 1 } },
			{ type: 'rect', shape: { x: centre - box / 2, y: q3, width: box, height: q1 - q3, r: 1 }, style: { fill: colour } },
			{ type: 'line', shape: { x1: centre - box * 1.5, y1: median, x2: centre + box * 1.5, y2: median }, style: { stroke: colour, lineWidth: 2 } }
		]
	};
};

export const hexbin: CustomSeriesRenderItem = (params, api) => {
	const { rx = 0, ry = 0 } = params.itemPayload as { rx?: number; ry?: number };
	const x = api.value(0) as number;
	const y = api.value(1) as number;
	// Pointed at the top, a little inside its place so the surface shows between neighbours.
	const points = Array.from({ length: 6 }, (_, i): Point => {
		const angle = (Math.PI / 3) * i + Math.PI / 6;
		return coord(api, [x + Math.cos(angle) * rx * 0.94, y + Math.sin(angle) * ry * 0.94]);
	});
	return { type: 'polygon', shape: { points }, style: { fill: api.visual('color') as string } };
};

/** The names a chart's option gives them, by `renderItem`. */
export const SERIES: Record<string, CustomSeriesRenderItem> = { span, violin, hexbin };

/** What a series' dimensions left null are called, in the window's language. */
export interface SeriesWords {
	/** A violin's: the lowest, the lower quartile, the median, the upper quartile, the highest. */
	spread: string[];
	/** A hexbin's: how many points are in a hexagon. */
	count: string;
}

/** A custom series' null dimensions named, by its registered series (dimension 0 is the axis'). */
export function namedDimensions(series: Record<string, unknown>, words: SeriesWords): Record<string, unknown> {
	const dims = series.dimensions;
	if (!Array.isArray(dims) || !dims.includes(null)) return series;
	const names = series.renderItem === 'violin' ? ['', ...words.spread] : series.renderItem === 'hexbin' ? ['', '', words.count] : [];
	return { ...series, dimensions: dims.map((d, i) => d ?? names[i] ?? `${i}`) };
}
