/* Format String's templates (./format_string.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { templateProblem } from './format_string.ts';

test('a template being edited says why Python couldn’t read it, as it’s typed (QA-127)', () => {
	assert.equal(templateProblem('Hello {name}, {{braces}}'), null);
	assert.deepEqual(templateProblem('Send {"a": 1}'), { kind: 'name', raw: '"a"' });
	assert.deepEqual(templateProblem('A lone { brace'), { kind: 'unclosed' });
	assert.deepEqual(templateProblem('A lone } brace'), { kind: 'single' });
	assert.deepEqual(templateProblem('{price:{0}}'), { kind: 'name', raw: '0' });
	assert.deepEqual(templateProblem('{a!rr}'), { kind: 'conversion' });
});
