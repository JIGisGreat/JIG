/* The front matter naming a Markdown's document (./document-front.ts), run by `npm run test:editor`. */

import assert from 'node:assert/strict';
import { test } from 'node:test';
import { documentNamed, namingDocument, relativeTo } from './document-front.ts';

test('a document named is found from the Markdown’s folder', () => {
	assert.equal(documentNamed('---\ndocument: report.docx\n---\n\n# Hi\n', '/f/notes/report.md'), '/f/notes/report.docx');
	assert.equal(documentNamed('---\ntitle: X\ndocument: "../my: report.odt"\n---\n', '/f/notes/a.md'), '/f/my: report.odt');
	assert.equal(documentNamed('---\r\ndocument: out\\a.docx\r\n---\r\n', 'C:\\f\\a.md'), 'C:\\f\\out\\a.docx');
	assert.equal(documentNamed('---\ndocument: /elsewhere/a.docx\n---\n', '/f/a.md'), '/elsewhere/a.docx');
	// Only what's written back, in front matter at the very start.
	assert.equal(documentNamed('---\ndocument: a.pdf\n---\n', '/f/a.md'), null);
	assert.equal(documentNamed('# Hi\n\ndocument: a.docx\n', '/f/a.md'), null);
	assert.equal(documentNamed('---\ndocument: a.docx\n---\n', null), null);
});

test('a path is named from a folder as the engine names it', () => {
	assert.equal(relativeTo('/f/notes', '/f/notes/a.docx'), 'a.docx');
	assert.equal(relativeTo('/f/notes', '/f/out/a.docx'), '../out/a.docx');
	assert.equal(relativeTo('C:\\f\\notes', 'C:\\f\\a.docx'), '../a.docx');
	assert.equal(relativeTo('C:\\f', 'D:\\a.docx'), 'D:\\a.docx');
});

test('naming a document keeps the rest of the front matter and the text', () => {
	assert.equal(namingDocument('# Hi\n', 'a.docx'), '---\ndocument: a.docx\n---\n\n# Hi\n');
	assert.equal(namingDocument('---\ntitle: X\n---\n# Hi\n', 'a b.docx'), '---\ndocument: a b.docx\ntitle: X\n---\n# Hi\n');
	assert.equal(namingDocument('---\ndocument: old.docx\ntags: [a]\n---\n\nText', '../new: one.odt'), '---\ndocument: "../new: one.odt"\ntags: [a]\n---\n\nText');
	const named = namingDocument('Text', 'x/y.docx');
	assert.equal(documentNamed(named, '/f/a.md'), '/f/x/y.docx');
});
