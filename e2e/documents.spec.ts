/* A Word document in a Document Viewer (docs/editors/document-viewer.md#word-and-libreoffice-documents):
   shown as JIG reads it, in the theme, its words found and marked, its text sized, and Full
   Screen giving back the place it was read to; and edited as Markdown, what it leaves out said
   first, and saved back into it from the Text Editor. */

import { expect, openLayout, test } from './fixtures.ts';
import { makeDocx } from './docx-file.ts';

const BLOCKS = [
	{ h: 1, text: 'The Report' },
	'Some **bold** words to start.',
	{ rows: [['Name', 'Size'], ['Fox', '3']] },
	...Array.from({ length: 300 }, (_, i) => (i === 220 ? 'The quick brown fox, far down.' : `Paragraph ${i + 1}, with nothing to see.`)),
	{ h: 2, text: 'The End' }
];

test('a DOCX opens in a Document Viewer as JIG reads it, found in, sized and Full Screen (F35b)', async ({ page }) => {
	await page.request.put('/api/files/raw?path=report.docx', { data: makeDocx(BLOCKS) });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();

	// Double-click opens it in a Document Viewer, its headings, bold and table as the engine
	// wrote them.
	await page.getByRole('option', { name: /report\.docx/ }).dblclick();
	const viewer = page.getByRole('toolbar', { name: 'Document Viewer header' });
	const doc = page.getByRole('document', { name: 'report.docx' });
	await expect(doc.getByRole('heading', { name: 'The Report', level: 1 })).toBeVisible();
	await expect(doc.locator('strong')).toHaveText('bold');
	await expect(doc.getByRole('cell', { name: 'Fox' })).toBeVisible();
	await expect(doc.locator('style, script')).toHaveCount(0);

	// Finding words scrolls to them and marks them, the page's nodes unchanged.
	await doc.hover();
	await page.keyboard.press('Control+f');
	await page.keyboard.type('quick BROWN');
	await expect(viewer.getByText('1 of 1')).toBeVisible();
	const marked = () => page.evaluate(() => {
		const hit = [...(CSS.highlights.get('doc-current') ?? [])][0] as Range | undefined;
		return hit ? { text: hit.toString(), top: hit.getBoundingClientRect().top } : null;
	});
	await expect.poll(async () => (await marked())?.text).toBe('quick brown');
	// Drawn in the page's colour, the rule kept to the page (H85).
	const drawn = await page.evaluate(() => {
		const hit = [...(CSS.highlights.get('doc-current') ?? [])][0] as Range;
		return getComputedStyle(hit.startContainer.parentElement!, '::highlight(doc-current)').backgroundColor;
	});
	expect(drawn).not.toBe('rgba(0, 0, 0, 0)');
	const box = (await doc.boundingBox())!;
	await expect.poll(async () => {
		const top = (await marked())?.top ?? -1;
		return top >= box.y && top <= box.y + box.height;
	}).toBe(true);
	// Enter goes on to the next found, round to the first.
	await page.keyboard.press('Enter');
	await expect(viewer.getByText('1 of 1')).toBeVisible();

	// Zoom in makes the text larger.
	const size = () => doc.locator('p').first().evaluate((p) => parseFloat(getComputedStyle(p).fontSize));
	const before = await size();
	await viewer.getByRole('button', { name: 'Zoom In' }).click();
	await expect.poll(size).toBeGreaterThan(before);

	// Full Screen shows it over the window; End there is where the area goes on.
	await viewer.getByRole('button', { name: /^Full Screen/ }).click();
	const full = page.getByRole('dialog', { name: 'report.docx' });
	await expect(full.getByRole('heading', { name: 'The End' })).toBeAttached();
	await full.getByRole('document').focus();
	await page.keyboard.press('End');
	await expect(full.getByRole('heading', { name: 'The End' })).toBeInViewport();
	await page.keyboard.press('Escape');
	await expect(full).toBeHidden();
	await expect(doc.getByRole('heading', { name: 'The End' })).toBeInViewport();

	// Ctrl+Alt+Space over the area goes full screen, and the same keys leave it (E100).
	await doc.hover();
	await page.keyboard.press('Control+Alt+Space');
	await expect(full).toBeVisible();
	await page.keyboard.press('Control+Alt+Space');
	await expect(full).toBeHidden();
});

