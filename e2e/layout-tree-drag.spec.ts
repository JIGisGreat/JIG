/* The Layout Editor's component tree: dragging one of several selected components moves them all,
   in the list's order, as one undo step (docs/editors/layout-editor/the-editor.md) (E142). */

import { expect, openLayout, test } from './fixtures.ts';

const text = (id: string, words: string) => ({ id, type: 'text', parent: null, props: { text: { kind: 'static', value: words } }, on: {} });

test('dragging one of several selected components moves them all, and one Undo puts them back (E142)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: { name: 'Drag Many', components: [text('a', 'One'), { id: 'box', type: 'card', parent: null, props: {}, on: {} }, text('b', 'Two'), text('c', 'Three'), text('d', 'Four')] }
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Drag Many' }).click();
	const tree = page.getByRole('tree', { name: 'Components' });
	const row = (id: string) => tree.locator(`[data-component="${id}"]`);
	const levels = async () => tree.getByRole('treeitem').evaluateAll((els) => els.map((e) => `${e.getAttribute('data-component')}:${e.getAttribute('aria-level')}`));
	await expect(row('d')).toBeVisible();

	await row('a').click();
	await row('b').click({ modifiers: ['Control'] });
	await row('d').click({ modifiers: ['Control'] });
	// Dragged from the middle one, and dropped on the card's middle.
	await row('b').dragTo(row('box'));
	await expect.poll(levels).toEqual(['box:1', 'a:2', 'b:2', 'd:2', 'c:1']);
	for (const id of ['a', 'b', 'd']) await expect(row(id)).toHaveAttribute('aria-selected', 'true');
	await expect(row('c')).toHaveAttribute('aria-selected', 'false');
	if (process.env.JIG_SHOTS) await page.screenshot({ path: `${process.env.JIG_SHOTS}/tree-dragged-together.png` });

	await page.locator('.wv').first().hover();
	await page.keyboard.press('Control+z');
	await expect.poll(levels).toEqual(['a:1', 'box:1', 'b:1', 'c:1', 'd:1']);
});

test('a drop onto one of the dragged is refused (E142)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: { name: 'Drag Self', components: [{ id: 'box', type: 'card', parent: null, props: {}, on: {} }, text('a', 'One'), text('b', 'Two')] }
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Drag Self' }).click();
	const tree = page.getByRole('tree', { name: 'Components' });
	const row = (id: string) => tree.locator(`[data-component="${id}"]`);
	await row('box').click();
	await row('a').click({ modifiers: ['Control'] });
	await row('a').dragTo(row('box'));
	await expect.poll(async () => tree.getByRole('treeitem').evaluateAll((els) => els.map((e) => e.getAttribute('aria-level')))).toEqual(['1', '1', '1']);
});

test('a drop inside a folded container opens it, so what was dropped is shown and selected (E142)', async ({ page }) => {
	await page.request.post('/api/layouts', {
		data: { name: 'Drag Folded', components: [{ id: 'box', type: 'card', parent: null, props: {}, on: {} }, text('in', 'Inside'), text('a', 'One')].map((c) => (c.id === 'in' ? { ...c, parent: 'box' } : c)) }
	});
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Drag Folded' }).click();
	const tree = page.getByRole('tree', { name: 'Components' });
	const row = (id: string) => tree.locator(`[data-component="${id}"]`);
	await expect(row('in')).toBeVisible();
	await row('box').locator('.ta-button').click();
	await expect(row('box')).toHaveAttribute('aria-expanded', 'false');
	await expect(row('in')).toHaveCount(0);
	await row('a').click();
	await row('a').dragTo(row('box'));
	await expect(row('box')).toHaveAttribute('aria-expanded', 'true');
	await expect(row('a')).toBeVisible();
	await expect(row('a')).toHaveAttribute('aria-selected', 'true');
});
