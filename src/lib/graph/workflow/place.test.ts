/* A rename or filing taken from the library (./place.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { GraphDoc } from '../editor.svelte.ts';
import type { AssetMeta, WorkflowDoc } from '../types.ts';
import { keepPlace, placedKey } from './place.ts';

/** `changeKey` of a document without links (./steps.ts, which needs the page to load). */
const changeKey = (d: WorkflowDoc) => JSON.stringify(d);

/** A document in `Workflow.toDocument`'s order. */
function doc(name: string, catalogue: string | null, asset?: AssetMeta, locked = false): WorkflowDoc {
	return {
		format: 'jig.workflow',
		version: 1,
		id: 'w',
		name,
		root: 'root',
		groups: { root: { name, interface: { inputs: [], outputs: [] }, nodes: [], links: [], ...(asset ? { asset } : {}) } },
		...(locked ? { locked: true } : {}),
		...(catalogue ? { catalogue } : {})
	} as WorkflowDoc;
}

const open = (d: WorkflowDoc) => ({ groups: d.groups, rootId: d.root, catalogue: d.catalogue ?? null }) as unknown as GraphDoc;

test('what was saved takes the new name and catalogue as the open document would have them', () => {
	assert.equal(placedKey(changeKey(doc('Old', null, undefined, true)), { name: 'New' }), changeKey(doc('New', null, undefined, true)));
	assert.equal(placedKey(changeKey(doc('A', null, undefined, true)), { catalogue: 'c1' }), changeKey(doc('A', 'c1', undefined, true)));
	assert.equal(placedKey(changeKey(doc('A', 'c1')), { catalogue: null }), changeKey(doc('A', null)));
});

test("an asset's catalogue is in its metadata", () => {
	const was = doc('A', null, { description: 'd', catalogue: 'c1' });
	assert.equal(placedKey(changeKey(was), { catalogue: 'c2' }), changeKey(doc('A', null, { description: 'd', catalogue: 'c2' })));
});

test('undoing an edit keeps a rename or filing made since; undoing a rename puts it back', () => {
	const now = open(doc('Library', 'c2'));
	const before = doc('Old', 'c1');
	const edited = doc('Old', 'c1');
	const kept = keepPlace(before, edited, 'Library', now);
	assert.equal(kept.name, 'Library');
	assert.equal(kept.groups.root.name, 'Library');
	assert.equal(kept.catalogue, 'c2');
	assert.equal(before.name, 'Old', 'the step keeps its own copy');
	const renamed = keepPlace(doc('Old', 'c1'), doc('Mine', 'c1'), 'Library', now);
	assert.equal(renamed.name, 'Old');
	assert.equal(renamed.catalogue, 'c2');
});
