/* What a chart has unless its option says otherwise (docs/graph/charts.md#the-chart-component):
   values on hover, kept inside the chart, axes drawn from its edges, a description for screen
   readers, a title kept clear of what's under it, no movement with Reduce Motion, long series
   drawn quickly, and JIG's own series' values named. Applied to an option already cleaned (`chart-clean.ts`), as a copy of what it
   changes, so it can be applied again. */

/** Past this many points a line is thinned as it's drawn (largest triangle, three buckets) and a
    scatter drawn as one shape, as ECharts suggests for big data. */
export const MANY_POINTS = 2000;

import { namedDimensions, type SeriesWords } from './chart-series.ts';
import { isObj, list, type Obj } from '#lib/utils/objects.ts';

/** How many points a series has, by its data, or its dataset's rows when it has none. */
function points(series: Obj, option: Obj): number {
	if (Array.isArray(series.data)) return series.data.length;
	const dataset = list(option.dataset)[typeof series.datasetIndex === 'number' ? series.datasetIndex : 0];
	return isObj(dataset) && Array.isArray(dataset.source) ? dataset.source.length : 0;
}

/** Hover follows the axis on charts with one (a line's crosshair), else the shape under the
    pointer. */
const onAxis = (option: Obj) =>
	list(option.series).some((s) => isObj(s) && (s.type === 'line' || s.type === 'bar')) && option.xAxis !== undefined;

/** Whether a title sits at the top: unless it's put lower. */
const titleUp = (t: Obj) => t.bottom === undefined && (t.top === undefined || t.top === 'top' || (typeof t.top === 'number' && t.top < 24));

/** Whether a legend sits at the top: only when put there, since ECharts 6 puts one at the bottom. */
const legendUp = (l: Obj) => l.bottom === undefined && (l.top === 'top' || typeof l.top === 'number');

const titles = (option: Obj) => list(option.title).filter((t): t is Obj => isObj(t) && !!t.text && titleUp(t));
const legends = (option: Obj) => list(option.legend).filter((l): l is Obj => isObj(l) && l.show !== false && l.orient !== 'vertical');

/** The room a title takes, in pixels at a `scale` of the text's: Resolution Scale, which the
    theme's text grows with (`chart-theme.ts`). */
function titleRoom(option: Obj, scale: number): number {
	const titled = titles(option);
	return titled.length ? Math.round((34 + (titled.some((t) => !!t.subtext) ? 22 : 0)) * scale) : 0;
}

/** The room a chart's title and legends take at its top and bottom, in pixels. */
function room(option: Obj, scale: number): { top: number; bottom: number } {
	const shown = legends(option);
	const legend = Math.round(28 * scale);
	return {
		top: titleRoom(option, scale) + (shown.some(legendUp) ? legend : 0),
		bottom: shown.some((l) => !legendUp(l)) ? legend : 0
	};
}

/** A legend at the top put under a title, rather than over it. */
function underTitle(option: Obj, scale: number): unknown {
	const below = titleRoom(option, scale);
	if (!below) return option.legend;
	const moved = (l: unknown) => (isObj(l) && l.orient !== 'vertical' && legendUp(l) && (l.top === 'top' || (l.top as number) < below) ? { ...l, top: below } : l);
	return Array.isArray(option.legend) ? option.legend.map(moved) : moved(option.legend);
}

/** A chart with axes fills its place: ECharts' own grid keeps 65 px above and 80 below, most of
    a preview's height, so it's drawn from the edges instead, with room for a title and a legend,
    its labels and axis names inside (ECharts 6's outer bounds). */
function grid(option: Obj, scale: number): Obj {
	const { top, bottom } = room(option, scale);
	return { left: 8, right: 16, top: 12 + top, bottom: 8 + bottom, outerBoundsMode: 'same', outerBoundsContain: 'all', ...(isObj(option.grid) ? option.grid : {}) };
}

/** Series laid out in a box of their own, which is the whole chart unless it's given. */
const BOXED = new Set(['pie', 'map', 'graph', 'wordCloud', 'sankey', 'tree']);

/** A boxed series kept clear of the title and legends, by 8 px: a top given higher is moved down
    too, as it would be drawn over the title. A map, sized to fit its box, gets both edges or none. */
function clear(s: Obj, around: { top: number; bottom: number }): Obj {
	if (!BOXED.has(String(s.type)) || !(around.top || around.bottom)) return s;
	const out = { ...s };
	const top = around.top ? around.top + 8 : 0;
	if (s.type === 'map' && s.top === undefined && s.bottom === undefined) return { ...out, top: top || 8, bottom: around.bottom + 8 };
	if (top && (out.top === undefined || (typeof out.top === 'number' && out.top < top))) out.top = top;
	if (around.bottom && out.bottom === undefined) out.bottom = around.bottom + 8;
	return out;
}

/** `option` with JIG's defaults; `still` with Reduce Motion; `words` names what JIG's own series
    leave unnamed, in the window's language; `scale` is how much larger than at Resolution Scale 1
    the theme's text is drawn, which the room for a title and legends grows with. */
export function withDefaults(given: Obj, still: boolean, words?: SeriesWords, scale = 1): Obj {
	const option: Obj = { ...given };
	if (option.aria === undefined) option.aria = { enabled: true };
	if (option.tooltip === undefined) option.tooltip = { trigger: onAxis(option) ? 'axis' : 'item' };
	const confined = (t: unknown) => (isObj(t) && t.confine === undefined ? { ...t, confine: true } : t);
	option.tooltip = Array.isArray(option.tooltip) ? option.tooltip.map(confined) : confined(option.tooltip);
	if (option.legend !== undefined) option.legend = underTitle(option, scale);
	if ((option.xAxis !== undefined || option.yAxis !== undefined) && !Array.isArray(option.grid)) option.grid = grid(option, scale);
	const around = room(option, scale);
	if (still) option.animation = false;
	const quick = (given: unknown): unknown => {
		if (!isObj(given)) return given;
		let s = clear(words ? namedDimensions(given, words) : given, around);
		// A word cloud placed word by word and a network settling are movement too.
		if (still && s.type === 'wordCloud' && s.layoutAnimation === undefined) s = { ...s, layoutAnimation: false };
		const force = isObj(s.force) ? s.force : s.layout === 'force' ? {} : null;
		if (still && s.type === 'graph' && force && force.layoutAnimation === undefined) s = { ...s, force: { ...force, layoutAnimation: false } };
		if (points(s, option) <= MANY_POINTS) return s;
		if (s.type === 'line' && s.sampling === undefined) return { ...s, sampling: 'lttb' };
		if (s.type === 'scatter' && s.large === undefined) return { ...s, large: true };
		return s;
	};
	if (Array.isArray(option.series)) option.series = option.series.map(quick);
	else if (option.series !== undefined) option.series = quick(option.series);
	return option;
}
