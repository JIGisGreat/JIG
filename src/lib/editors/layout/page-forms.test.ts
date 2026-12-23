/* A Form as a published page sends it (./page-forms.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { LayoutComponent } from './layout-types.ts';
import { pageForm } from './page-forms.ts';

const c = (id: string, type: string, parent: string | null, props: Record<string, unknown> = {}): LayoutComponent => ({
	id, type, parent, on: {},
	props: Object.fromEntries(Object.entries(props).map(([k, value]) => [k, { kind: 'static', value }]))
});

const prop = (x: LayoutComponent, id: string) => (x.props[id] as { value?: unknown } | undefined)?.value;

test('a Form sends the controls inside it a page can, each by a name of its own', () => {
	const list = [
		c('f', 'form', null, { name: 'Contact', then: '/thanks/' }),
		c('row', 'row', 'f'),
		c('a', 'textfield', 'row', { label: 'Email', kind: 'email', required: true }),
		c('b', 'textfield', 'row', { label: 'Email' }),
		c('p', 'textfield', 'f', { label: 'Page' }),
		c('s', 'select', 'f', { label: 'Topic', options: 'Work, Play' }),
		c('n', 'number', 'f', { label: 'Seats', min: '1', max: '' }),
		c('r', 'rating', 'f', { label: 'Stars' }),
		c('inner', 'form', 'f'),
		c('x', 'textfield', 'inner', { label: 'Inner' }),
		c('out', 'textfield', null, { label: 'Outside' })
	];
	const got = pageForm(list, list[0], prop);
	assert.equal(got.name, 'Contact');
	assert.equal(got.then, '/thanks/');
	assert.deepEqual(got.fields.map((f) => [f.name, f.kind]), [['Email', 'email'], ['Email 2', 'text'], ['Page 2', 'text'], ['Topic', 'select'], ['Seats', 'number']]);
	assert.equal(got.fields[0].required, true);
	assert.deepEqual(got.fields[3].options, ['Work', 'Play']);
	assert.deepEqual([got.fields[4].min, got.fields[4].max], [1, null]);
	assert.deepEqual(got.names, { a: 'Email', b: 'Email 2', p: 'Page 2', s: 'Topic', n: 'Seats' });
});

test("a Form's Then Go To, a page of the site, is where that page is now, noted as used", () => {
	const list = [c('f', 'form', null, { then: 'page:layout:thanks' })];
	const place = { at: '/about/contact/', links: { 'page:layout:thanks': '/thanks/' }, used: new Set<string>() };
	assert.equal(pageForm(list, list[0], prop, place).then, '/thanks/');
	assert.deepEqual([...place.used], ['page:layout:thanks']);
	// Not published, or in the app, it goes nowhere; a web address is kept as typed.
	assert.equal(pageForm(list, list[0], prop, { ...place, links: {} }).then, '');
	assert.equal(pageForm(list, list[0], prop).then, '');
	const web = [c('f', 'form', null, { then: ' https://example.org/thanks ' })];
	assert.equal(pageForm(web, web[0], prop, place).then, 'https://example.org/thanks');
});