test('a DOCX is edited as Markdown beside itself, what Markdown leaves out said first (F35c)', async ({ page }) => {
	await page.request.put('/api/files/raw?path=plan.docx', { data: makeDocx([{ h: 1, text: 'The Plan' }, { centred: 'Centred by hand' }, 'Plain words.']) });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /plan\.docx/ }).dblclick();
	const viewer = page.getByRole('toolbar', { name: 'Document Viewer header' });
	await expect(page.getByRole('document', { name: 'plan.docx' }).getByRole('heading', { name: 'The Plan' })).toBeVisible();

	// What's left out is asked about; Cancel converts nothing.
	await viewer.getByRole('button', { name: 'Edit as Markdown, in the Text Editor' }).click();
	const ask = page.getByRole('dialog', { name: 'Edit “plan.docx” as Markdown?' });
	await expect(ask.getByRole('listitem')).toHaveText(['Formatting set by hand, in 1 paragraph']);
	await ask.getByRole('button', { name: 'Cancel' }).click();
	await expect(ask).toBeHidden();
	expect((await (await page.request.get('/api/files/info?path=plan.md')).json()).exists).toBe(false);

	// Going on converts it beside itself, naming it, and opens it in a Text Editor.
	await viewer.getByRole('button', { name: 'Edit as Markdown, in the Text Editor' }).click();
	await ask.getByRole('button', { name: 'Edit as Markdown' }).click();
	const text = page.getByRole('toolbar', { name: 'Text Editor header' });
	await expect(text.getByRole('textbox', { name: 'Text name' })).toHaveValue('plan.md');
	const saved = await (await page.request.get('/api/files/text?path=plan.md')).json();
	expect(saved.text).toMatch(/^---\ndocument: plan\.docx\n---\n\n# The Plan\n/);
});

