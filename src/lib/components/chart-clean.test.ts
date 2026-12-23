/* A chart's option made safe to draw (./chart-clean.ts) and given JIG's defaults
   (./chart-defaults.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cleanChart, escapeTemplate } from './chart-clean.ts';
import { MANY_POINTS, withDefaults } from './chart-defaults.ts';

const never = () => false;
const always = () => true;

test('a chart is an object: anything else is not one', () => {
	for (const v of [null, undefined, 3, 'bar', [1, 2]]) assert.equal(cleanChart(v, never), null);
	const plain = { xAxis: { type: 'category', data: ['a', 'b'] }, series: [{ type: 'bar', data: [1, null, 2.5] }] };
	assert.deepEqual(cleanChart(plain, never), { option: plain, held: [] });
});

test('a copy: the option given is left as it was', () => {
	const given = { series: [{ type: 'line', data: [1, 2] }] };
	const out = cleanChart(given, never)!;
	assert.notEqual(out.option, given);
	assert.notEqual(out.option.series, given.series);
});

test('a tooltip template shows its marks as text, keeping line breaks', () => {
	assert.equal(escapeTemplate('{b}<br/>{c} <img src=x onerror=alert(1)>'), '{b}<br/>{c} &lt;img src=x onerror=alert(1)&gt;');
	assert.equal(escapeTemplate('a\nb & "c"'), 'a<br/>b &amp; &quot;c&quot;');
	const out = cleanChart({ tooltip: { formatter: '<b>{a}</b>' }, series: [{ type: 'pie', tooltip: { formatter: '<i>' } }] }, never)!;
	assert.equal((out.option.tooltip as { formatter: string }).formatter, '&lt;b&gt;{a}&lt;/b&gt;');
	assert.deepEqual(out.option.series, [{ type: 'pie', tooltip: { formatter: '&lt;i&gt;' } }]);
	// A label's formatter is drawn on the canvas, as text already.
	const label = cleanChart({ series: [{ label: { formatter: '<b>{c}</b>' } }] }, never)!;
	assert.deepEqual(label.option.series, [{ label: { formatter: '<b>{c}</b>' } }]);
	// So is a tooltip's pointer's label.
	const pointer = cleanChart({ tooltip: { axisPointer: { label: { formatter: '{value} & more' } } } }, never)!;
	assert.deepEqual(pointer.option.tooltip, { axisPointer: { label: { formatter: '{value} & more' } } });
});

test('nothing reaches the tooltip CSS or a prototype', () => {
	const out = cleanChart({
		tooltip: { extraCssText: 'x', className: 'y', backgroundColor: 'red;background:url(http://a)', borderColor: 'rgba(0,0,0,0.5)' },
		textStyle: { fontFamily: 'x}body{color:red' },
		series: [{ itemStyle: { color: 'url(http://a)' }, name: 'url(fine as a name)' }],
		['__proto__']: { polluted: true }
	}, never)!;
	assert.deepEqual(out.option.tooltip, { borderColor: 'rgba(0,0,0,0.5)' });
	assert.deepEqual(out.option.textStyle, {});
	assert.deepEqual(out.option.series, [{ itemStyle: {}, name: 'url(fine as a name)' }]);
	assert.equal(({} as Record<string, unknown>).polluted, undefined);
	assert.equal(Object.getPrototypeOf(out.option), Object.prototype);
});

test('functions, and what is too deep, are dropped', () => {
	let deep: Record<string, unknown> = { end: 1 };
	for (let i = 0; i < 100; i++) deep = { deep };
	const out = cleanChart({ series: [{ type: 'bar', data: [() => 1, 2] }], deep }, never)!;
	assert.deepEqual(out.option.series, [{ type: 'bar', data: [null, 2] }]);
	assert.ok(!JSON.stringify(out.option).includes('"end"'));
});

test('a title links only to the web', () => {
	const out = cleanChart({ title: { text: 'T', link: 'javascript:alert(1)', sublink: 'https://example.org/' } }, never)!;
	assert.deepEqual(out.option.title, { text: 'T', sublink: 'https://example.org/' });
	// Opened in a new tab, never in JIG's own; a graph's links keep their own targets.
	const opened = cleanChart({ title: [{ text: 'T', link: 'https://example.org/', target: 'self', subtarget: 'parent' }], series: [{ type: 'graph', links: [{ source: 'a', target: 'self' }] }] }, never)!;
	assert.deepEqual(opened.option.title, [{ text: 'T', link: 'https://example.org/', target: 'blank', subtarget: 'blank' }]);
	assert.deepEqual(opened.option.series, [{ type: 'graph', links: [{ source: 'a', target: 'self' }] }]);
});

test('a picture from the web waits until allowed; one from elsewhere never shows', () => {
	const option = {
		series: [
			{ type: 'pictorialBar', symbol: 'image://https://pics.example/a.png', data: [1] },
			{ type: 'scatter', symbol: 'image:////cdn.example/b.png', data: [1] },
			{ type: 'bar', itemStyle: { color: { image: 'http://pics.example/c.png', repeat: 'repeat' } }, data: [1] },
			{ type: 'scatter', symbol: 'image://file:///etc/x.png', data: [1] },
			{ type: 'scatter', symbol: 'image://data:image/png;base64,AAAA', data: [1] }
		]
	};
	const held = cleanChart(option, never)!;
	const series = held.option.series as Record<string, unknown>[];
	assert.equal(series[0].symbol, 'roundRect');
	assert.equal(series[1].symbol, 'roundRect');
	assert.deepEqual(series[2].itemStyle, {});
	assert.equal(series[3].symbol, 'roundRect');
	assert.equal(series[4].symbol, 'image://data:image/png;base64,AAAA');
	assert.deepEqual(held.held, ['https://pics.example/a.png', 'https://cdn.example/b.png', 'http://pics.example/c.png']);
	const allowed = cleanChart(option, always)!;
	const shown = allowed.option.series as Record<string, unknown>[];
	assert.equal(shown[0].symbol, 'image://https://pics.example/a.png');
	assert.deepEqual(shown[2].itemStyle, { color: { image: 'http://pics.example/c.png', repeat: 'repeat' } });
	assert.equal(shown[3].symbol, 'roundRect');
	assert.deepEqual(allowed.held, []);
});

test('defaults: hover, kept inside, described, still with Reduce Motion', () => {
	const line = withDefaults({ xAxis: {}, series: [{ type: 'line', data: [1] }] }, false);
	assert.deepEqual(line.tooltip, { trigger: 'axis', confine: true });
	assert.deepEqual(line.aria, { enabled: true });
	assert.equal(line.animation, undefined);
	const pie = withDefaults({ series: { type: 'pie' }, tooltip: { confine: false }, aria: { enabled: false } }, true);
	assert.deepEqual(pie.tooltip, { confine: false });
	assert.deepEqual(pie.aria, { enabled: false });
	assert.equal(pie.animation, false);
	assert.deepEqual(withDefaults({ series: [{ type: 'pie' }] }, false).tooltip, { trigger: 'item', confine: true });
});

test('defaults: axes drawn from the edges, with room for a title and a legend', () => {
	const bounds = { left: 8, right: 16, bottom: 8, outerBoundsMode: 'same', outerBoundsContain: 'all' };
	assert.deepEqual(withDefaults({ xAxis: {} }, false).grid, { ...bounds, top: 12 });
	assert.deepEqual(withDefaults({ xAxis: {}, title: { text: 'T' }, legend: { top: 0 } }, false).grid, { ...bounds, top: 74 });
	// ECharts 6 puts a legend at the bottom unless it's put at the top.
	assert.deepEqual(withDefaults({ xAxis: {}, title: { text: 'T' }, legend: {} }, false).grid, { ...bounds, top: 46, bottom: 36 });
	assert.deepEqual(withDefaults({ yAxis: {}, legend: { bottom: 0 }, grid: { bottom: 40 } }, false).grid, { ...bounds, top: 12, bottom: 40 });
	assert.equal(withDefaults({ series: [{ type: 'pie' }] }, false).grid, undefined);
	assert.deepEqual(withDefaults({ xAxis: {}, grid: [{}, {}] }, false).grid, [{}, {}]);
});

test('defaults: a title kept clear of the legend and of series laid out in a box', () => {
	const titled = { title: { text: 'T', left: 'center' } };
	assert.deepEqual(withDefaults({ ...titled, legend: { top: 0 } }, false).legend, { top: 34 });
	assert.deepEqual(withDefaults({ ...titled, title: { text: 'T', subtext: 'S' }, legend: [{ top: 'top' }, { top: 90 }] }, false).legend, [{ top: 56 }, { top: 90 }]);
	assert.deepEqual(withDefaults({ legend: { top: 0 } }, false).legend, { top: 0 });
	const series = (option: Record<string, unknown>) => (withDefaults(option, false).series as Record<string, unknown>[])[0];
	assert.deepEqual(series({ ...titled, legend: { bottom: 0 }, series: [{ type: 'pie' }] }), { type: 'pie', top: 42, bottom: 36 });
	assert.deepEqual(series({ ...titled, legend: { top: 0 }, series: [{ type: 'pie', top: 100 }] }), { type: 'pie', top: 100 });
	assert.deepEqual(series({ ...titled, series: [{ type: 'map', map: 'world' }] }), { type: 'map', map: 'world', top: 42, bottom: 8 });
	assert.deepEqual(series({ ...titled, series: [{ type: 'map', map: 'world', top: 8, bottom: 64 }] }), { type: 'map', map: 'world', top: 42, bottom: 64 });
	assert.deepEqual(series({ series: [{ type: 'pie' }] }), { type: 'pie' });
	assert.deepEqual(series({ ...titled, series: [{ type: 'gauge' }] }), { type: 'gauge' });
	assert.deepEqual(series({ title: { text: 'T', bottom: 0 }, series: [{ type: 'pie' }] }), { type: 'pie' });
});

test('defaults: long series drawn quickly, the given option unchanged', () => {
	const many = Array.from({ length: MANY_POINTS + 1 }, (_, i) => i);
	const given = {
		dataset: { source: many.map((i) => [i, i]) },
		series: [{ type: 'line', data: many }, { type: 'scatter' }, { type: 'line', data: [1], sampling: 'average' }, { type: 'line', data: many, sampling: 'max' }]
	};
	const out = withDefaults(given, false);
	const series = out.series as Record<string, unknown>[];
	assert.equal(series[0].sampling, 'lttb');
	assert.equal(series[1].large, true);
	assert.equal(series[2].sampling, 'average');
	assert.equal(series[3].sampling, 'max');
	assert.equal((given.series[0] as Record<string, unknown>).sampling, undefined);
	assert.equal((given as Record<string, unknown>).tooltip, undefined);
});

test('defaults: JIG’s own series’ unnamed values named, and nothing laid out moving with Reduce Motion', () => {
	const words = { spread: ['Lo', 'Q1', 'Mid', 'Q3', 'Hi'], count: 'N' };
	const out = withDefaults({
		series: [
			{ type: 'custom', renderItem: 'violin', dimensions: ['size', null, null, null, null, null] },
			{ type: 'custom', renderItem: 'hexbin', dimensions: ['x', 'y', null] },
			{ type: 'custom', renderItem: 'span', dimensions: ['a', 'b', 'c'] },
			{ type: 'wordCloud' },
			{ type: 'graph', force: {} },
			{ type: 'graph', layout: 'force' }
		]
	}, true, words);
	const series = out.series as Record<string, unknown>[];
	assert.deepEqual(series[0].dimensions, ['size', 'Lo', 'Q1', 'Mid', 'Q3', 'Hi']);
	assert.deepEqual(series[1].dimensions, ['x', 'y', 'N']);
	assert.deepEqual(series[2].dimensions, ['a', 'b', 'c']);
	assert.equal(series[3].layoutAnimation, false);
	assert.deepEqual(series[4].force, { layoutAnimation: false });
	assert.deepEqual(series[5].force, { layoutAnimation: false });
});
