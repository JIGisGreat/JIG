/* Fonts as CSS (./font-faces.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { fontFaceCss } from './font-faces.ts';

const url = (id: string, file: string) => `/api/fonts/${id}/files/${encodeURIComponent(file)}`;

test('each of a font’s files is a face of its family, by weight and style (268d)', () => {
	const css = fontFaceCss([{ id: 'f1', name: 'Aileron', files: [
		{ file: 'Aileron Regular.ttf', weight: '400', style: 'normal' },
		{ file: 'Aileron-Italic.woff2', weight: '100 900', style: 'italic' }
	] }], url);
	assert.equal(css.split('\n').length, 2);
	assert.match(css, /font-family: "Aileron"; src: url\("\/api\/fonts\/f1\/files\/Aileron%20Regular\.ttf"\) format\("truetype"\); font-weight: 400; font-style: normal;/);
	assert.match(css, /format\("woff2"\); font-weight: 100 900; font-style: italic;/);
});

test('what CSS couldn’t take is left out (268d)', () => {
	assert.equal(fontFaceCss([{ id: 'f', name: 'Bad"; } *{', files: [{ file: 'a.ttf', weight: '400', style: 'normal' }] }], url), '');
	assert.equal(fontFaceCss([{ id: 'f', name: 'Ok', files: [{ file: 'a.svg', weight: '400', style: 'normal' }, { file: 'b.ttf', weight: 'bold; x', style: 'normal' }] }], url), '');
	assert.equal(fontFaceCss([], url), '');
});
