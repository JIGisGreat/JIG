/* The page strip (docs/editors/layout-editor/pages.md#the-page-strip): a Layout made from the
   Layout Editor, its pages added, duplicated, given a template and notes, dragged into order and
   deleted, each an undo step, and the header's Page menu with the strip hidden; and a Document Template made from the Resource Manager (F28d). */

import { expect, openLayout, test } from './fixtures.ts';
import type { Page } from '@playwright/test';

const s = (value: unknown) => ({ kind: 'static', value });

interface Got { type: string; page: unknown; pages: { id: string; template: string | null; notes: string; components: { id: string; type: string }[] }[] }

async function layoutEditor(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
}

test('a Layout’s pages in the strip: added, duplicated, templated, noted, ordered and deleted (F28d)', async ({ page }) => {
	const tpl = (await (await page.request.post('/api/layouts', {
		data: { type: 'page_template', name: 'Letterhead', page: { w: 1280, h: 720 }, components: [{ id: 'h', type: 'text', props: { text: s('Letterhead') }, box: { x: 10, y: 10, w: 300, h: 40 } }] }
	})).json()) as { key: string };
	await layoutEditor(page);
	await page.getByRole('button', { name: 'New Layout', exact: true }).click();
	await expect(page.getByText(/^Page 1 of 1 · 1,?280 × 720 pixels$/)).toBeVisible();
	const strip = page.getByRole('toolbar', { name: 'Pages' });
	const thumbs = strip.getByRole('listitem');
	await expect(thumbs).toHaveCount(1);
	const id = await (async () => {
		const all = (await (await page.request.get('/api/layouts')).json()) as { layouts: { id: string; type: string }[] };
		return all.layouts.find((l) => l.type === 'layout')!.id;
	})();
	const saved = async () => (await (await page.request.get(`/api/layouts/${id}`)).json()) as Got;
	expect((await saved()).page).toEqual({ w: 1280, h: 720 });

	// Its template, from its right-click; drawn under it on the canvas and in the strip.
	await thumbs.first().click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Document Template', exact: true }).click();
	await page.getByRole('menuitem', { name: 'Letterhead' }).click();
	await expect(page.locator('.pc-under').getByText('Letterhead')).toBeVisible();
	await expect(thumbs.first().getByText('Letterhead')).toHaveCount(1);

	// Something on it, then duplicated: the copy is shown, with a component of its own.
	const sheet = (await page.locator('.pc-sheet').boundingBox())!;
	await page.mouse.move(sheet.x + 5, sheet.y + 5);
	await page.keyboard.press('Shift+A');
	await page.keyboard.type('Badge');
	await page.keyboard.press('Enter');
	await expect(page.locator('.pc-page > .pc-box')).toHaveCount(1);
	await thumbs.first().click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Duplicate Page' }).click();
	await expect(thumbs).toHaveCount(2);
	await expect(page.getByText(/^Page 2 of 2/)).toBeVisible();
	await expect(page.locator('.pc-page > .pc-box')).toHaveCount(1);

	// + adds a page after the one shown, on its template.
	await strip.getByRole('button', { name: 'Add Page' }).click();
	await expect(thumbs).toHaveCount(3);
	await expect(page.getByText(/^Page 3 of 3/)).toBeVisible();
	await expect(page.locator('.pc-under').getByText('Letterhead')).toBeVisible();
	await expect(page.locator('.pc-page > .pc-box')).toHaveCount(0);

	// Its notes, in the Layout tab.
	await page.getByRole('tab', { name: 'Layout', exact: true }).click();
	await page.getByRole('textbox', { name: 'Notes' }).fill('The end');

	// Dragged to the front, it's page 1.
	const from = (await thumbs.nth(2).boundingBox())!;
	const to = (await thumbs.first().boundingBox())!;
	await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
	await page.mouse.down();
	await page.mouse.move(to.x + 6, to.y + to.height / 2, { steps: 8 });
	await page.mouse.move(to.x + 4, to.y + to.height / 2, { steps: 2 });
	await page.mouse.up();
	await expect(page.getByText(/^Page 1 of 3/)).toBeVisible();

	await page.getByRole('button', { name: 'Save', exact: true }).first().click();
	await expect.poll(async () => (await saved()).pages.map((p) => [p.notes, p.components.length, p.template])).toEqual([
		['The end', 0, tpl.key], ['', 1, tpl.key], ['', 1, tpl.key]
	]);
	const got = await saved();
	expect(got.pages[1].components[0].id).not.toBe(got.pages[2].components[0].id);

	// Deleted, then undone.
	await thumbs.first().click({ button: 'right' });
	await page.getByRole('menuitem', { name: 'Delete Page' }).click();
	await expect(thumbs).toHaveCount(2);
	await expect(page.getByText(/^Page 1 of 2/)).toBeVisible();
	const edit = page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true });
	await edit.click();
	await page.getByRole('menuitem', { name: /^Undo Delete Page\b/ }).click();
	await expect(thumbs).toHaveCount(3);

	// With the strip hidden, the header's Page menu does the same for the page shown.
	await page.getByRole('button', { name: 'View', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Page Strip' }).click();
	await expect(strip).toBeHidden();
	await page.getByRole('button', { name: 'Page', exact: true }).first().click();
	await page.getByRole('menuitem', { name: 'Duplicate Page' }).click();
	await expect(page.getByText(/^Page 3 of 4/)).toBeVisible();
});

test('New Document Template in the Resource Manager makes one at a slide’s size (F28d)', async ({ page }) => {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();
	await page.getByRole('group', { name: 'New' }).getByRole('button', { name: 'New Document Template' }).click();
	await expect.poll(async () => {
		const all = (await (await page.request.get('/api/layouts')).json()) as { layouts: { type: string; page: unknown; name: string }[] };
		return all.layouts.filter((l) => l.type === 'page_template').map((l) => [l.type, l.page, l.name]);
	}).toEqual([['page_template', { w: 1280, h: 720 }, 'Document Template']]);
});
