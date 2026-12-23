/* The Text Editor (docs/editors/text-editor/README.md): a text whose file is gone closes, unless it
   has unsaved changes (3a8d); opening through the file dialog (cd8b) and by dropping (bd28);
   Markdown's modes (9793); Fountain's (2871); encodings other than UTF-8 (Q32); and a new area
   showing the open text (Q-30c). */

import { mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const NAME = 'notes.txt';

/** Write a file in the files folder and open it in a Text Editor, in place of the Layout
    workspace's node editor. */
async function openNotes(page: Page, text = 'Hello'): Promise<void> {
	await page.request.put('/api/files/text', { data: { path: NAME, text: `${text}\n`, overwrite: true } });
	await openText(page, text);
}

/** Open notes.txt, written already, in a Text Editor in place of the node editor. */
async function openText(page: Page, text: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: new RegExp(NAME) }).dblclick();
	await expect(page.locator('.cm-content')).toContainText(text);
}

const filesFolder = async (page: Page) => ((await (await page.request.get('/api/health')).json()) as { paths: { files: string } }).paths.files;

const deleteNotes = (page: Page) => page.request.delete(`/api/files?path=${NAME}&contents=false`);

test('closes a text deleted elsewhere (3a8d)', async ({ page }) => {
	await openNotes(page);
	await deleteNotes(page);
	await expect(page.getByText('No text open.').first()).toBeVisible();
});

test('a second Text Editor area shows the open text, as a new Terminal area does (Q-30c)', async ({ page }) => {
	await openNotes(page, 'Shared');
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await expect(page.locator('.cm-content')).toHaveCount(2);
	await expect(page.locator('.cm-content').nth(1)).toContainText('Shared');
});

test('keeps a deleted text with unsaved changes, to save again (3a8d)', async ({ page }) => {
	await openNotes(page);
	await page.locator('.cm-content').click();
	await page.keyboard.type('More');
	await deleteNotes(page);
	await expect(page.getByText(/The file was deleted or moved by/)).toBeVisible();
	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect(async () => {
		const res = await page.request.get(`/api/files/text?path=${NAME}`);
		expect(((await res.json()) as { text: string }).text).toContain('More');
	}).toPass();
	await expect(page.getByText(/The file was deleted or moved by/)).toHaveCount(0);
});

test('closes a text another program deleted, when the pointer comes in (3a8d)', async ({ page }) => {
	await openNotes(page);
	const files = await filesFolder(page);
	// Over the Info editor, then back.
	const info = (await page.getByRole('log').boundingBox())!;
	await page.mouse.move(info.x + info.width / 2, info.y + info.height / 2);
	rmSync(join(files, NAME));
	const box = (await page.locator('.te').first().boundingBox())!;
	await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
	await expect(page.getByText('No text open.').first()).toBeVisible();
});

test('reloads a text another program changed, with nothing asked (Q29 36ca)', async ({ page }) => {
	await openNotes(page);
	const files = await filesFolder(page);
	// Over the Info editor, so it's heard rather than looked for.
	const info = (await page.getByRole('log').boundingBox())!;
	await page.mouse.move(info.x + info.width / 2, info.y + info.height / 2);
	// Written until it's heard: the file is watched a moment after it's shown.
	let n = 0;
	await expect(async () => {
		writeFileSync(join(files, NAME), `Written elsewhere ${++n}\n`);
		await expect(page.locator('.cm-content')).toContainText(`Written elsewhere ${n}`, { timeout: 2000 });
	}).toPass();
});

test('marks a text whose file another program made something other than text (QA-44)', async ({ page }) => {
	await openNotes(page);
	const files = await filesFolder(page);
	// Over the Info editor, so it's heard rather than looked for.
	const info = (await page.getByRole('log').boundingBox())!;
	await page.mouse.move(info.x + info.width / 2, info.y + info.height / 2);
	// Written until it's heard: the file is watched a moment after it's shown.
	let n = 0;
	await expect(async () => {
		writeFileSync(join(files, NAME), Buffer.from([0x89, 0x50, 0x4e, 0x47, 0, 0, 0, ++n, 0xff, 0xfe, 0, 0]));
		await expect(page.getByText(/The file was changed by/)).toBeVisible({ timeout: 2000 });
	}).toPass();
});

