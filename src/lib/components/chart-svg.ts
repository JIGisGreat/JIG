/* A chart drawn as SVG to put in a PDF (docs/graph/charts.md#in-a-pdf): an option cleaned, given
   JIG's defaults, still, and its maps, as `Chart.svelte` draws one, but by ECharts' SVG renderer,
   in a box of its own the size asked, on the page's light theme. The print page draws Make PDF's
   charts with it in the engine's headless Chromium. Nothing from the web is drawn. */

import { use } from 'echarts/core';
import { SVGRenderer } from 'echarts/renderers';
import { addMap, init, type ECharts } from './echarts.ts';
import { cleanChart } from './chart-clean.ts';
import { withDefaults } from './chart-defaults.ts';
import { loadMaps, mapsIn, shipped, withMaps } from './chart-maps.ts';
import { chartTheme } from './chart-theme.ts';
import { listOf } from '#lib/utils/list.ts';
import { t } from '#lib/i18n/i18n.svelte.ts';

use([SVGRenderer]);

/** How long a chart has to finish drawing (a network settling, a word cloud placed) before it's
    taken as it is. */
const WAIT = 5000;

/** How long a chart isn't drawn again to be taken as drawn, in milliseconds. */
const SETTLE = 30;

/** `option` as an SVG document, `width` by `height` CSS pixels; an Error says why it couldn't be. */
export async function chartSvg(option: unknown, width: number, height: number): Promise<string> {
	const cleaned = cleanChart(option, () => false);
	if (!cleaned) throw new Error(t('Not a chart: a chart is an object of ECharts options.'));
	const defaulted = withDefaults(cleaned.option, true, {
		spread: [t('Lowest'), t('Lower quartile'), t('Median'), t('Upper quartile'), t('Highest')],
		count: t('Count')
	});
	await loadMaps(mapsIn(cleaned.option), addMap);
	const drawn = withMaps(defaulted, shipped, { unplaced: (places) => t('Not on the map: {places}', { places: listOf(places) }) });
	const box = document.createElement('div');
	box.style.cssText = `position:absolute;inset-inline-start:0;inset-block-start:0;width:${width}px;height:${height}px`;
	document.body.append(box);
	let chart: ECharts | null = null;
	try {
		chart = init(box, chartTheme(box), { renderer: 'svg', width, height });
		const made = chart;
		// Drawn again after it says it's finished (a word cloud's words, a moment later), it's
		// taken once it hasn't been for a moment.
		let drawnAt = performance.now();
		made.on('rendered', () => {
			drawnAt = performance.now();
		});
		const finished = new Promise<void>((done) => {
			made.on('finished', () => done());
			setTimeout(done, WAIT);
		});
		made.setOption(drawn, { notMerge: true });
		await finished;
		const until = performance.now() + WAIT;
		do await new Promise((done) => setTimeout(done, SETTLE));
		while (performance.now() - drawnAt < SETTLE && performance.now() < until);
		return made.renderToSVGString();
	} finally {
		chart?.dispose();
		box.remove();
	}
}
