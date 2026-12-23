/* Blender's curve mapping as the engine evaluates it (./curve_map.ts), the cases
   `engine/tests/test_curves.py` reads too; run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { evaluate, makeTable, normalize, type Clip, type CurvePoint } from './curve_map.ts';

interface Cases {
    clip:  Clip;
    cases: { name: string; points: CurvePoint[]; extend: string; x: number[]; y: number[] }[];
}

const CASES: Cases = JSON.parse(readFileSync(new URL('./curve_map_cases.json', import.meta.url), 'utf8'));

for (const c of CASES.cases) {
    test(`curve: ${c.name}`, () => {
        const table = makeTable(c.points, CASES.clip, c.extend === 'extrapolated');
        c.x.forEach((x, i) => assert.ok(Math.abs(evaluate(table, x) - c.y[i]) < 1e-9, `${x}: ${evaluate(table, x)} is not ${c.y[i]}`));
    });
}

test('a value is made whole as the engine makes it', () => {
    const m = normalize({ curves: { r: [[1, 1], [0, 0.5, 'vector'], 'no'] }, extend: 'sideways' }, 'rgb');
    assert.deepEqual(Object.keys(m.curves), ['c', 'r', 'g', 'b']);
    assert.deepEqual(m.curves.r, [{ x: 0, y: 0.5, handle: 'vector' }, { x: 1, y: 1 }]);
    assert.deepEqual(m.curves.c, [{ x: 0, y: 0 }, { x: 1, y: 1 }]);
    assert.equal(m.extend, 'extrapolated');
    assert.deepEqual(m.clip, CASES.clip);
});
