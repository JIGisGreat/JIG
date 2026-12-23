/* The engine's `coerce()`'s twin, held to the cases the engine's test reads too
   (`engine/tests/test_coercion_twin.py`), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { coerced } from './coerce.ts';

interface Case {
	value: unknown;
	type: string;
	gives?: unknown;
	gives_number?: 'inf' | '-inf' | 'nan';
	fails?: boolean;
}

const NUMBERS = { inf: Infinity, '-inf': -Infinity, nan: NaN };

test('values are converted as the engine converts them', () => {
	const cases = JSON.parse(readFileSync(new URL('./coerce-cases.json', import.meta.url), 'utf8')) as Case[];
	for (const c of cases) {
		const got = coerced(c.value, c.type);
		const said = JSON.stringify(c);
		if (c.fails) assert.deepEqual(got, c.value, said);
		else if (c.gives_number) assert.ok(Object.is(got, NUMBERS[c.gives_number]), said);
		else assert.deepEqual(got, c.gives, said);
	}
});