test('a DOCX is viewed from a File Browser’s sidebar, and edited as Markdown from its right-click and the viewer’s browser', async ({ page }) => {
	await page.request.put('/api/files/raw?path=plan.docx', { data: makeDocx([{ h: 1, text: 'The Plan' }, { centred: 'Centred by hand' }]) });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	const ask = page.getByRole('dialog', { name: 'Edit “plan.docx” as Markdown?' });
	await page.getByRole('option', { name: /plan\.docx/ }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Edit as Markdown' }).click();
	await expect(ask.getByRole('listitem')).toHaveText(['Formatting set by hand, in 1 paragraph']);
	await ask.getByRole('button', { name: 'Cancel' }).click();

	// The sidebar's View opens it, as a PDF's does.
	await page.getByRole('option', { name: /plan\.docx/ }).click();
	const sidebar = page.locator('.fs');
	if (!(await sidebar.isVisible())) await page.getByRole('toolbar', { name: 'File Browser header' }).getByRole('button', { name: 'Sidebar' }).click();
	await sidebar.getByRole('button', { name: 'View' }).click();
	const viewer = page.getByRole('toolbar', { name: 'Document Viewer header' });
	await expect(page.getByRole('document', { name: 'plan.docx' }).getByRole('heading', { name: 'The Plan' })).toBeVisible();

	await viewer.getByRole('button', { name: 'Browse documents' }).click();
	await page.getByRole('menu', { name: 'Documents' }).getByRole('menuitem', { name: 'plan.docx' }).click({ button: 'right' });
	await page.getByRole('menu', { name: 'plan.docx' }).getByRole('menuitem', { name: 'Edit as Markdown' }).click();
	await expect(ask).toBeVisible();
});

test('a Markdown is saved as a document: back into the one it was made from, as a copy, or new (F35d)', async ({ page }) => {
	await page.request.put('/api/files/raw?path=memo.docx', { data: makeDocx([{ h: 1, text: 'The Memo' }, 'Plain words.']) });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /memo\.docx/ }).dblclick();
	const viewer = page.getByRole('toolbar', { name: 'Document Viewer header' });
	const shown = page.getByRole('document', { name: 'memo.docx' });
	await expect(shown.getByRole('heading', { name: 'The Memo' })).toBeVisible();
	// Written again while it's shown, it's read again.
	await page.request.put('/api/files/raw?path=memo.docx&overwrite=true', { data: makeDocx([{ h: 1, text: 'The Memo' }, 'Plain words.', 'Written elsewhere.']) });
	await expect(shown.getByText('Written elsewhere.')).toBeVisible();
	// Nothing left out: converted without asking.
	await viewer.getByRole('button', { name: 'Edit as Markdown, in the Text Editor' }).click();
	const text = page.getByRole('toolbar', { name: 'Text Editor header' });
	await expect(text.getByRole('textbox', { name: 'Text name' })).toHaveValue('memo.md');
	await page.locator('.cm-content').click();
	await page.keyboard.press('Control+End');
	await page.keyboard.type('\nAdded words.');

	// Saved first, then asked; Replace writes it back over the document.
	await text.getByRole('button', { name: 'Text', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Save as Document…' }).click();
	const ask = page.getByRole('dialog', { name: 'Save “memo.md” as “memo.docx”?' });
	await expect(ask.getByRole('radio', { name: 'Replace memo.docx' })).toBeChecked();
	await ask.getByRole('button', { name: 'Replace' }).click();
	const html = async (path: string) => (await (await page.request.get(`/api/documents/html?path=${encodeURIComponent(path)}`)).json()).html as string;
	await expect.poll(() => html('memo.docx')).toContain('Added words.');
	expect(await html('memo.docx')).not.toContain('document:');
	expect((await (await page.request.get('/api/files/text?path=memo.md')).json()).text).toContain('Added words.');

	// Or a copy, where the file dialog says.
	await text.getByRole('button', { name: 'Text', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Save as Document…' }).click();
	await ask.getByText('Save a copy…', { exact: true }).click();
	await expect(ask.getByRole('radio', { name: 'Save a copy…' })).toBeChecked();
	await ask.getByRole('button', { name: 'Save a Copy…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Save a Copy of “memo.docx”' });
	await dialog.getByRole('textbox', { name: 'File name' }).fill('memo 2.docx');
	await dialog.getByRole('button', { name: 'Save' }).click();
	await expect.poll(() => html('memo 2.docx').catch(() => '')).toContain('Added words.');

	// A Markdown made from scratch: a template if wanted, where the file dialog says, and kept
	// saving to it when asked.
	await page.request.put('/api/files/text', { data: { path: 'notes.md', text: '# Notes\n\nFrom scratch.\n', overwrite: true } });
	await text.getByRole('button', { name: 'Text', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /notes\.md/ }).dblclick();
	await expect(text.getByRole('textbox', { name: 'Text name' })).toHaveValue('notes.md');
	await text.getByRole('button', { name: 'Text', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Save as Document…' }).click();
	const fresh = page.getByRole('dialog', { name: 'Save “notes.md” as a document' });
	await fresh.getByRole('button', { name: 'Choose a DOCX, DOTX, ODT or OTT in the file dialog' }).click();
	await page.getByRole('dialog', { name: 'Choose a Template' }).getByRole('option', { name: /memo\.docx/ }).dblclick();
	await expect(fresh.getByRole('textbox', { name: 'Template' })).toHaveValue('memo.docx');
	await fresh.getByText('Keep saving to this document', { exact: true }).click();
	await fresh.getByRole('button', { name: 'Choose Where…' }).click();
	const where = page.getByRole('dialog', { name: 'Save “notes.md” as a Document' });
	await expect(where.getByRole('textbox', { name: 'File name' })).toHaveValue('notes.docx');
	await where.getByRole('button', { name: 'Save' }).click();
	await expect.poll(() => html('notes.docx').catch(() => '')).toContain('From scratch.');
	await expect.poll(async () => (await (await page.request.get('/api/files/text?path=notes.md')).json()).text).toBe('---\ndocument: notes.docx\n---\n\n# Notes\n\nFrom scratch.\n');
	// From then on, it's written back.
	await text.getByRole('button', { name: 'Text', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Save as Document…' }).click();
	await expect(page.getByRole('dialog', { name: 'Save “notes.md” as “notes.docx”?' })).toBeVisible();
});
