/* All Lists' statuses merged by name (docs/editors/tasks.md#statuses), run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { inPlaces, mergeSets, statusIn, statusKey, type Category } from './status-sets.ts';

const set = (...pairs: [string, Category][]) => pairs.map(([name, category]) => ({ name, key: statusKey(name), category }));

const EIGHT = set(
	['Planned', 'planned'], ['To Do', 'open'], ['Doing', 'active'], ['For Review', 'active'],
	['Approved', 'active'], ['Done', 'done'], ['On Hold', 'active'], ['Cancelled', 'cancelled']
);
const SHIP = set(['Idea', 'planned'], ['To Do', 'open'], ['Building', 'active'], ['Shipped', 'done'], ['dropped', 'cancelled']);
const names = (s: { name: string }[]) => s.map((x) => x.name);

test('lists on the default set show the eight in their order', () => {
	assert.deepEqual(names(mergeSets([EIGHT, EIGHT, EIGHT])), names(EIGHT));
	assert.deepEqual(names(mergeSets([SHIP])), names(SHIP));
});

test("another list's names join after the last of their category, a name case aside once", () => {
	assert.deepEqual(names(mergeSets([EIGHT, SHIP, set(['DONE', 'done'], ['Archived', 'done'])])), [
		'Planned', 'Idea', 'To Do', 'Doing', 'For Review', 'Approved', 'Done', 'On Hold', 'Building', 'Shipped', 'Archived', 'Cancelled', 'dropped'
	]);
	assert.deepEqual(names(mergeSets([SHIP, EIGHT])).slice(0, 3), ['Idea', 'Planned', 'To Do']);
});

test("a merged status is a list's of its name, else the first of its category", () => {
	assert.equal(statusIn(SHIP, 'to do', 'open')?.name, 'To Do');
	assert.equal(statusIn(SHIP, 'done', 'done')?.name, 'Shipped');
	assert.equal(statusIn(EIGHT, 'building', 'active')?.name, 'Doing');
});

test("an edited set keeps each category's places: On Hold after Done, an added one after its category's last", () => {
	const slots = EIGHT.map((s) => s.category);
	const groups = (s: { name: string; category: Category }[]) =>
		Object.fromEntries(['planned', 'open', 'active', 'done', 'cancelled'].map((c) => [c, s.filter((x) => x.category === c)])) as Record<Category, typeof s>;
	assert.deepEqual(names(inPlaces(slots, groups(EIGHT))), names(EIGHT));
	const edited = groups([...EIGHT.filter((s) => s.name !== 'For Review'), { name: 'Testing', key: 'testing', category: 'active' }, { name: 'Idea', key: 'idea', category: 'planned' }]);
	edited.active = [edited.active[3], ...edited.active.slice(0, 3)];
	assert.deepEqual(names(inPlaces(slots, edited)), ['Planned', 'Idea', 'To Do', 'Testing', 'Doing', 'Approved', 'Done', 'On Hold', 'Cancelled']);
});
