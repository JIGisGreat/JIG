/* A widget's Chart (docs/graph/charts.md#in-a-widget): its chart as an option, and the rows of
   its Data put in the option's dataset, so a chart written by hand draws a bound list. */

import { isObj, type Obj } from '#lib/utils/objects.ts';

/** A chart from a property's value: an object, or JSON text of one, as the engine converts JSON
    to a chart; anything else is left for the Chart component to say isn't one. */
export function asChart(v: unknown): unknown {
	if (typeof v !== 'string') return v;
	try {
		return JSON.parse(v);
	} catch {
		return v;
	}
}

/** The chart with `rows` as its dataset's source: the first dataset's, keeping the rest of it,
    or a dataset of its own. With no rows, the chart's own data. */
export function withData(chart: unknown, rows: unknown[]): unknown {
	if (!isObj(chart) || !rows.length) return chart;
	const given = chart.dataset;
	const first = Array.isArray(given) ? given[0] : given;
	const dataset: Obj = { ...(isObj(first) ? first : {}), source: rows };
	// Dimensions named for other rows would name these wrongly: the rows' own are read.
	delete dataset.dimensions;
	return { ...chart, dataset: Array.isArray(given) ? [dataset, ...given.slice(1)] : dataset };
}

/** Whether rows hold a number to draw: each series takes a column of numbers, so rows of text
    alone (a folder's entries) draw an empty chart. A number written as text counts, as ECharts
    reads it. */
export function hasNumbers(rows: unknown[]): boolean {
	const numeric = (v: unknown) => (typeof v === 'number' && Number.isFinite(v)) || (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v)));
	return rows.some((r) => (Array.isArray(r) ? r.some(numeric) : isObj(r) ? Object.values(r).some(numeric) : numeric(r)));
}
