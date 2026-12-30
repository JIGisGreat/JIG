/* The images measurement (F2bq): 500 images kept as resources, as the Resource Manager's tiles
   and as the file dialog's Resources, where a picture is picked. */

import { act } from './timing.mjs';
import { switchArea } from './app.mjs';

export async function images({ page }) {
	await act(page, 'switch area to Resource Manager', () => switchArea(page, 'Node Editor', 'Resource Manager'));
	await page.locator('label[data-tooltip="Thumbnails"]').first().click();
	const list = page.getByRole('listbox', { name: 'Resources' });
	await list.waitFor();
	const slider = page.getByRole('toolbar', { name: 'Resource Manager header' }).first().getByRole('slider', { name: 'Thumbnail size' });
	for (const [i, size] of [[4, 256], [2, 64], [0, 16], [2, 64]]) {
		await act(page, `image tiles at ${size} px (500 images)`, () => slider.fill(String(i)));
	}
	// By the body's scrollbar, the list's scrolling parent: tiles out of view are drawn as they come into it (H187).
	await act(page, 'scroll to the last tile', () => list.evaluate((el) => {
		let s = el.parentElement;
		while (s && !/(auto|scroll)/.test(getComputedStyle(s).overflowY)) s = s.parentElement;
		s.scrollTop = s.scrollHeight;
	}));
	await act(page, 'select a tile', () => list.getByRole('option').filter({ hasText: 'Image 7' }).first().click());
	await act(page, 'arrow key to the next tile', () => page.keyboard.press('ArrowRight'));
	await act(page, 'switch area to Tasks', () => switchArea(page, 'Resource Manager', 'Tasks'));
	await page.getByRole('tab', { name: 'Editor Settings' }).click();
	await page.getByRole('button', { name: 'Choose', exact: true }).click();
	const dialog = page.getByRole('dialog');
	await act(page, "the picture dialog's Resources (500 images)", async () => {
		await dialog.getByText('Resources', { exact: true }).click();
		await dialog.getByRole('option').first().waitFor();
	});
	await act(page, 'arrow key to the next image', async () => {
		await dialog.getByRole('option').first().click();
		await page.keyboard.press('ArrowRight');
	});
	const search = dialog.getByRole('searchbox', { name: 'Search images' });
	await act(page, 'search the images', () => search.fill('Image 7'));
	await act(page, 'clear the search', () => search.fill(''));
	await dialog.getByRole('button', { name: 'Cancel', exact: true }).click();
	await act(page, 'switch area back to Node Editor', () => switchArea(page, 'Tasks', 'Node Editor'));
}
