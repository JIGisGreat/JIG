/* The Contacts editor's sections and grid rows (docs/editors/contacts.md#grouped-and-as-cards), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { entriesOf, firstLetter, orderOf, rowStep, sectionsOf } from './contact-sections.ts';

const words = { no_organization: 'No Organization' };
const c = (id: string, name: string, organization = '', address_book = 'a') => ({ id, name, organization, address_book });
const rows = [c('1', 'Ana Lima', 'Acme'), c('2', 'Émile Roy', '', 'b'), c('3', 'eve', 'acme ', 'b'), c('4', '42 Club', 'Zed'), c('5', '', 'Bolt')];
const books = [{ id: 'b', name: 'Work' }, { id: 'a', name: 'Friends' }];
const shape = (by: Parameters<typeof sectionsOf>[1]) => sectionsOf(rows, by, books, words).map((s) => [s.label, s.items.map((x) => x.id)]);

test('a name’s first letter, without its accent; # for the rest', () => {
	assert.equal(firstLetter('émile'), 'E');
	assert.equal(firstLetter('  Øyvind'), 'Ø');
	assert.equal(firstLetter('42 Club'), '#');
	assert.equal(firstLetter(''), '#');
});

test('by letter, A to Z, what has none last', () => {
	assert.deepEqual(shape('letter'), [['A', ['1']], ['E', ['2', '3']], ['#', ['4', '5']]]);
});

test('by organization, its case and spaces aside, none last', () => {
	assert.deepEqual(shape('organization'), [['Acme', ['1', '3']], ['Bolt', ['5']], ['Zed', ['4']], ['No Organization', ['2']]]);
});

test('by address book, in the order they’re shown', () => {
	assert.deepEqual(shape('book'), [['Work', ['2', '3']], ['Friends', ['1', '4', '5']]]);
});

test('ungrouped, one section with no heading', () => {
	assert.deepEqual(shape('none'), [['', ['1', '2', '3', '4', '5']]]);
	assert.deepEqual(sectionsOf([], 'none', books, words), []);
});

test('a closed section keeps its heading and leaves out its contacts', () => {
	const s = sectionsOf(rows, 'letter', books, words);
	assert.deepEqual(entriesOf(s, ['letter:E']).map((e) => e.key), ['section:letter:A', '1', 'section:letter:E', 'section:letter:#', '4', '5']);
	assert.deepEqual(orderOf(s, ['letter:E']), ['1', '4', '5']);
	assert.deepEqual(entriesOf(sectionsOf(rows, 'none', books, words), ['all']).map((e) => e.key), ['1', '2', '3', '4', '5']);
});

test('the grid cuts each section into rows, and steps between them by column', () => {
	const s = sectionsOf(rows, 'organization', books, words);
	const grid = entriesOf(s, [], 1).filter((e) => e.cards);
	assert.equal(grid.length, 5);
	const two = entriesOf(sectionsOf(rows, 'none', books, words), [], 2);
	assert.deepEqual(two.map((e) => e.cards?.map((x) => x.id)), [['1', '2'], ['3', '4'], ['5']]);
	assert.equal(rowStep(two, '2', 1), '4');
	assert.equal(rowStep(two, '4', 1), '5');
	assert.equal(rowStep(two, '1', -1), '1');
});
