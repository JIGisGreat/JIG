/* A widget's Chart's starting points (docs/graph/charts.md#in-a-widget): an option for each common
   kind, its rows in a dataset so a Data binding replaces them, chosen by Start From in the sidebar
   and written on from there. Each series takes the column after the one before, so rows of other
   names draw the same way. Their rows are made up, and stay as written, as defaults do. */

import { t } from '#lib/i18n/i18n.svelte.ts';

export interface ChartStart {
	id: string;
	label: string;
	icon: string;
	option: Record<string, unknown>;
}

const MONTHS = [
	{ Month: 'Jan', Sales: 120, Costs: 80 },
	{ Month: 'Feb', Sales: 132, Costs: 90 },
	{ Month: 'Mar', Sales: 101, Costs: 70 },
	{ Month: 'Apr', Sales: 134, Costs: 95 },
	{ Month: 'May', Sales: 190, Costs: 120 },
	{ Month: 'Jun', Sales: 230, Costs: 140 }
];

const SHARES = [
	{ Fruit: 'Apples', Count: 42 },
	{ Fruit: 'Pears', Count: 18 },
	{ Fruit: 'Plums', Count: 27 },
	{ Fruit: 'Cherries', Count: 13 }
];

const SIZES = [
	{ Height: 161, Weight: 52 }, { Height: 167, Weight: 59 }, { Height: 172, Weight: 66 }, { Height: 175, Weight: 70 },
	{ Height: 178, Weight: 74 }, { Height: 181, Weight: 77 }, { Height: 184, Weight: 83 }, { Height: 158, Weight: 55 }
];

const COUNTRIES = [
	{ Country: 'Canada', Visitors: 820 }, { Country: 'United States of America', Visitors: 640 },
	{ Country: 'Mexico', Visitors: 210 }, { Country: 'Brazil', Visitors: 180 }, { Country: 'France', Visitors: 330 },
	{ Country: 'Japan', Visitors: 150 }, { Country: 'Australia', Visitors: 120 }, { Country: 'India', Visitors: 260 }
];

const months = (series: Record<string, unknown>[], across = false) => ({
	tooltip: { trigger: 'axis' },
	legend: { type: 'scroll', top: 0 },
	dataset: { source: MONTHS },
	[across ? 'yAxis' : 'xAxis']: { type: 'category' },
	[across ? 'xAxis' : 'yAxis']: { type: 'value' },
	series
});

/** A pie's legend, under it, as the Chart node gives one. */
const PIE_LEGEND = { type: 'scroll', bottom: 0 };

/** The bar chart a new Chart starts as. */
export const FIRST_CHART = months([{ type: 'bar' }, { type: 'bar' }]);

/** The starting points, in Start From's order. */
export const CHART_STARTS: ChartStart[] = [
	{ id: 'bar', get label() { return t('Bar'); }, icon: 'lucide:chart-column', option: FIRST_CHART },
	{ id: 'across', get label() { return t('Horizontal Bar'); }, icon: 'lucide:chart-bar', option: months([{ type: 'bar' }, { type: 'bar' }], true) },
	{ id: 'stacked', get label() { return t('Stacked Bar'); }, icon: 'lucide:chart-column-stacked', option: months([{ type: 'bar', stack: 'all' }, { type: 'bar', stack: 'all' }]) },
	{ id: 'line', get label() { return t('Line'); }, icon: 'lucide:chart-line', option: months([{ type: 'line' }, { type: 'line' }]) },
	{
		id: 'area', get label() { return t('Area'); }, icon: 'lucide:chart-area',
		option: months([{ type: 'line', stack: 'all', areaStyle: {} }, { type: 'line', stack: 'all', areaStyle: {} }])
	},
	{
		id: 'pie', get label() { return t('Pie'); }, icon: 'lucide:chart-pie',
		option: { tooltip: { trigger: 'item' }, legend: PIE_LEGEND, dataset: { source: SHARES }, series: [{ type: 'pie', radius: '60%', center: ['50%', '45%'] }] }
	},
	{
		id: 'donut', get label() { return t('Donut'); }, icon: 'lucide:circle-dashed',
		option: { tooltip: { trigger: 'item' }, legend: PIE_LEGEND, dataset: { source: SHARES }, series: [{ type: 'pie', radius: ['35%', '60%'], center: ['50%', '45%'] }] }
	},
	{
		id: 'scatter', get label() { return t('Scatter'); }, icon: 'lucide:chart-scatter',
		option: {
			tooltip: { trigger: 'item' }, dataset: { source: SIZES },
			xAxis: { type: 'value', scale: true }, yAxis: { type: 'value', scale: true }, series: [{ type: 'scatter' }]
		}
	},
	{
		id: 'map', get label() { return t('World Map'); }, icon: 'lucide:earth',
		option: {
			tooltip: { trigger: 'item' }, dataset: { source: COUNTRIES },
			visualMap: { min: 0, max: 1000, calculable: true, orient: 'horizontal', right: 0, bottom: 0 },
			series: [{ type: 'map', map: 'world', top: 8, bottom: 64, selectedMode: false }]
		}
	}
];
