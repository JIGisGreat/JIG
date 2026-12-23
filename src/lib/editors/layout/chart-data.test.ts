/* A widget's Chart's option and data (./chart-data.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { asChart, hasNumbers, withData } from './chart-data.ts';

test('a chart is an object, or JSON text of one', () => {
	assert.deepEqual(asChart('{"series":[]}'), { series: [] });
	assert.equal(asChart('not JSON'), 'not JSON');
	assert.deepEqual(asChart({ a: 1 }), { a: 1 });
});

test('rows become the dataset’s source, the chart’s own kept without them', () => {
	const rows = [{ month: 'Jan', sales: 3 }];
	const chart = { dataset: { source: [{ x: 1 }], dimensions: ['x'], sourceHeader: true }, series: [{ type: 'bar' }] };
	assert.equal(withData(chart, []), chart);
	assert.deepEqual(withData(chart, rows), { dataset: { source: rows, sourceHeader: true }, series: [{ type: 'bar' }] });
	assert.deepEqual(withData({ series: [] }, rows), { series: [], dataset: { source: rows } });
	assert.deepEqual(withData({ dataset: [{ source: [] }, { transform: { type: 'sort' } }] }, rows), {
		dataset: [{ source: rows }, { transform: { type: 'sort' } }]
	});
	assert.equal(withData('nope', rows), 'nope');
});

test('rows of text alone have no numbers to draw', () => {
	assert.equal(hasNumbers([{ name: 'a.txt', folder: '/files' }]), false);
	assert.equal(hasNumbers([['Jan', 'x']]), false);
	assert.equal(hasNumbers([{ month: 'Jan', sales: 3 }]), true);
	assert.equal(hasNumbers([['Jan', '12.5']]), true);
	assert.equal(hasNumbers([]), false);
});