test('Open lists only text files in the file dialog (cd8b)', async ({ page }) => {
	await page.request.put('/api/files/text', { data: { path: 'picture.png', text: 'not really', overwrite: true } });
	await page.request.put('/api/files/text', { data: { path: 'README', text: 'Read me\n', overwrite: true } });
	// An extension no table knows: the engine is asked about it as the dialog lists it (QA-125).
	await page.request.put('/api/files/text', { data: { path: 'dump.surql', text: 'DEFINE TABLE notes;\n', overwrite: true } });
	await page.request.put('/api/files/raw?path=blob.zzq', { data: Buffer.from([0, 1, 2, 3]) });
	await openNotes(page);
	await page.getByRole('button', { name: 'Text', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Open…' }).click();
	const dialog = page.getByRole('dialog', { name: 'Open Text' });
	await expect(dialog.getByRole('option', { name: /notes\.txt/ })).toBeVisible();
	await expect(dialog.getByRole('option', { name: /README/ })).toBeVisible();
	await expect(dialog.getByRole('option', { name: /picture\.png/ })).toHaveCount(0);
	await expect(dialog.getByRole('option', { name: /dump\.surql/ })).toBeVisible();
	await expect(dialog.getByRole('option', { name: /blob\.zzq/ })).toHaveCount(0);
});

test('a text file dropped from a File Browser opens (bd28)', async ({ page }) => {
	await page.request.put('/api/files/text', { data: { path: NAME, text: 'Dropped\n', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('button', { name: 'Editor type: Info' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	// By its name: the rest of a row starts a box (docs/editors/window/area-header.md#selecting-many).
	await page.getByRole('option', { name: new RegExp(NAME) }).getByText(NAME, { exact: true }).dragTo(page.locator('.te').first());
	await expect(page.locator('.cm-content')).toContainText('Dropped');
});

test('a Markdown text is shown in Source, Live Preview or Reading, Ctrl+E between them (9793)', async ({ page }) => {
	await page.request.put('/api/files/text', { data: { path: 'readme.md', text: '# Title\n\nSome **bold** text\n', overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /readme\.md/ }).dblclick();
	const content = page.locator('.cm-content');
	// Live Preview, by default: the marks hidden until the cursor is in them.
	await expect(content).toContainText('Some bold text');
	await expect(content).not.toContainText('#');
	await expect(page.locator('.cm-lp-h1')).toHaveText('Title');
	await content.getByText('bold').click();
	await expect(content).toContainText('Some **bold** text');
	// Reading, and back to editing.
	await page.keyboard.press('Control+e');
	const reading = page.getByRole('region', { name: 'Reading' });
	await expect(reading.getByRole('heading', { name: 'Title' })).toBeVisible();
	await expect(reading.locator('strong')).toHaveText('bold');
	await expect(content).toBeHidden();
	await page.keyboard.press('Control+e');
	await expect(reading).toBeHidden();
	await expect(content).toBeVisible();
	// Source, from the header: the Markdown as it is.
	const header = page.getByRole('toolbar', { name: 'Text Editor header' });
	await header.getByRole('radio', { name: 'Source' }).locator('..').click();
	await expect(content).toContainText('# Title');
	await expect(page.locator('.cm-lp-h1')).toHaveCount(0);
	await page.locator('.cm-line').last().click();
	// Alt+click adds a cursor, as in VS Code.
	await page.locator('.cm-line').first().click({ modifiers: ['Alt'] });
	await expect(page.locator('.cm-cursor')).toHaveCount(2);
	await page.keyboard.press('Control+e');
	await expect(reading.getByRole('heading', { name: 'Title' })).toBeVisible();
	await page.keyboard.press('Control+e');
	await expect(content).toContainText('# Title');
});

test("Live Preview draws a Markdown text's lists, tasks, quotes, rules, code, tables and charts (9793)", async ({ page }) => {
	const text = [
		'Top', '', '- one', '- [ ] todo', '', '> said', '', '---', '', '```py', 'x = 1', '```', '',
		'| A | B |', '|---|---|', '| 1 | 2 |', '', '```chart', '{"xAxis":{"data":["a"]},"yAxis":{},"series":[{"type":"bar","data":[1]}]}', '```', '', 'End'
	].join('\n');
	await page.request.put('/api/files/text', { data: { path: 'blocks.md', text: `${text}\n`, overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /blocks\.md/ }).dblclick();
	const content = page.locator('.cm-content');
	await expect(content).toContainText('Top');
	// A bullet, a box, a quote without its mark, a rule, a code block without its fences.
	await expect(page.locator('.cm-lp-bullet')).toHaveCount(1);
	await expect(content).not.toContainText('[ ]');
	await expect(page.locator('.cm-lp-quote')).toHaveText('said');
	await expect(page.locator('.cm-lp-hr')).toHaveCount(1);
	await expect(page.locator('.cm-lp-fence').first()).toHaveText('');
	await expect(content).not.toContainText('```');
	// A table and a chart, drawn.
	await expect(page.locator('.cm-lp-block table')).toBeVisible();
	await expect(page.locator('.cm-lp-block .md-chart')).toBeVisible();
	// Ticking the box ticks it in the text.
	await page.locator('.cm-lp-task').click();
	await expect(page.locator('.cm-lp-task')).toBeChecked();
	await page.getByRole('toolbar', { name: 'Text Editor header' }).getByRole('radio', { name: 'Source' }).locator('..').click();
	await expect(content).toContainText('- [x] todo');
	await page.getByRole('toolbar', { name: 'Text Editor header' }).getByRole('radio', { name: 'Live Preview' }).locator('..').click();
	// Clicking the table shows its Markdown, to edit.
	await page.locator('.cm-lp-block td').first().click();
	await expect(content).toContainText('| 1 | 2 |');
	await expect(page.locator('.cm-lp-block table')).toHaveCount(0);
});

test("a Fountain script's lines are highlighted as their elements (2871)", async ({ page }) => {
	const script = 'Title: Brick\n\nINT. HOUSE - DAY #1#\n\nBrick *walks* in. [[a note]]\n\nBRICK (V.O.)\nWhere is everyone?\n(beat)\n\nCUT TO:\n';
	await page.request.put('/api/files/text', { data: { path: 'brick.fountain', text: script, overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /brick\.fountain/ }).dblclick();
	await page.getByRole('toolbar', { name: 'Text Editor header' }).getByRole('radio', { name: 'Source' }).locator('..').click();
	await expect(page.locator('.cm-ft-scene-heading')).toHaveText('INT. HOUSE - DAY #1#');
	await expect(page.locator('.cm-ft-number')).toHaveText('#1#');
	await expect(page.locator('.cm-ft-character')).toHaveText('BRICK (V.O.)');
	await expect(page.locator('.cm-ft-extension')).toHaveText('(V.O.)');
	await expect(page.locator('.cm-ft-dialogue')).toHaveText('Where is everyone?');
	await expect(page.locator('.cm-ft-parenthetical')).toHaveText('(beat)');
	await expect(page.locator('.cm-ft-transition')).toHaveText('CUT TO:');
	await expect(page.locator('.cm-ft-key')).toHaveText('Title:');
	await expect(page.locator('.cm-ft-i')).toHaveText('walks');
	await expect(page.locator('.cm-ft-hidden')).toHaveText('[[a note]]');
	// Typing reads the lines again: a blank line before the dialogue makes the name action.
	await page.locator('.cm-ft-character').click();
	await page.keyboard.press('End');
	await page.keyboard.press('Enter');
	await expect(page.locator('.cm-ft-character')).toHaveCount(0);
	await expect(page.locator('.cm-ft-dialogue')).toHaveCount(0);
});

test("a Fountain script's Live Preview lays it out as a script, its marks where the cursor is (2871)", async ({ page }) => {
	const script = '.INT. HOUSE - DAY\n\nBrick **walks** in.\n\n@McCLANE (V.O.) ^\nWhere is everyone?\n(beat)\n\n> THE END <\n';
	await page.request.put('/api/files/text', { data: { path: 'live.fountain', text: script, overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /live\.fountain/ }).dblclick();
	const header = page.getByRole('toolbar', { name: 'Text Editor header' });
	// Live Preview, by default.
	await expect(header.getByRole('radio', { name: 'Live Preview' })).toBeChecked();
	await expect(page.locator('.cm-fl')).toBeVisible();
	// Marks hidden, the elements in their places.
	await expect(page.locator('.cm-fl-scene-heading')).toHaveText('INT. HOUSE - DAY');
	await expect(page.locator('.cm-fl-character')).toHaveText('McCLANE (V.O.)');
	await expect(page.locator('.cm-fl-centred')).toHaveText('THE END');
	await expect(page.locator('.cm-fl-action')).toHaveText('Brick walks in.');
	await expect(page.locator('.cm-ft-b')).toHaveText('walks');
	const indent = (cls: string) => page.locator(cls).evaluate((el) => el.getBoundingClientRect().left + parseFloat(getComputedStyle(el).paddingInlineStart));
	const action = await indent('.cm-fl-action');
	// A character's width, from the action's text: Courier Prime's are all the same.
	const ch = await page.locator('.cm-fl-action').evaluate((el) => {
		const range = document.createRange();
		range.selectNodeContents(el);
		return range.getBoundingClientRect().width / (el.textContent ?? '').length;
	});
	expect(Math.round(((await indent('.cm-fl-character')) - action) / ch)).toBe(22);
	expect(Math.round(((await indent('.cm-fl-dialogue')) - action) / ch)).toBe(10);
	expect(Math.round(((await indent('.cm-fl-parenthetical')) - action) / ch)).toBe(16);
	// On a line, its marks show; in bold text, its marks show.
	await page.locator('.cm-fl-character').click();
	await expect(page.locator('.cm-fl-character')).toHaveText('@McCLANE (V.O.) ^');
	await expect(page.locator('.cm-fl-scene-heading')).toHaveText('INT. HOUSE - DAY');
	await page.locator('.cm-ft-b').click();
	await expect(page.locator('.cm-fl-action')).toHaveText('Brick **walks** in.');
	await expect(page.locator('.cm-fl-character')).toHaveText('McCLANE (V.O.)');
	// Source shows it as it is.
	await header.getByRole('radio', { name: 'Source' }).locator('..').click();
	await expect(page.locator('.cm-fl')).toHaveCount(0);
	await expect(page.locator('.cm-ft-scene-heading')).toHaveText('.INT. HOUSE - DAY');
});

test("a Fountain script's Reading is its pages as printed, the sidebar counting them (2871)", async ({ page }) => {
	const speech = Array.from({ length: 30 }, (_, i) => `Line ${i} of a long speech.`).join('\n');
	const script = `Title: The Long Night\nAuthor: A. Writer\n\nINT. HOUSE - DAY\n\nBrick walks in.\n\nBRICK\n${speech}\n\nSTEEL\n${speech}\n`;
	await page.request.put('/api/files/text', { data: { path: 'pages.fountain', text: script, overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: /pages\.fountain/ }).dblclick();
	await expect(page.locator('.cm-fl')).toBeVisible();
	await page.locator('.cm-fl-action').click();
	await page.keyboard.press('Control+e');
	const reading = page.getByRole('region', { name: 'Reading' });
	// The title page, then the pages, the second numbered, a speech split with (MORE).
	await expect(reading.getByRole('group', { name: 'Title page' })).toContainText('The Long Night');
	const first = reading.getByRole('group', { name: 'Page 1', exact: true });
	await expect(first.locator('.sp-scene_heading')).toHaveText('INT. HOUSE - DAY');
	await expect(first.locator('.sp-number')).toHaveCount(0);
	await expect(first.locator('.sp-more')).toHaveText('(MORE)');
	const second = reading.getByRole('group', { name: 'Page 2', exact: true });
	// Drawn once near the view.
	await second.scrollIntoViewIfNeeded();
	await expect(second.locator('.sp-number')).toHaveText('2.');
	await expect(second.locator('.sp-character')).toHaveText("STEEL (CONT'D)");
	// Each piece at its column: a character's name 22 characters in, ten an inch on 8.5.
	const place = await first.evaluate((sheet) => {
		const width = sheet.getBoundingClientRect().width;
		const left = (cls: string) => sheet.querySelector(cls)!.getBoundingClientRect().left - sheet.getBoundingClientRect().left;
		return [left('.sp-action'), left('.sp-character')].map((x) => Math.round((x / width) * 85));
	});
	expect(place).toEqual([15, 37]);
	// The sidebar's count, following what's typed once back in Live Preview.
	await page.getByRole('toolbar', { name: 'Text Editor header' }).getByRole('button', { name: 'View' }).click();
	await page.getByRole('menuitem', { name: 'Sidebar' }).click();
	const prop = (name: string) => page.locator('.te-props > div', { has: page.locator('dt', { hasText: new RegExp(`^${name}$`) }) }).locator('dd');
	const pages = prop('Pages');
	await expect(pages).toHaveText('2');
	await expect(prop('Running time')).toHaveText('About 2 minutes');
	await page.keyboard.press('Control+e');
	await page.locator('.cm-fl-action').click();
	await page.keyboard.press('Control+End');
	await page.keyboard.type('\n===\n\nLater.');
	await expect(pages).toHaveText('3');
	await page.keyboard.press('Control+e');
	const third = reading.getByRole('group', { name: 'Page 3', exact: true });
	await third.scrollIntoViewIfNeeded();
	await expect(third.locator('.sp-action')).toHaveText('Later.');
});

test('a text in another encoding is read and saved in it, and can be reopened or saved in another (Q32)', async ({ page }) => {
	await page.goto('/');
	const folder = await filesFolder(page);
	mkdirSync(folder, { recursive: true });
	const path = join(folder, NAME);
	writeFileSync(path, Buffer.from('Crème brûlée\r\n', 'latin1'));
	await openText(page, 'Crème brûlée');
	const encoding = page.getByRole('button', { name: 'Windows-1252' });
	await expect(encoding).toBeVisible();

	// Typing and saving keeps the encoding and the line endings.
	await page.locator('.cm-content').click();
	await page.keyboard.press('Control+End');
	await page.keyboard.type('Été');
	await page.keyboard.press('Control+s');
	await expect.poll(() => readFileSync(path).toString('latin1')).toBe('Crème brûlée\r\nÉté');

	// Read as Cyrillic, then detected again.
	await encoding.click();
	await page.getByRole('menuitem', { name: 'Reopen with Encoding' }).hover();
	await page.getByRole('menuitem', { name: 'Cyrillic (Windows-1251)' }).click();
	await expect(page.locator('.cm-content')).toContainText('Crиme');
	await page.getByRole('button', { name: 'Windows-1251' }).click();
	await page.getByRole('menuitem', { name: 'Reopen with Encoding' }).hover();
	await page.getByRole('menuitem', { name: 'Detect' }).click();
	await expect(page.locator('.cm-content')).toContainText('Crème');

	// A character Windows-1252 doesn't have isn't saved; in UTF-8 it is.
	await page.locator('.cm-content').click();
	await page.keyboard.press('Control+End');
	await page.keyboard.type(' 😀');
	await page.keyboard.press('Control+s');
	await expect(page.getByText(/“😀” on line 2 isn't in Western \(Windows-1252\)/).first()).toBeVisible();
	await page.getByRole('button', { name: 'Windows-1252' }).click();
	await page.getByRole('menuitem', { name: 'Save with Encoding' }).hover();
	await page.getByRole('menuitem', { name: 'UTF-8', exact: true }).click();
	await expect.poll(() => readFileSync(path, 'utf8')).toBe('Crème brûlée\r\nÉté 😀');
	await expect(page.getByRole('button', { name: 'UTF-8', exact: true })).toBeVisible();
});

test("a text's Find panel isn't a pop-up: Esc still acts in other editors while it's open (H84)", async ({ page }) => {
	await openNotes(page);
	await page.locator('.cm-content').click();
	await page.keyboard.press('Control+f');
	await expect(page.locator('.cm-search')).toBeVisible();
	// The Open dialog is gone once it has faded; the Find panel stays.
	const open = () => page.evaluate(async () => (await import('/src/lib/utils/overlay_open.ts')).overlayOpen());
	await expect.poll(open).toBe(false);
	await expect(page.locator('.cm-search')).toBeVisible();
});
