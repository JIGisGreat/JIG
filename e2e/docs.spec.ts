/* The Docs editor (docs/editors/docs.md#the-docs-editor): the contents, a page with its links
   followed in place, Back and Forward, the page's headings, and Show opening a page at a heading;
   every sidebar's Docs tab and the Help menu (#help). */

import type { Locator, Page } from '@playwright/test';
import { expect, menu, openLayout, overCanvas, test } from './fixtures.ts';

const docsArea = (page: Page) => page.locator('[data-area]').filter({ has: page.getByRole('toolbar', { name: 'Docs header' }) });

async function openDocs(page: Page) {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Docs', exact: true }).click();
	await expect(docsArea(page).getByRole('heading', { name: 'JIG — Design Documents', level: 1 })).toBeVisible();
}

test('pages are read from the contents and their links followed in place, with Back and Forward', async ({ page, request }) => {
	await openDocs(page);
	const area = docsArea(page);
	const contents = area.getByRole('tree', { name: 'Contents' });
	await scrolledTo(page, contents, 'The window');
	await contents.getByRole('treeitem', { name: 'The window' }).click();
	await expect(area.getByRole('heading', { name: 'The window', level: 1 })).toBeVisible();
	await expect(contents.getByRole('treeitem', { name: 'The window' })).toHaveAttribute('aria-current', 'location');

	// A group folds by its heading, kept as the area's, and its page shown marks it while folded;
	// Enter on a page shows it, as a click does.
	const group = contents.getByRole('treeitem', { name: 'Editors' });
	await group.click();
	await expect(group).toHaveAttribute('aria-expanded', 'false');
	await expect(contents.getByRole('treeitem', { name: 'The window' })).toHaveCount(0);
	await expect(group).toHaveAttribute('aria-current', 'location');
	await group.press('Enter');
	await expect(group).toHaveAttribute('aria-expanded', 'true');
	await scrolledTo(page, contents, 'Dashboard');
	await contents.getByRole('treeitem', { name: 'Dashboard', exact: true }).press('Enter');
	await expect(area.getByRole('heading', { name: 'Dashboard', level: 1 })).toBeVisible();
	await scrolledTo(page, contents, 'The window');
	await contents.getByRole('treeitem', { name: 'The window' }).click();
	await expect(area.getByRole('heading', { name: 'The window', level: 1 })).toBeVisible();

	// A split page's pages are under its overview in the contents.
	await contents.getByRole('treeitem', { name: 'Forms and tooltips' }).click();
	await expect(area.getByRole('heading', { name: 'Forms and tooltips', level: 1 })).toBeVisible();

	// Every heading has the anchor the engine and the docs site give it.
	const anchors = (await (await request.get('/api/docs/page?path=docs/editors/window/forms.md')).json()).headings.map((h: { anchor: string }) => h.anchor);
	const drawn = await area.locator('.dp-page [data-anchor]').evaluateAll((els) => els.map((el) => (el as HTMLElement).dataset.anchor));
	expect(drawn).toEqual(anchors);

	// The sidebar's headings go to theirs, and mark the one being read.
	const headings = area.getByRole('tree', { name: 'On This Page' });
	await headings.getByRole('treeitem', { name: 'Tooltips', exact: true }).click();
	await expect(area.locator('[data-anchor="tooltips"]')).toBeInViewport();
	await expect(headings.locator('.is-at')).toHaveText('Tooltips');

	// A link to another page is followed here, to its heading.
	await area.locator('.dp-page a[data-follow^="docs/editors/preferences/layout.md"]').first().click();
	await expect(area.getByRole('heading', { name: 'Layout, links and search', level: 1 })).toBeVisible();

	await page.mouse.move(...(await centre(area)));
	await page.keyboard.press('Alt+ArrowLeft');
	await expect(area.getByRole('heading', { name: 'Forms and tooltips', level: 1 })).toBeVisible();
	await page.keyboard.press('Alt+ArrowRight');
	await expect(area.getByRole('heading', { name: 'Layout, links and search', level: 1 })).toBeVisible();
});

