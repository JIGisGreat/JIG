/* Seeing PDFs from the File Browser (docs/editors/file-browser/previews.md#pdfs): the first page as
   a thumbnail and in the sidebar, and opened in a Document Viewer
   (docs/editors/document-viewer.md), its text found and selectable, and its Full Screen; its
   links within it followed, none out of it (Q-30f). */

import { expect, openLayout, test } from './fixtures.ts';
import { makePdf } from './pdf-file.ts';

const PAGES = Array.from({ length: 30 }, (_, i) => [`Page ${i + 1} of the report`, i === 21 ? 'The quick brown fox' : 'Nothing to see']);

test('a PDF opens in a Document Viewer, its pages scrolled, zoomed and searched, and Full Screen (9793, F35a)', async ({ page }) => {
	await page.request.put('/api/files/raw?path=report.pdf', { data: makePdf(PAGES) });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();

	// The sidebar shows its first page, drawn by the engine, and how many it has.
	await page.getByRole('option', { name: /report\.pdf/ }).click();
	const sidebar = page.locator('.fs');
	if (!(await sidebar.isVisible())) await page.getByRole('toolbar', { name: 'File Browser header' }).getByRole('button', { name: 'Sidebar' }).click();
	await expect(sidebar.getByText('Pages', { exact: true })).toBeVisible();
	await expect(sidebar.getByText('30', { exact: true })).toBeVisible();
	await expect(sidebar.locator('img')).toHaveJSProperty('complete', true);
	expect(await sidebar.locator('img').evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(300);

	// Double-click opens it in a Document Viewer, in place of the File Browser (Open Editors'
	// Swap Area), its text in a layer that can be selected.
	await page.getByRole('option', { name: /report\.pdf/ }).dblclick();
	const viewer = page.getByRole('toolbar', { name: 'Document Viewer header' });
	const pages = page.getByRole('document', { name: 'report.pdf' });
	await expect(pages.getByText('Page 1 of the report')).toBeAttached();
	await expect(viewer.getByText('of 30')).toBeVisible();
	await expect(page.getByRole('dialog')).toHaveCount(0);
	// Only the pages near the view are drawn.
	expect(await pages.locator('[data-page]').count()).toBeLessThan(10);

	// Finding words moves to the page they're on and marks them.
	await pages.hover();
	await page.keyboard.press('Control+f');
	await page.keyboard.type('quick BROWN');
	await expect(viewer.getByText('1 of 1')).toBeVisible();
	await expect(pages.locator('mark.pp-hit--current')).toHaveText('quick brown');
	await expect(pages.locator('mark.pp-hit--current')).toBeInViewport();
	await expect(viewer.getByRole('slider', { name: 'Page' })).toHaveAttribute('aria-valuenow', '22');
	// Enter in the field goes to the next found, 'Page 2' after 'Page 1' when there are more.
	await page.keyboard.press('Control+a');
	await page.keyboard.type('of the report');
	await expect(viewer.getByText(/^\d+ of 30$/)).toBeVisible();
	const first = await viewer.getByText(/^\d+ of 30$/).textContent();
	await page.keyboard.press('Enter');
	await expect(viewer.getByText(/^\d+ of 30$/)).not.toHaveText(first!);
	await page.keyboard.press('Control+a');
	await page.keyboard.type('quick BROWN');
	await expect(viewer.getByText('1 of 1')).toBeVisible();

	// Zoom in.
	const before = (await pages.locator('[data-page="22"]').boundingBox())!.width;
	await viewer.getByRole('button', { name: 'Zoom In' }).click();
	await expect.poll(async () => (await pages.locator('[data-page="22"]').boundingBox())?.width ?? 0).toBeGreaterThan(before);

	// Full Screen shows it over the window at the page being read.
	await viewer.getByRole('button', { name: /^Full Screen/ }).click();
	const full = page.getByRole('dialog', { name: 'report.pdf' });
	await expect(full.getByRole('slider', { name: 'Page' })).toHaveAttribute('aria-valuenow', '22');
	await expect(full.locator('[data-page="22"]')).toBeInViewport();

	// Escape closes the zoom menu first, then leaves a field, then Full Screen.
	await full.getByRole('button', { name: /^\d+\s?%$/ }).click();
	const menu = page.getByRole('menu');
	await expect(menu).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(menu).toBeHidden();
	await expect(full).toBeVisible();
	await page.keyboard.press('Control+f');
	await page.keyboard.press('Escape');
	await expect(full).toBeVisible();
	// The page read there is where the area goes on.
	await full.getByRole('document').focus();
	await page.keyboard.press('End');
	await expect(full.getByRole('slider', { name: 'Page' })).toHaveAttribute('aria-valuenow', '30');
	await page.keyboard.press('Escape');
	await expect(full).toBeHidden();
	await expect(viewer.getByRole('slider', { name: 'Page' })).toHaveAttribute('aria-valuenow', '30');
});

test('a PDF’s link to another of its pages goes there; a link to the web isn’t followed (Q-30f)', async ({ page }) => {
	const links = [{ on: 1, to: 12 }, { on: 2, url: 'https://example.com/' }];
	await page.request.put('/api/files/raw?path=linked.pdf', { data: makePdf(PAGES, [], links) });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'File Browser', exact: true }).click();
	await page.getByRole('option', { name: /linked\.pdf/ }).dblclick();
	const viewer = page.getByRole('toolbar', { name: 'Document Viewer header' });
	const pages = page.getByRole('document', { name: 'linked.pdf' });
	await expect(pages.getByText('Page 1 of the report')).toBeAttached();
	// The web's link isn't drawn, so nothing opens it.
	await expect(pages.locator('[data-page="2"] .pp-link')).toHaveCount(0);
	// Drawn again at another zoom, the link is still there (its places are kept per page).
	await viewer.getByRole('button', { name: 'Zoom In' }).click();
	await expect(pages.getByRole('link', { name: 'Go to page 12' })).toHaveCount(1);
	await pages.getByRole('link', { name: 'Go to page 12' }).click();
	await expect(viewer.getByRole('slider', { name: 'Page' })).toHaveAttribute('aria-valuenow', '12');
});
