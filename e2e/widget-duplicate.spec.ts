/* Duplicate and Overflow (docs/editors/layout-editor/the-editor.md, #layout): a component
   copied with what's inside it, right after it, by its right-click and Shift+D, one undo step; and
   what's too big for a component's box scrolled or cut off, in a widget and on a page (df22). */

import type { Page } from '@playwright/test';
import { expect, openLayout, test } from './fixtures.ts';

const s = (value: unknown) => ({ kind: 'static', value });

async function showLayout(page: Page, name: string): Promise<void> {
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name }).click();
}

test('duplicates a component with what is inside it, by its menu and Shift+D (df22)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: {
			name: 'Copies',
			components: [
				{ id: 'k', type: 'card', props: { title: s('Card') } },
				{ id: 't', type: 'text', parent: 'k', props: { text: s('Inside') } },
				{ id: 'z', type: 'text', props: { text: s('Last') } }
			]
		}
	});
	await showLayout(page, 'Copies');
	const canvas = page.locator('.wv').first();
	const tree = page.getByRole('tree', { name: 'Components' });

	await tree.getByRole('treeitem', { name: /Card/ }).click({ button: 'right' });
	await page.getByRole('menuitem', { name: /^Duplicate/ }).click();
	await expect(canvas.getByText('Inside', { exact: true })).toHaveCount(2);
	// Right after the original, before what followed it.
	const texts = await canvas.locator('.wn-text').allTextContents();
	expect(texts).toEqual(['Inside', 'Inside', 'Last']);

	// Shift+D over the canvas, on the copy now selected; then one undo takes it back.
	await canvas.hover({ position: { x: 5, y: 5 } });
	await page.keyboard.press('Shift+D');
	await expect(canvas.getByText('Inside', { exact: true })).toHaveCount(3);
	const edit = page.getByRole('toolbar', { name: 'Top bar' }).getByRole('button', { name: 'Edit', exact: true });
	await edit.click();
	await page.getByRole('menuitem', { name: /^Undo Duplicate Card\b/ }).click();
	await expect(canvas.getByText('Inside', { exact: true })).toHaveCount(2);
});

const LONG = Array.from({ length: 40 }, (_, i) => `Line ${i + 1}`).join('\n\n');

test('scrolls or cuts off what is too big for its box, in a widget and on a page (df22)', async ({ page }) => {
	const md = (id: string, overflow: string, box?: object) => ({
		id, type: 'markdown', ...(box ? { box } : {}),
		props: { text: s(LONG), height: s('fixed'), fixed_height: s(120), overflow: s(overflow) }
	});
	await page.request.post('/api/layouts', { data: { name: 'Long', components: [md('a', 'scroll'), md('b', 'hidden'), md('c', 'visible')] } });
	await showLayout(page, 'Long');
	const at = (id: string) => page.locator(`[data-wc="${id}"]`);
	await expect(at('a')).toHaveCSS('overflow-y', 'auto');
	await expect(at('b')).toHaveCSS('overflow-y', 'hidden');
	await expect(at('c')).toHaveCSS('overflow-y', 'visible');
	const scrolls = await at('a').evaluate((el) => el.scrollHeight > el.clientHeight + 50 && el.clientHeight <= 121);
	expect(scrolls).toBe(true);

	// On a fixed-size page, the box it's placed in holds it.
	await page.request.post('/api/layouts', {
		data: { type: 'page', name: 'Long Page', page: { w: 600, h: 400 }, components: [md('p', 'hidden', { x: 20, y: 20, w: 300, h: 100 })] }
	});
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Long Page' }).click();
	await expect(at('p')).toHaveCSS('overflow-y', 'hidden');
	const held = await at('p').evaluate((el) => el.scrollHeight > el.clientHeight + 50);
	expect(held).toBe(true);
});
