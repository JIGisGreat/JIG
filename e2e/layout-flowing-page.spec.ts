/* A Page that flows (no page size) with a wide widget on it: the sheet stays in the view, the
   canvas not scrolled sideways (E98). */

import { expect, openLayout, test } from './fixtures.ts';

test('a flowing page with a wide widget on it is drawn in view, not off to the side (E98)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	const made = await page.request.post('/api/layouts', {
		data: {
			type: 'widget', name: 'Wide Login',
			components: [
				{ id: 'col', type: 'stack', props: {} },
				// Unbreakable and big: as wide as one line gets.
				{ id: 'big', type: 'text', parent: 'col', props: { text: s('LOGIN'.repeat(40)), size: s('5xl'), weight: s('bold'), letter_spacing: s('widest'), align: s('center') } },
				{ id: 'email', type: 'textfield', parent: 'col', props: { label: s('Email') } },
				{ id: 'pw', type: 'password', parent: 'col', props: {} }
			]
		}
	});
	const { id } = (await made.json()) as { id: string };
	await page.request.post('/api/layouts', {
		data: { type: 'page', name: 'Flowing Page', components: [{ id: 'w', type: 'widget', props: {}, widget: `layout:${id}` }] }
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: /Flowing Page/ }).click();
	const sheet = page.locator('.fs-sheet');
	await expect(sheet).toBeVisible();
	await expect(page.locator('.fs-stage')).toBeVisible();
	const where = await page.evaluate(() => {
		const view = document.querySelector('.fs')!.getBoundingClientRect();
		const sheet = document.querySelector('.fs-sheet')!.getBoundingClientRect();
		const scrolled = [...document.querySelectorAll('*')].filter((e) => e.scrollLeft !== 0).length;
		return { inside: sheet.left >= view.left - 1 && sheet.right <= view.right + 1, scrolled };
	});
	expect(where).toEqual({ inside: true, scrolled: 0 });
});
