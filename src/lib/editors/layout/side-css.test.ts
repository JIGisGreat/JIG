/* A site's theme on both sides (./side-css.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { sidesCss } from './side-css.ts';

test('both sides: light at first, dark when the system asks, either once the reader chooses', () => {
	const css = sidesCss('.pub', '--bg: white;', '--bg: black;');
	const lines = css.split('\n');
	assert.equal(lines[0], '.pub { --bg: white; }');
	assert.match(lines[1], /^@media \(prefers-color-scheme: dark\) \{ html:not\(\[data-side="light"\]\) \.pub \{ --bg: black; \} \}$/);
	assert.equal(lines[2], 'html[data-side="dark"] .pub { --bg: black; }');
});
