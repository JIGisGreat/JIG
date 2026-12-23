/* What a published page can't use (./page-still.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { DataSource, LayoutComponent, LayoutInfo } from './layout-types.ts';
import { PAGE_TYPES, showing, sourceOnPage, stillControls, unusedOnPage } from './page-still.ts';

const c = (id: string, type: string, parent: string | null, props: Record<string, unknown> = {}, widget?: string): LayoutComponent => ({
	id, type, parent, on: {}, widget,
	props: Object.fromEntries(Object.entries(props).map(([k, value]) => [k, { kind: 'static', value }]))
});
const source = (id: string, update: DataSource['update']): DataSource => ({ id, name: id.toUpperCase(), workflow: 'lib:w:root', inputs: {}, update, every: 60 });
const layout = (key: string, type: string, components: LayoutComponent[], sources: DataSource[] = []): LayoutInfo =>
	({ key, id: key, type, name: key, components, sources, pages: [] }) as unknown as LayoutInfo;
const CONTROLS = new Set(['button', 'textfield', 'search', 'select', 'switch', 'choice']);
const control = (type: string) => CONTROLS.has(type);

test('a page uses a Search and what a Form sends, and no other control', () => {
	const list = [
		c('f', 'form', null, { name: 'Contact' }),
		c('a', 'textfield', 'f', { label: 'Email' }),
		c('b', 'button', 'f', { label: 'Other' }),
		c('s', 'search', null),
		c('x', 'select', null),
		c('t', 'text', null),
		c('tabs', 'tabs', null),
		c('go', 'button', null, { label: 'About', link: 'page:layout:about' })
	];
	// A Button with a Link is a link on the page.
	assert.deepEqual(stillControls(list, control).map((x) => x.id), ['b', 'x']);
});

test('a Button whose Link is a Repeat item\'s is a link, and one bound to nothing yet isn\'t', () => {
	const bound = (id: string, kind: 'item' | 'param'): LayoutComponent => ({ id, type: 'button', parent: 'r', on: {}, props: { link: { kind, field: 'link', param: 'link' } } });
	const list = [c('r', 'repeat', null), bound('each', 'item'), bound('param', 'param')];
	assert.deepEqual(stillControls(list, control).map((x) => x.id), ['param']);
});

test('a Switch or a Choice that shows or hides something works on a page; one that doesn’t, and a Select, don’t', () => {
	const shown = (id: string, component: string, equals?: string): LayoutComponent => ({
		id, type: 'text', parent: null, on: {}, props: { visible: { kind: 'control', component, ...(equals ? { equals } : {}) } }
	});
	const list = [c('sw', 'switch', null), c('ch', 'choice', null), c('lone', 'switch', null), c('sel', 'select', null), shown('a', 'sw'), shown('b', 'ch', 'Two'), shown('d', 'sel', 'x')];
	assert.deepEqual([...showing(list)].sort(), ['ch', 'sel', 'sw']);
	assert.deepEqual(stillControls(list, control).map((x) => x.id), ['lone', 'sel']);
});

test('a source runs as a page is published, once where a timer would again, or never', () => {
	assert.equal(sourceOnPage(source('a', 'load')), 'shown');
	assert.equal(sourceOnPage(source('a', 'timer')), 'once');
	assert.equal(sourceOnPage(source('a', 'manual')), 'never');
});

test('what a page can’t use is found in the widgets it shows, however deep, each once', () => {
	const inner = layout('widget:in', 'widget', [c('b', 'button', null)], [source('m', 'manual'), source('l', 'load')]);
	const mid = layout('widget:mid', 'widget', [c('r', 'repeat', null, {}, 'widget:in'), c('w', 'widget', null, {}, 'widget:in')]);
	const page = layout('layout:p', 'page', [c('w', 'widget', null, {}, 'widget:mid'), c('x', 'select', null)], [source('t', 'timer')]);
	const find = (k: string) => [inner, mid, page].find((w) => w.key === k);
	const got = unusedOnPage(page, find, control).map((u) => `${u.widget.key}:${u.component?.id ?? u.source?.id}`);
	assert.deepEqual(got.sort(), ['layout:p:x', 'widget:in:b', 'widget:in:m']);
});

test('a site’s pages are its Pages and Web Templates, never a Document Template (b82b)', () => {
	assert.deepEqual([...PAGE_TYPES].sort(), ['page', 'web_template']);
});
