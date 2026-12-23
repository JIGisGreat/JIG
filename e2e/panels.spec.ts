/* Panels on nodes (docs/graph/nodes/menus-and-panels.md#panels): OpenPBR Surface's inputs folded in
   panels, as Blender folds Principled BSDF's, each opened from its header, its weight in the
   header, and a link into a folded one meeting at the header. */

import { addNode, expect, openLayout, overCanvas, test, undoable } from './fixtures.ts';

test('a node’s panels start folded, open from their header and keep their links (H107, H128)', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'OpenPBR Surface');
	await undoable(page, 'Add Node');
	const node = page.locator('.svelte-flow__node').filter({ hasText: 'OpenPBR Surface' });
	const coat = node.getByRole('button', { name: 'Coat', exact: true });
	await expect(coat).toHaveAttribute('aria-expanded', 'false');
	// Outside any panel, Base's inputs; in a folded one, none drawn.
	await expect(node.locator('[data-handleid="in:base_metalness"]')).toHaveCount(1);
	await expect(node.locator('[data-handleid="in:coat_roughness"]')).toHaveCount(0);
	// The weight is the toggle, in the header, its socket there too.
	await expect(coat.locator('[data-handleid="in:coat_weight"]')).toHaveCount(1);

	await coat.click({ position: { x: 14, y: 8 } }); // its arrow
	await expect(coat).toHaveAttribute('aria-expanded', 'true');
	await expect(node.locator('[data-handleid="in:coat_roughness"]')).toHaveCount(1);
	await undoable(page, 'Toggle Node Panel');
	// Its weight is 0: its rows are greyed, as Blender's, but still linked below (H128).
	const roughness = node.locator('.gn-row').filter({ has: page.locator('[data-handleid="in:coat_roughness"]') });
	await expect(roughness).toHaveClass(/gn-row--off/);
	await expect(node.locator('.gn-row').filter({ has: page.locator('[data-handleid="in:base_metalness"]') })).not.toHaveClass(/gn-row--off/);

	// Linked, then folded: the link stays, its socket on the header.
	const edges = page.locator('.svelte-flow__edge');
	const before = await edges.count();
	await overCanvas(page, 60, 300);
	// Picked by name: the search lists Hue/Saturation/Value first.
	await page.keyboard.press('Shift+A');
	await page.keyboard.type('Value');
	await page.getByRole('menuitem', { name: /^Value\b/ }).first().click();
	await undoable(page, 'Add Node');
	const from = await page.locator('.svelte-flow__node').last().locator('.svelte-flow__handle.source').first().boundingBox();
	const to = await node.locator('[data-handleid="in:coat_ior"]').boundingBox();
	if (!from || !to) throw new Error('no sockets');
	await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
	await page.mouse.down();
	await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 10 });
	await page.mouse.up();
	await expect(edges).toHaveCount(before + 1);

	// In the Node tab its widget is greyed once, for the link, not again for the panel (H128).
	await node.getByText('OpenPBR Surface', { exact: true }).click();
	await overCanvas(page);
	await page.keyboard.press('n');
	const sidebar = page.getByRole('complementary', { name: 'Sidebar' });
	await sidebar.getByRole('tab', { name: 'Node' }).click();
	const ior = sidebar.getByRole('button', { name: /^Coat Index of Refraction: linked from/ });
	await expect(ior).toBeVisible();
	const shown = await ior.locator('xpath=..').locator('.nv-linked').evaluate((el) => {
		let o = 1;
		for (let e: Element | null = el; e; e = e.parentElement) o *= Number(getComputedStyle(e).opacity);
		return o;
	});
	expect(shown).toBeCloseTo(0.5, 2);
	await page.keyboard.press('n');

	// Dragged off its socket in the greyed panel, the link comes off; the node isn't widened (H128).
	const width = (await node.boundingBox())!.width;
	const at = (await node.locator('[data-handleid="in:coat_ior"]').boundingBox())!;
	await page.mouse.move(at.x + at.width / 2, at.y + at.height / 2);
	await page.mouse.down();
	await page.mouse.move(at.x - 150, at.y + 120, { steps: 10 });
	await page.mouse.up();
	await expect(edges).toHaveCount(before);
	expect((await node.boundingBox())!.width).toBeCloseTo(width, 0);
	const again = (await page.locator('.svelte-flow__node').last().locator('.svelte-flow__handle.source').first().boundingBox())!;
	const back = (await node.locator('[data-handleid="in:coat_ior"]').boundingBox())!;
	await page.mouse.move(again.x + again.width / 2, again.y + again.height / 2);
	await page.mouse.down();
	await page.mouse.move(back.x + back.width / 2, back.y + back.height / 2, { steps: 10 });
	await page.mouse.up();
	await expect(edges).toHaveCount(before + 1);
	await coat.dispatchEvent('click'); // the new link is drawn over its arrow
	await expect(coat).toHaveAttribute('aria-expanded', 'false');
	await expect(coat.locator('[data-handleid="in:coat_ior"]')).toHaveCount(1);
	await expect(edges).toHaveCount(before + 1);
});

