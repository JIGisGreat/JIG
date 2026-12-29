/* The Resource Manager's kind filter (`kind-filter.ts`). Run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { keepShown, readOldFilter, type KindFilter } from './kind-filter.ts';
import type { ResourceKind } from './resources.svelte.ts';

const all: ResourceKind[] = ['workflow', 'behaviour', 'agent', 'skill', 'prompt', 'dashboard', 'layout', 'workspace', 'theme', 'font', 'image'];
const but = (...out: ResourceKind[]) => all.filter((k) => !out.includes(k));

const read = (kinds_hidden: ResourceKind[]) => {
	const filter: KindFilter = { kinds_hidden };
	readOldFilter(filter, all);
	assert.ok(!('kinds_hidden' in filter));
	return filter.kinds_shown && [...filter.kinds_shown].sort();
};
test('the old shipped Workflows filter shows Workflows and Behaviours alone', () => {
	assert.deepEqual(read(['agent', 'skill', 'prompt', 'dashboard', 'layout']), ['behaviour', 'workflow']);
});

test('the shipped Workflows workspace shows Workflows and Behaviours', () => {
	const doc = JSON.parse(readFileSync(new URL('../../../../engine/jig/defaults/workspaces/workflows.json', import.meta.url), 'utf8'));
	const space = doc.root.a.a.spaces.assets;
	assert.deepEqual(space.kinds_shown, ['workflow', 'behaviour']);
	assert.ok(!('kinds_hidden' in space));
});

test('an old filter shows every kind but those it hid', () => {
	assert.deepEqual(read(['prompt']), but('prompt').sort());
	assert.deepEqual(read(['image']), but('image').sort());
	// Most of the first kinds hidden: the rest show, later ones among them.
	const most: ResourceKind[] = ['behaviour', 'agent', 'skill', 'prompt'];
	assert.deepEqual(read(most), but(...most).sort());
	// One kind more or fewer than the shipped filter is the user's own.
	const more: ResourceKind[] = ['agent', 'skill', 'prompt', 'dashboard', 'layout', 'image'];
	assert.deepEqual(read(more), but(...more).sort());
	assert.deepEqual(read(but('image')), ['image']);
	assert.deepEqual(read(all), []);
});

test('a filter that hid nothing keeps nothing, and a new one is left as it is', () => {
	assert.equal(read([]), undefined);
	const filter: KindFilter = { kinds_shown: ['theme'], kinds_hidden: ['agent'] };
	readOldFilter(filter, all);
	assert.deepEqual(filter, { kinds_shown: ['theme'] });
});

test('every kind shown is kept as no filter', () => {
	const filter: KindFilter = { kinds_shown: ['theme'] };
	keepShown(filter, [...all], all);
	assert.deepEqual(filter, {});
});

test('a filter showing no kind is kept, and not read as none set', () => {
	const filter: KindFilter = {};
	keepShown(filter, [], all);
	assert.deepEqual(filter, { kinds_shown: [] });
	const old: KindFilter = { kinds_shown: [], kinds_hidden: ['agent'] };
	readOldFilter(old, all);
	assert.deepEqual(old, { kinds_shown: [] });
});

test('a kind this version doesn’t know is left alone', () => {
	const unknown = 'recipe' as ResourceKind;
	const filter: KindFilter = {};
	keepShown(filter, ['theme', unknown], all);
	assert.deepEqual(filter.kinds_shown, ['theme', unknown]);
	// Hidden alone, it says nothing of the kinds there were: every one shows.
	assert.equal(read([unknown]), undefined);
	assert.deepEqual(read(['prompt', unknown]), but('prompt').sort());
});
