/* The Resource Manager's kind filter as a layout keeps it
   (docs/editors/resource-manager.md). */

import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, openLayout, putLayout, test } from './fixtures.ts';

test('a filter saved as the kinds it hid keeps to what it showed, and showing a font ticks Fonts', async ({ page, request }) => {
	const ttf = readFileSync(join(process.cwd(), 'node_modules', 'pdfjs-dist', 'standard_fonts', 'LiberationSans-Regular.ttf'));
	const font = await (await request.post('/api/fonts/upload?name=LiberationSans-Regular.ttf', { data: ttf })).json();
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Resource Manager', exact: true }).click();

	// The area as a layout saved before: the Workflows workspace's filter as it shipped.
	type Tree = { kind: string; type?: string; a?: Tree; b?: Tree; spaces?: { assets?: Record<string, unknown> } };
	const saved = async () => (await request.get('/api/layout')).json();
	const assets = async (): Promise<Record<string, unknown> | undefined> => {
		const layout = await saved();
		const stack: Tree[] = (layout.workspaces ?? []).map((w: { root: Tree }) => w.root);
		while (stack.length) {
			const t = stack.pop()!;
			if (t.kind === 'area' && t.type === 'assets') return t.spaces?.assets;
			if (t.kind === 'split') stack.push(t.a!, t.b!);
		}
	};
	await expect.poll(async () => !!(await assets())).toBe(true);
	const layout = await saved();
	const stack: Tree[] = layout.workspaces.map((w: { root: Tree }) => w.root);
	while (stack.length) {
		const t = stack.pop()!;
		if (t.kind === 'area' && t.type === 'assets') t.spaces!.assets!.kinds_hidden = ['agent', 'skill', 'prompt', 'dashboard', 'layout'];
		if (t.kind === 'split') stack.push(t.a!, t.b!);
	}
	await putLayout(page, request, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).click();

	const header = page.getByRole('toolbar', { name: 'Resource Manager header' });
	await expect(header.getByRole('button', { name: 'Filter: Workflows, Behaviours' })).toBeVisible();
	await expect.poll(async () => (await assets())?.kinds_shown).toEqual(['workflow', 'behaviour']);
	expect(await assets()).not.toHaveProperty('kinds_hidden');

	// Shown from the command palette, a font's kind is ticked so it can be seen.
	await header.hover();
	await page.keyboard.press('Control+k');
	const palette = page.getByRole('dialog', { name: 'Command Palette' });
	await palette.getByRole('combobox', { name: 'Search', exact: true }).fill('font: liberation');
	await palette.getByRole('option', { name: 'Liberation Sans', exact: true }).click();
	await expect(page.locator(`.rm-main [data-key="${font.key}"]`)).toHaveAttribute('aria-selected', 'true');
	await expect(header.getByRole('button', { name: 'Filter: 3 Kinds' })).toBeVisible();

	// With every kind off, the empty list says so and puts them back.
	await header.getByRole('button', { name: 'Filter: 3 Kinds' }).click();
	// Narrowed, the first click ticks every kind and the second unticks them all.
	const all = page.locator('label').filter({ has: page.getByRole('checkbox', { name: 'All Kinds' }) });
	await all.click();
	await all.click();
	await page.keyboard.press('Escape');
	const main = page.locator('.rm-main');
	await expect(main).toContainText('No kinds are shown');
	await main.getByRole('button', { name: 'Reset Filters' }).click();
	await expect(main).not.toContainText('No kinds are shown');
});