test('JIG’s own large nodes fold their less used inputs, links kept through a fold (E121)', async ({ page, request }) => {
	await openLayout(page);
	await addNode(page, 'Save Media');
	await undoable(page, 'Add Node');
	const node = page.locator('.svelte-flow__node').filter({ hasText: 'Save Media' });
	const encoding = node.getByRole('button', { name: 'Encoding', exact: true });
	const advanced = node.getByRole('button', { name: 'Advanced', exact: true });
	await expect(encoding).toHaveAttribute('aria-expanded', 'false');
	await expect(advanced).toHaveAttribute('aria-expanded', 'false');
	// The everyday inputs outside; the folded ones not drawn.
	await expect(node.locator('[data-handleid="in:container"]')).toHaveCount(1);
	await expect(node.locator('[data-handleid="in:quality"]')).toHaveCount(0);
	await expect(node.locator('[data-handleid="in:timeout"]')).toHaveCount(0);

	await encoding.click({ position: { x: 14, y: 8 } });
	await expect(encoding).toHaveAttribute('aria-expanded', 'true');
	await expect(node.locator('[data-handleid="in:quality"]')).toHaveCount(1);
	await undoable(page, 'Toggle Node Panel');
	await advanced.click({ position: { x: 14, y: 8 } });
	await expect(node.locator('[data-handleid="in:timeout"]')).toHaveCount(1);

	// A Value linked into Advanced's Timeout, then Advanced folded: the link stays, on its header.
	const edges = page.locator('.svelte-flow__edge');
	const before = await edges.count();
	await overCanvas(page, 60, 300);
	await page.keyboard.press('Shift+A');
	await page.keyboard.type('Value');
	await page.getByRole('menuitem', { name: /^Value\b/ }).first().click();
	await undoable(page, 'Add Node');
	const from = await page.locator('.svelte-flow__node').last().locator('.svelte-flow__handle.source').first().boundingBox();
	const to = await node.locator('[data-handleid="in:timeout"]').boundingBox();
	if (!from || !to) throw new Error('no sockets');
	await page.mouse.move(from.x + from.width / 2, from.y + from.height / 2);
	await page.mouse.down();
	await page.mouse.move(to.x + to.width / 2, to.y + to.height / 2, { steps: 10 });
	await page.mouse.up();
	await expect(edges).toHaveCount(before + 1);
	await advanced.dispatchEvent('click');
	await expect(advanced).toHaveAttribute('aria-expanded', 'false');
	await expect(advanced.locator('[data-handleid="in:timeout"]')).toHaveCount(1);
	await expect(edges).toHaveCount(before + 1);

	// Saved, the link is to the socket by its id, as before panels.
	await page.keyboard.press('Control+s');
	await expect
		.poll(async () => {
			const list = await (await request.get('/api/workflows')).json();
			for (const w of list) {
				const doc = await (await request.get(`/api/workflows/${w.id}`)).json();
				for (const g of Object.values(doc.groups ?? {}) as { links: { to: [string, string] }[] }[]) {
					if (g.links.some((l) => l.to[1] === 'timeout')) return true;
				}
			}
			return false;
		})
		.toBe(true);

	// Run Command's Sudo is its panel's toggle, in the header.
	await addNode(page, 'Run Command');
	await undoable(page, 'Add Node');
	const command = page.locator('.svelte-flow__node').filter({ hasText: 'Run Command' });
	const sudo = command.getByRole('button', { name: 'Sudo', exact: true });
	await expect(sudo.locator('[data-handleid="in:sudo"]')).toHaveCount(1);
	await expect(command.locator('[data-handleid="in:password_variable"]')).toHaveCount(0);

	// Agent's Options list is in its Advanced panel: its Add Option shown only while it's open.
	await addNode(page, 'Agent');
	await undoable(page, 'Add Node');
	const agent = page.locator('.svelte-flow__node').filter({ hasText: 'Agent' }).last();
	const more = agent.getByRole('button', { name: 'Advanced', exact: true });
	const add = agent.getByRole('button', { name: 'Add Option' });
	await expect(more).toHaveAttribute('aria-expanded', 'false');
	await expect(add).toHaveCount(0);
	await expect(agent.locator('[data-handleid="in:thinking"]')).toHaveCount(1); // outside the panels
	await more.click({ position: { x: 14, y: 8 } });
	await expect(add).toBeVisible();
	await expect(agent.locator('[data-handleid="in:max_steps"]')).toHaveCount(1);
	await more.click({ position: { x: 14, y: 8 } });
	await expect(add).toHaveCount(0);
});
