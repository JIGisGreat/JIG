/* Outlines (E104): the Text Editor's toolbar shows a Markdown text's headings and a Fountain
   script's scenes, going to one in each mode and marking the one being read
   (docs/editors/text-editor/editing.md#outline); the Document Viewer's toolbar and sidebar, a PDF's
   bookmarks in the one and its details in the other (docs/editors/document-viewer.md#outline). */

import { expect, openLayout, test } from './fixtures.ts';
import { makePdf } from './pdf-file.ts';
import type { Page } from '@playwright/test';

/** Writes `name` and opens it in a Text Editor, in place of the node editor. */
async function openText(page: Page, name: string, text: string): Promise<void> {
	await page.request.put('/api/files/text', { data: { path: name, text, overwrite: true } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Text Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Open…' }).click();
	await page.getByRole('dialog', { name: 'Open Text' }).getByRole('option', { name: new RegExp(name.replace('.', '\\.')) }).dblclick();
	await expect(page.locator('.cm-content')).toBeVisible();
}

const filler = (n: number) => Array.from({ length: 40 }, (_, i) => `Line ${i + 1} of section ${n}.`).join('\n\n');

test("a Markdown text's outline goes to a heading in each mode and marks the one being read (E104)", async ({ page }) => {
	const text = ['# The Notes', filler(1), '## First section', filler(2), '### A detail', filler(3), '## Second section', filler(4)].join('\n\n');
	await openText(page, 'notes.md', text);
	const header = page.getByRole('toolbar', { name: 'Text Editor header' });
	await header.getByRole('button', { name: 'Outline' }).click();
	const outline = page.getByRole('tree', { name: 'Outline' });
	await expect(outline.getByRole('treeitem')).toHaveText(['The Notes', 'First section', 'A detail', 'Second section']);
	await expect(outline.getByRole('treeitem', { name: 'A detail' })).toHaveAttribute('aria-level', '3');

	// Clicking one puts the cursor on its line, in view, and marks it.
	await outline.getByRole('treeitem', { name: 'Second section' }).click();
	await expect(page.locator('.cm-activeLine')).toContainText('Second section');
	await expect(page.locator('.cm-activeLine')).toBeInViewport();
	await expect(outline.getByRole('treeitem', { name: 'Second section' })).toHaveAttribute('aria-current', 'location');

	// Another heading, above: it's marked instead.
	await outline.getByRole('treeitem', { name: 'First section' }).click();
	await expect(outline.getByRole('treeitem', { name: 'First section' })).toHaveAttribute('aria-current', 'location');

	// In Reading, a heading goes to the top of the page, and scrolling marks the one there.
	await header.getByRole('radio', { name: 'Reading' }).locator('..').click();
	const reading = page.getByRole('region', { name: 'Reading' });
	await outline.getByRole('treeitem', { name: 'A detail' }).click();
	await expect(reading.getByRole('heading', { name: 'A detail' })).toBeInViewport();
	await reading.evaluate((el) => (el.scrollTop = 0));
	await expect(outline.getByRole('treeitem', { name: 'The Notes' })).toHaveAttribute('aria-current', 'location');

	// T over the area hides it again.
	await reading.hover();
	await page.keyboard.press('t');
	await expect(outline).toBeHidden();
});

test("a Fountain script's outline is its sections and scenes, gone to in Reading too (E104)", async ({ page }) => {
	const action = (n: number) => Array.from({ length: 30 }, (_, i) => `Something happens, ${n}.${i + 1}.`).join('\n\n');
	const script = ['Title: The Script', '', '# Act One', '', 'INT. HOUSE - DAY #1#', '', action(1), '', 'EXT. ROAD - NIGHT', '', action(2), '', '# Act Two', '', 'INT. CAR - LATER', '', action(3)].join('\n');
	await openText(page, 'script.fountain', script);
	const header = page.getByRole('toolbar', { name: 'Text Editor header' });
	await header.getByRole('button', { name: 'Outline' }).click();
	const outline = page.getByRole('tree', { name: 'Outline' });
	await expect(outline.getByRole('treeitem')).toHaveText(['Act One', '1 INT. HOUSE - DAY', 'EXT. ROAD - NIGHT', 'Act Two', 'INT. CAR - LATER']);
	await expect(outline.getByRole('treeitem', { name: 'EXT. ROAD - NIGHT' })).toHaveAttribute('aria-level', '2');

	await outline.getByRole('treeitem', { name: 'INT. CAR - LATER' }).click();
	await expect(page.locator('.cm-activeLine')).toContainText('INT. CAR - LATER');
	await expect(outline.getByRole('treeitem', { name: 'INT. CAR - LATER' })).toHaveAttribute('aria-current', 'location');

	// In Reading, the scene's printed line comes to the top.
	await header.getByRole('radio', { name: 'Reading' }).locator('..').click();
	const reading = page.getByRole('region', { name: 'Reading' });
	await outline.getByRole('treeitem', { name: 'EXT. ROAD - NIGHT' }).click();
	await expect(reading.getByText('EXT. ROAD - NIGHT')).toBeInViewport();
	await expect(outline.getByRole('treeitem', { name: 'EXT. ROAD - NIGHT' })).toHaveAttribute('aria-current', 'location');
});

test("the Document Viewer's toolbar is a PDF's bookmarks and its sidebar the details (E104)", async ({ page }) => {
	const pages = Array.from({ length: 30 }, (_, i) => [`Page ${i + 1} of the report`]);
	const bookmarks = [
		{ title: 'Chapter One', page: 1, under: [{ title: 'A Part', page: 5 }] },
		{ title: 'Chapter Two', page: 22 }
	];
	await page.request.put('/api/files/raw?path=report.pdf', { data: makePdf(pages, bookmarks) });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /report\.pdf/ }).dblclick();
	const header = page.getByRole('toolbar', { name: 'Document Viewer header' });
	await expect(header.getByText('of 30')).toBeVisible();

	// The header's toggles open the toolbar and the sidebar.
	await header.getByRole('button', { name: 'Outline' }).click();
	const outline = page.getByRole('tree', { name: 'Outline' });
	await expect(outline.getByRole('treeitem')).toHaveText(['Chapter One', 'A Part', 'Chapter Two']);
	await header.getByRole('button', { name: 'Sidebar' }).click();
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await expect(sidebar.getByText('Pages', { exact: true })).toBeVisible();
	await expect(sidebar.getByText('30', { exact: true })).toBeVisible();
	await expect(sidebar.getByText('report.pdf', { exact: true })).toBeVisible();

	// A bookmark goes to its page, and is marked as the one being read.
	await outline.getByRole('treeitem', { name: 'Chapter Two' }).click();
	await expect(header.getByRole('slider', { name: 'Page' })).toHaveAttribute('aria-valuenow', '22');
	await expect(outline.getByRole('treeitem', { name: 'Chapter Two' })).toHaveAttribute('aria-current', 'location');
	await outline.getByRole('treeitem', { name: 'A Part' }).click();
	await expect(header.getByRole('slider', { name: 'Page' })).toHaveAttribute('aria-valuenow', '5');
	await expect(outline.getByRole('treeitem', { name: 'A Part' })).toHaveAttribute('aria-current', 'location');

	// T and N over the area close them again.
	await page.getByRole('document', { name: 'report.pdf' }).hover();
	await page.keyboard.press('t');
	await page.keyboard.press('n');
	await expect(outline).toBeHidden();
	await expect(sidebar).toBeHidden();
});