test('an overview folds with its pages, and the browser names them after it', async ({ page }) => {
	await openDocs(page);
	const area = docsArea(page);
	const contents = area.getByRole('tree', { name: 'Contents' });
	await scrolledTo(page, contents, 'The window');
	const overview = contents.getByRole('treeitem', { name: 'The window', exact: true });
	await overview.click();
	await expect(area.getByRole('heading', { name: 'The window', level: 1 })).toBeVisible();
	await expect(overview).toHaveAttribute('aria-expanded', 'true');
	await expect(contents.getByRole('treeitem', { name: 'Forms and tooltips' })).toBeVisible();
	await contents.getByRole('treeitem', { name: 'Forms and tooltips' }).click();
	await expect(area.getByRole('heading', { name: 'Forms and tooltips', level: 1 })).toBeVisible();

	// Folded, its pages are hidden and the overview is marked for the page shown under it.
	await overview.focus();
	await overview.press('ArrowLeft');
	await expect(overview).toHaveAttribute('aria-expanded', 'false');
	await expect(contents.getByRole('treeitem', { name: 'Forms and tooltips' })).toHaveCount(0);
	await expect(overview).toHaveAttribute('aria-current', 'location');
	await overview.press('ArrowRight');
	await expect(overview).toHaveAttribute('aria-expanded', 'true');
	await expect(contents.getByRole('treeitem', { name: 'Forms and tooltips' })).toBeVisible();

	// The data-block browser names a page after its overview: "The window › Forms and tooltips".
	await area.getByRole('button', { name: 'Browse Docs' }).click();
	const browser = page.getByRole('menu', { name: 'Docs' });
	await browser.getByRole('menuitem', { name: /^The window › Forms and tooltips/ }).first().click();
	await expect(area.getByRole('heading', { name: 'Forms and tooltips', level: 1 })).toBeVisible();
});

/** The contents scrolled until a page's row is drawn: it's a long list, drawn only where it's in
 * view. */
async function scrolledTo(page: Page, contents: Locator, name: string) {
	const row = contents.getByRole('treeitem', { name, exact: true });
	await contents.hover();
	for (const dy of [400, -400]) for (let i = 0; i < 60 && !(await row.count()); i++) await page.mouse.wheel(0, dy);
	await expect(row).toBeVisible();
}

async function centre(area: ReturnType<typeof docsArea>): Promise<[number, number]> {
	const box = (await area.boundingBox())!;
	return [box.x + box.width / 2, box.y + box.height / 2];
}

test('Show opens a page at its heading in the Docs editor', async ({ page }) => {
	const socket = page.waitForEvent('websocket', (ws) => ws.url().includes('/api/events'));
	await openLayout(page);
	const client = new URL((await socket).url()).searchParams.get('client') ?? '';
	const status = await page.evaluate(
		async (client) =>
			(await fetch('/api/show', { method: 'POST', headers: { 'content-type': 'application/json', 'x-jig-client': client }, body: JSON.stringify({ what: 'doc:editors/window/forms#tooltips' }) })).status,
		client
	);
	expect(status).toBe(200);
	const area = docsArea(page);
	await expect(area.getByRole('heading', { name: 'Forms and tooltips', level: 1 })).toBeAttached();
	await expect(area.locator('[data-anchor="tooltips"]')).toBeInViewport();
});

test("The header's search lists sections in place of the page, and the palette finds pages", async ({ page }) => {
	await openDocs(page);
	const area = docsArea(page);
	const search = area.getByRole('searchbox', { name: 'Search the docs' });
	await search.fill('linked workflows');
	// By words, best first: the heading's own section, each with a few of its words.
	const found = area.getByRole('group', { name: 'Sections found' }).getByRole('button');
	await expect(found.first()).toContainText('Groups›Linked workflows');
	await found.first().click();
	await expect(search).toHaveValue('');
	await expect(area.getByRole('heading', { name: 'Groups', level: 1 })).toBeVisible();
	await expect(area.locator('[data-anchor="linked-workflows"]')).toBeInViewport();

	// The command palette finds pages, narrowed to them with doc:, and shows one here.
	await page.mouse.move(...(await centre(area)));
	await page.keyboard.press('F3');
	const palette = page.getByRole('dialog', { name: 'Command Palette' });
	await palette.getByRole('combobox', { name: 'Search', exact: true }).fill('doc: the window');
	await palette.getByRole('option', { name: /^The window/ }).first().click();
	await expect(area.getByRole('heading', { name: 'The window', level: 1 })).toBeVisible();
});

test("Every sidebar's Docs tab shows its editor's document, and Help shows the hovered one's", async ({ page }) => {
	await openLayout(page);
	await overCanvas(page);
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' }).first();
	if (!(await sidebar.isVisible())) await page.keyboard.press('n');
	await sidebar.getByRole('tab', { name: 'Docs' }).click();
	await expect(sidebar.getByRole('heading', { name: 'Node Editor', level: 1 })).toBeVisible();
	await sidebar.getByRole('button', { name: 'Open in Docs Editor' }).click();
	await expect(docsArea(page).getByRole('heading', { name: 'Node Editor', level: 1 })).toBeVisible();

	// Help › Docs for This Editor: the Info editor's, last under the pointer.
	const info = page.locator('[data-area]').filter({ has: page.getByRole('toolbar', { name: 'Info header' }) });
	await info.hover();
	await menu(page, 'Help', 'Docs for This Editor');
	await expect(docsArea(page).getByRole('heading', { name: 'Info', level: 1 })).toBeVisible();
	await menu(page, 'Help', 'Docs');
	await expect(docsArea(page).getByRole('heading', { name: 'JIG — Design Documents', level: 1 })).toBeVisible();
});
