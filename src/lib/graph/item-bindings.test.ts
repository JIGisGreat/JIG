/* An Item field's rename in a layout's components (./list-items.ts), held to the engine's
   `_item_bindings` by the cases both read (`engine/tests/test_item_fields.py`); run by
   `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { renamedItemBindings } from './list-items.ts';

type Bound = Parameters<typeof renamedItemBindings>[0][number];
interface Case {
	name: string;
	mine: string[];
	from: string;
	to: string;
	components: Bound[];
	fields: Record<string, string>;
}

const cases = JSON.parse(readFileSync(new URL('./item-bindings-cases.json', import.meta.url), 'utf8')) as Case[];

/** Each component's Item binding's field, where it has one. */
const fieldsOf = (list: Bound[]) =>
	Object.fromEntries(list.flatMap((c) => [...Object.values(c.props), ...Object.values(c.params ?? {})].filter((b) => b.kind === 'item' && b.field).map((b) => [c.id, b.field])));

for (const c of cases) {
	test(`Item bindings follow a renamed field: ${c.name}`, () => {
		const got = renamedItemBindings(c.components, new Set(c.mine), c.from, c.to);
		assert.deepEqual(fieldsOf(got), c.fields);
	});
}

test('nothing changed is the list itself, and what changed is a copy', () => {
	const [first] = cases;
	assert.equal(renamedItemBindings(first.components, new Set(['links']), first.from, first.to), first.components);
	const before = JSON.stringify(first.components);
	renamedItemBindings(first.components, new Set(first.mine), first.from, first.to);
	assert.equal(JSON.stringify(first.components), before);
});
