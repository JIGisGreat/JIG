/* A control's value as a yes or no (./bindings.ts), held to the engine's `control_is` by the
   cases both read (`engine/tests/test_layouts.py`); run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { controlIs } from './bindings.ts';

interface Case {
	value: unknown;
	equals: string;
	is: boolean;
}

test('a control is a value as text, or a list holding it, as the engine says', () => {
	const cases = JSON.parse(readFileSync(new URL('./control-is-cases.json', import.meta.url), 'utf8')) as Case[];
	for (const c of cases) assert.equal(controlIs(c.value, c.equals), c.is, JSON.stringify(c));
});
