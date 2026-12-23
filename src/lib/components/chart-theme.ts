/* A chart's look from the design system's tokens (docs/graph/charts.md#colours), as an ECharts
   theme: the categorical colours in their order, text in the theme's inks, recessive axes and
   grid lines, the tooltip a raised surface, magnitude on the sequential ramp, and thin marks.
   Worked out where the chart is, so it follows the light or dark theme it's drawn in, and kept
   by the tokens' values, so a page of charts reads them once when the look changes, not once a
   chart. Text grows with Resolution Scale, the title's too. */

import { cssHex } from '#lib/utils/css_colour.ts';

/** The categorical slots, in order; a ninth series takes the first again. */
export const CHART_SLOTS = 8;

/** A token's colour as hex (ECharts can't read `color-mix()` or `var()`). */
const colour = (token: string, within: Element) => cssHex(`var(${token})`, within);

/** A token's length in pixels, as ECharts takes sizes. */
function pixels(token: string, within: Element): number {
	const probe = document.createElement('div');
	probe.style.cssText = `position:absolute;visibility:hidden;font-size:var(${token})`;
	within.appendChild(probe);
	const px = parseFloat(getComputedStyle(probe).fontSize) || 12;
	probe.remove();
	return px;
}

/** The tokens a theme is made from, which say whether one already made is this one. */
const TOKENS = [
	'--colour-text-primary', '--colour-text-secondary', '--colour-text-tertiary', '--colour-border-default', '--colour-border-strong',
	'--colour-bg-surface-raised', '--colour-bg-surface', '--font-family-body', '--font-size-xs', '--colour-chart-low', '--colour-chart-high',
	...Array.from({ length: CHART_SLOTS }, (_, i) => `--colour-chart-${i + 1}`)
];

/** Themes made, by their tokens' values: a light and a dark one, and a palette or two. */
const made = new Map<string, Record<string, unknown>>();
const KEPT = 8;

/** The ECharts theme for a chart drawn in `within`. ECharts copies what it uses of it, so one is
    shared by every chart in the same look. */
export function chartTheme(within: Element): Record<string, unknown> {
	const style = getComputedStyle(within);
	// A token's value has its own tokens filled in, but not rem: the root's font size says that.
	const key = TOKENS.map((t) => style.getPropertyValue(t)).join('|') + getComputedStyle(document.documentElement).fontSize;
	let theme = made.get(key);
	if (!theme) {
		if (made.size >= KEPT) made.clear();
		theme = makeTheme(within);
		made.set(key, theme);
	}
	return theme;
}

function makeTheme(within: Element): Record<string, unknown> {
	const ink = colour('--colour-text-primary', within);
	const secondary = colour('--colour-text-secondary', within);
	const muted = colour('--colour-text-tertiary', within);
	const grid = colour('--colour-border-default', within);
	const axis = colour('--colour-border-strong', within);
	const raised = colour('--colour-bg-surface-raised', within);
	const surface = colour('--colour-bg-surface', within);
	const font = getComputedStyle(within).getPropertyValue('--font-family-body').trim() || 'sans-serif';
	const size = pixels('--font-size-xs', within);
	// ECharts' own title size, 18 px, grown with Resolution Scale as the tokens' are.
	const scale = parseFloat(getComputedStyle(document.documentElement).fontSize) / 16 || 1;
	const text = { color: secondary, fontFamily: font, fontSize: size };
	const palette = Array.from({ length: CHART_SLOTS }, (_, i) => colour(`--colour-chart-${i + 1}`, within));
	const sequential = [colour('--colour-chart-low', within), colour('--colour-chart-high', within)];
	// A label outside a shape in the inks, without the outline ECharts gives one for contrast.
	const outside = { label: { color: ink, textBorderWidth: 0 } };
	const axisStyle = {
		axisLine: { lineStyle: { color: axis } },
		axisTick: { lineStyle: { color: axis } },
		axisLabel: { color: muted, fontFamily: font, fontSize: size },
		splitLine: { lineStyle: { color: grid } },
		splitArea: { areaStyle: { color: ['transparent'] } },
		nameTextStyle: { color: secondary }
	};
	const place = {
		itemStyle: { areaColor: grid, borderColor: surface, borderWidth: 0.5 },
		label: { color: ink },
		emphasis: { itemStyle: { areaColor: null, color: null, borderColor: ink, borderWidth: 1 }, label: { color: ink, textBorderColor: surface, textBorderWidth: 2 } }
	};
	return {
		color: palette,
		backgroundColor: 'transparent',
		textStyle: text,
		title: { textStyle: { color: ink, fontFamily: font, fontSize: Math.round(18 * scale) }, subtextStyle: { color: secondary, fontFamily: font, fontSize: size } },
		legend: { textStyle: text, pageTextStyle: text, pageIconColor: secondary, pageIconInactiveColor: muted },
		tooltip: {
			backgroundColor: raised,
			borderColor: grid,
			borderWidth: 1,
			textStyle: { color: ink, fontFamily: font, fontSize: size },
			axisPointer: { lineStyle: { color: axis }, crossStyle: { color: axis } }
		},
		categoryAxis: axisStyle,
		valueAxis: axisStyle,
		logAxis: axisStyle,
		timeAxis: axisStyle,
		radar: { axisName: { color: secondary }, axisLine: { lineStyle: { color: grid } }, splitLine: { lineStyle: { color: grid } }, splitArea: { show: false } },
		visualMap: { inRange: { color: sequential }, textStyle: text },
		// The window's span in the muted ink, faint (0x26, 15%).
		dataZoom: { textStyle: text, borderColor: grid, fillerColor: `${muted.slice(0, 7)}26` },
		line: { lineStyle: { width: 2 }, symbol: 'circle', symbolSize: 6 },
		bar: { itemStyle: { borderRadius: 2 } },
		// A ring of the surface round each point, so overlapping bubbles stay apart.
		scatter: { itemStyle: { borderColor: surface, borderWidth: 1 } },
		// A surface gap between slices and cells, so neighbours read as two.
		pie: { ...outside, itemStyle: { borderColor: surface, borderWidth: 2 } },
		treemap: { itemStyle: { borderColor: surface, gapWidth: 2 } },
		sunburst: { itemStyle: { borderColor: surface, borderWidth: 2 } },
		graph: { ...outside, lineStyle: { color: axis } },
		sankey: outside,
		tree: { ...outside, lineStyle: { color: axis } },
		themeRiver: outside,
		wordCloud: { textStyle: { fontFamily: font } },
		// A place without a value muted, a surface line between neighbours, and the one under the
		// pointer keeping its colour, outlined in ink (null keeps it, as ECharts has it).
		map: place,
		geo: place,
		gauge: { axisLine: { lineStyle: { color: [[1, grid]] } }, axisLabel: { color: muted }, title: { color: secondary }, detail: { color: ink } }
	};
}
