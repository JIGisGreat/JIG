/* Moving, linking and sizing on the node editor's canvas (docs/editors/node-editor/README.md):
   link-drag search, G, Shift+D, paste at the pointer, reroutes, widening a node, the minimap,
   the colour swatch, and Noodle Curving. */

import type { Page } from '@playwright/test';
import { addNode, expect, menu, openLayout, overCanvas, test, undoable } from './fixtures.ts';

const handle = (node: string, id: string) => `[data-nodeid="${node}"][data-handleid="${id}"]`;
const node = (page: Page, id: string) => page.locator(`.svelte-flow__node[data-id="${id}"]`);

async function centre(page: Page, selector: string) {
	const b = (await page.locator(selector).first().boundingBox())!;
	return { x: b.x + b.width / 2, y: b.y + b.height / 2 };
}

/** An empty place on the canvas: below the middle of the graph. */
async function empty(page: Page) {
	const pane = (await page.locator('.svelte-flow__pane').first().boundingBox())!;
	return { x: pane.x + pane.width / 2, y: pane.y + pane.height - 60 };
}

test('a link let go in empty space searches for a node and links it (299a)', async ({ page }) => {
	await openLayout(page);
	const edges = page.locator('.svelte-flow__edge');
	await expect(edges).toHaveCount(6);
	const from = await centre(page, handle('case', 'out:string'));
	const to = await empty(page);
	await page.mouse.move(from.x, from.y);
	await page.mouse.down();
	await page.mouse.move(to.x, to.y, { steps: 10 });
	await page.mouse.up();

	const menu = page.locator('.pm').last();
	await expect(menu).toContainText('Link');
	await page.keyboard.type('Format String');
	await expect(menu.getByText('Format String ▸', { exact: false }).first()).toBeVisible();
	await page.keyboard.press('Enter');

	await expect(edges).toHaveCount(7);
	await expect(page.locator('.svelte-flow__edge-interaction[aria-label="Link from Change Case to Format String"]')).toHaveCount(1);
	// The linked socket is where the link was let go.
	const added = (await page.locator('.svelte-flow__node').filter({ hasText: 'Format String' }).getAttribute('data-id'))!;
	const sock = (await page.locator(`.svelte-flow__handle.target[data-nodeid="${added}"]`).evaluateAll((els) =>
		els.map((e) => { const r = e.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; })
	)).find((p) => Math.abs(p.x - to.x) < 4 && Math.abs(p.y - to.y) < 4);
	expect(sock).toBeTruthy();
});

test('Esc on the search adds nothing, and a link picked up off an input is still removed', async ({ page }) => {
	await openLayout(page);
	const edges = page.locator('.svelte-flow__edge');
	await expect(edges).toHaveCount(6);
	const to = await empty(page);
	const count = await page.locator('.svelte-flow__node').count();

	const out = await centre(page, handle('case', 'out:string'));
	await page.mouse.move(out.x, out.y);
	await page.mouse.down();
	await page.mouse.move(to.x, to.y, { steps: 10 });
	await page.mouse.up();
	await expect(page.locator('.pm')).toHaveCount(1);
	await page.keyboard.press('Escape');
	await expect(page.locator('.pm')).toHaveCount(0);
	await expect(page.locator('.svelte-flow__node')).toHaveCount(count);
	await expect(edges).toHaveCount(6);

	const linked = await centre(page, handle('case', 'in:string'));
	await page.mouse.move(linked.x, linked.y);
	await page.mouse.down();
	await page.mouse.move(to.x, to.y, { steps: 10 });
	await page.mouse.up();
	await expect(edges).toHaveCount(5);
	await expect(page.locator('.pm')).toHaveCount(0);
});

test('G moves the selection with the pointer: Esc puts it back, a click keeps it', async ({ page }) => {
	await openLayout(page);
	const box = async () => (await node(page, 'case').boundingBox())!;
	await node(page, 'case').locator('.gn-title, .gn-header').first().click();
	const before = await box();

	await overCanvas(page, 300, 200);
	await page.keyboard.press('g');
	await overCanvas(page, 380, 240);
	await expect.poll(async () => Math.round((await box()).x - before.x)).toBe(80);
	await page.keyboard.press('Escape');
	await expect.poll(async () => Math.round((await box()).x - before.x)).toBe(0);

	await overCanvas(page, 360, 200);
	await page.keyboard.press('g');
	await page.keyboard.press('y'); // only up and down now
	await overCanvas(page, 360, 230);
	await page.waitForTimeout(600); // longer than an edit takes to become a step
	await overCanvas(page, 360, 260);
	await page.mouse.down();
	await page.mouse.up();
	const after = await box();
	expect(Math.round(after.x - before.x)).toBe(0);
	expect(Math.round(after.y - before.y)).toBe(60);
	// The click kept the move without selecting anything else.
	await expect(node(page, 'case')).toHaveClass(/selected/);

	// One undo step, however long the move took.
	await undoable(page, 'Move');
	await overCanvas(page, 360, 260);
	await page.keyboard.press('Control+Z');
	await expect.poll(async () => Math.round((await box()).y - before.y)).toBe(0);
});

test('a moved node’s links follow it as they’re drawn once it’s put down (H188)', async ({ page }) => {
	await openLayout(page);
	// Each piece of a path, its numbers rounded, and the stroke it's drawn with.
	const pieces = (d: string) => d.split('M').filter(Boolean).map((p) => 'M' + p.trim().replace(/-?\d+(\.\d+)?/g, (n) => String(Math.round(Number(n)))));
	const links = () =>
		page.locator('.svelte-flow__edge').evaluateAll((els) =>
			els.filter((e) => e.querySelector('.svelte-flow__edge-interaction')?.getAttribute('aria-label')?.includes('Change Case'))
				.map((e) => { const p = e.querySelector('path')!; return { d: p.getAttribute('d')!, stroke: getComputedStyle(p).stroke }; }));
	const moving = () =>
		page.locator('svg.ml path').evaluateAll((els) => els.map((p) => ({ d: p.getAttribute('d')!, stroke: getComputedStyle(p).stroke })));
	const before = await links();
	expect(before.length).toBeGreaterThan(0);

	await node(page, 'case').locator('.gn-title, .gn-header').first().click();
	await overCanvas(page, 300, 200);
	await page.keyboard.press('g');
	await overCanvas(page, 380, 240);
	// While it moves, its links are drawn over the canvas, and not by Svelte Flow.
	await expect.poll(async () => (await moving()).length).toBeGreaterThan(0);
	await expect.poll(async () => (await links()).length).toBe(0);
	const during = await moving();
	await page.mouse.down();
	await page.mouse.up();
	const after = await links();
	expect(after).toHaveLength(before.length);
	await expect(page.locator('svg.ml')).toHaveCount(0);
	// Where they were drawn as it moved is where they are now, in the same colours.
	expect(during.flatMap((m) => pieces(m.d)).sort()).toEqual(after.flatMap((l) => pieces(l.d)).sort());
	expect(new Set(during.map((m) => m.stroke))).toEqual(new Set(after.map((l) => l.stroke)));
	expect(after.map((l) => l.d)).not.toEqual(before.map((l) => l.d));
});

test('Shift+D grabs the copies, and Ctrl+V pastes centred on the pointer (5a0a)', async ({ page }) => {
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__node');
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(6);
	const count = await nodes.count();
	await node(page, 'case').locator('.gn-title, .gn-header').first().click();
	const before = (await node(page, 'case').boundingBox())!;

	await overCanvas(page, 300, 200);
	await page.keyboard.press('Shift+D');
	await expect(nodes).toHaveCount(count + 1);
	await overCanvas(page, 300, 320);
	await page.mouse.down();
	await page.mouse.up();
	const copy = (await page.locator('.svelte-flow__node.selected').boundingBox())!;
	expect(Math.round(copy.x - before.x)).toBe(0);
	expect(Math.round(copy.y - before.y)).toBe(120);

	await page.keyboard.press('Control+C');
	await overCanvas(page, 200, 120);
	const at = (await page.locator('.svelte-flow__pane').first().boundingBox())!;
	await page.keyboard.press('Control+V');
	await expect(nodes).toHaveCount(count + 2);
	const pasted = (await page.locator('.svelte-flow__node.selected').boundingBox())!;
	expect(Math.abs(pasted.x + pasted.width / 2 - (at.x + 200))).toBeLessThan(3);
	expect(Math.abs(pasted.y + pasted.height / 2 - (at.y + 120))).toBeLessThan(3);
});

test("Ctrl+C with text selected copies the text, not the node (75a3)", async ({ page }) => {
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__node');
	await expect(page.locator('.svelte-flow__edge')).toHaveCount(6);
	const count = await nodes.count();
	const title = node(page, 'case').locator('.gn-title, .gn-header').first();
	await title.click();
	await expect(node(page, 'case')).toHaveClass(/selected/);

	// Select the node's title text, and count the browser's own copies.
	await title.evaluate((el) => {
		const w = window as unknown as { copies: number };
		w.copies = 0;
		document.addEventListener('copy', () => w.copies++);
		getSelection()!.selectAllChildren(el);
	});
	await overCanvas(page, 300, 200);
	await page.keyboard.press('Control+C');
	expect(await page.evaluate(() => (window as unknown as { copies: number }).copies)).toBe(1);

	// Nothing was copied as nodes, so Ctrl+V adds none.
	await page.evaluate(() => getSelection()!.removeAllRanges());
	await page.keyboard.press('Control+V');
	await page.waitForTimeout(300);
	await expect(nodes).toHaveCount(count);

	// Text left selected in another area doesn't stop the nodes being copied.
	await page.evaluate(() => getSelection()!.selectAllChildren(document.querySelector('[aria-label="Info header"]')!));
	await overCanvas(page, 300, 200);
	await page.keyboard.press('Control+C');
	await page.keyboard.press('Control+V');
	await expect(nodes).toHaveCount(count + 1);
});

test('a reroute moves when taken just outside its dot', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Reroute');
	const reroute = page.locator('.svelte-flow__node-reroute');
	await expect(reroute).toHaveCount(1);
	await page.mouse.click(10, 10); // let the pointer go from the canvas
	const b = (await reroute.boundingBox())!;
	const x = b.x + b.width + 3; // outside the 12px dot
	const y = b.y + b.height / 2;
	await page.mouse.move(x, y);
	await page.mouse.down();
	await page.mouse.move(x + 60, y + 40, { steps: 8 });
	await page.mouse.up();
	const a = (await reroute.boundingBox())!;
	// Svelte Flow starts the drag from the first step past its threshold.
	expect(a.x - b.x).toBeGreaterThan(45);
	expect(a.y - b.y).toBeGreaterThan(30);
});

test('a node dragged with the mouse isn’t marked dragging, and no node is drawn again (H195)', async ({ page }) => {
	await openLayout(page);
	const nodes = page.locator('.svelte-flow__nodes');
	// Svelte Flow lists a node marked dragging with those in view, so letting go of a big drag
	// moved the out-of-view nodes its links keep drawn, and every element in them was styled again.
	await nodes.evaluate((el) => {
		const w = window as unknown as { added: number };
		w.added = 0;
		new MutationObserver((records) => { for (const r of records) w.added += r.addedNodes.length; }).observe(el, { childList: true });
	});
	const box = async () => (await node(page, 'case').boundingBox())!;
	const b = await box();
	await page.mouse.move(b.x + b.width / 2, b.y + 10);
	await page.mouse.down();
	await page.mouse.move(b.x + b.width / 2 + 60, b.y + 50, { steps: 8 });
	await expect.poll(async () => Math.round((await box()).x - b.x)).toBeGreaterThan(40);
	await expect(page.locator('.svelte-flow__node.dragging')).toHaveCount(0);
	await page.mouse.up();
	await expect(page.locator('svg.ml')).toHaveCount(0);
	expect(await page.evaluate(() => (window as unknown as { added: number }).added)).toBe(0);
});

/** Drags from one point to another with the left button. */
async function dragBy(page: Page, x: number, y: number, dx: number) {
	await page.mouse.move(x, y);
	await page.mouse.down();
	await page.mouse.move(x + dx, y, { steps: 8 });
	await page.mouse.up();
}

test('a node is widened from a side edge: one undo step, and the left edge keeps the right one (dbd4)', async ({ page }) => {
	await openLayout(page);
	const box = async () => (await node(page, 'case').boundingBox())!;
	const b = await box();
	const y = b.y + 10; // the header: no sockets on the edge there

	await dragBy(page, b.x + b.width, y, 80);
	const wide = await box();
	expect(Math.round(wide.width - b.width)).toBeGreaterThan(70);
	expect(Math.round(wide.x - b.x)).toBe(0);
	// Its outputs moved out with the edge.
	const out = (await page.locator(handle('case', 'out:string')).boundingBox())!;
	expect(Math.abs(out.x + out.width / 2 - (wide.x + wide.width))).toBeLessThan(3);

	await undoable(page, 'Resize Node');
	await overCanvas(page);
	await page.keyboard.press('Control+Z');
	await expect.poll(async () => Math.round((await box()).width)).toBe(Math.round(b.width));

	await dragBy(page, b.x, y, -60);
	const left = await box();
	expect(Math.round(left.width - b.width)).toBeGreaterThan(50);
	expect(Math.abs(left.x + left.width - (b.x + b.width))).toBeLessThan(2);

	// Never narrower than its type's width.
	await dragBy(page, left.x + left.width, y, -300);
	expect(Math.round((await box()).width)).toBe(Math.round(b.width));
});

test('View › Minimap shows the graph in the corner, and dragging in it pans (3ae2)', async ({ page }) => {
	await openLayout(page);
	const minimap = page.locator('.svelte-flow__minimap');
	await expect(minimap).toHaveCount(0);
	const view = () => page.getByRole('toolbar', { name: 'Node Editor header' }).getByRole('button', { name: 'View', exact: true }).click();
	await view();
	await page.getByRole('menuitem', { name: 'Minimap', exact: true }).click();
	await expect(minimap).toBeVisible();
	await expect(minimap.locator('.svelte-flow__minimap-node').first()).toBeVisible();

	const transform = () => page.locator('.svelte-flow__viewport').first().evaluate((e) => getComputedStyle(e).transform);
	const before = await transform();
	const m = (await minimap.boundingBox())!;
	await page.mouse.move(m.x + m.width / 2, m.y + m.height / 2);
	await page.mouse.down();
	await page.mouse.move(m.x + m.width / 2 + 30, m.y + m.height / 2 + 10, { steps: 5 });
	await page.mouse.up();
	expect(await transform()).not.toBe(before);

	await view();
	await page.getByRole('menuitem', { name: 'Minimap', exact: true }).click();
	await expect(minimap).toHaveCount(0);
});

test("a colour socket's swatch fills its row (e891)", async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Colour');
	const swatch = page.locator('.clw-swatch').first();
	await expect(swatch).toBeVisible();
	const row = (await page.locator('.clw').first().boundingBox())!;
	const sw = (await swatch.boundingBox())!;
	expect(sw.width).toBeGreaterThan(row.width / 2);
	expect(sw.x + sw.width).toBeGreaterThan(row.x + row.width - 12);
});

test('links curve as Noodle Curving says, straight at 0 (5936)', async ({ page }) => {
	await openLayout(page);
	const path = page.locator('.svelte-flow__edge path.svelte-flow__edge-path').first();
	await expect(path).toHaveAttribute('d', / C/);

	await menu(page, 'Edit', /^Preferences/);
	const prefs = page.getByRole('dialog');
	await prefs.getByRole('tab', { name: 'Themes', exact: true }).click();
	await prefs.getByRole('tab', { name: 'Node Editor', exact: true }).click();
	await prefs.getByRole('slider', { name: 'Noodle Curving' }).focus();
	await page.keyboard.press('Enter');
	await prefs.getByRole('textbox', { name: 'Noodle Curving' }).fill('0');
	await page.keyboard.press('Enter');
	await page.keyboard.press('Escape');
	await page.keyboard.press('Escape');
	await expect(prefs).toBeHidden();
	await expect(path).toHaveAttribute('d', /^M[\d.,-]+ L[\d.,-]+$/);
});

test('a link into an input that converts it blends the two colours, as Blender draws it (E33)', async ({ page }) => {
	await openLayout(page);
	// The stroke of each link from one node to another.
	const stroke = (from: string, to: string) =>
		page.locator('.svelte-flow__edge').evaluateAll((els, [a, b]) =>
			els.filter((e) => e.querySelector('.svelte-flow__edge-interaction')?.getAttribute('aria-label') === `Link from ${a} to ${b}`)
				.map((e) => getComputedStyle(e.querySelector('path')!).stroke), [from, to]);
	// Into Preview, which takes any value as it is, a link keeps its one colour.
	expect(await stroke('Join Strings', 'Preview')).toEqual([expect.not.stringContaining('url(')]);

	// A String into Text Case's Case, an Enum, blends from one to the other.
	const from = await centre(page, handle('join', 'out:string'));
	const to = await centre(page, handle('case', 'in:case'));
	await page.mouse.move(from.x, from.y);
	await page.mouse.down();
	await page.mouse.move(to.x, to.y, { steps: 10 });
	await page.mouse.up();
	await expect.poll(async () => (await stroke('Join Strings', 'Change Case')).some((s) => s.includes('url('))).toBe(true);
	const stops = await page.locator('linearGradient stop').evaluateAll((els) => els.map((e) => e.getAttribute('stop-color')));
	expect(stops).toHaveLength(2);
	expect(stops[0]).not.toBe(stops[1]);
});

test('Tab goes from a number field being edited to the next already editing, Shift+Tab back', async ({ page }) => {
	await openLayout(page);
	await addNode(page, 'Vector Math');
	const vm = page.locator('.svelte-flow__node').filter({ hasText: 'Vector Math' });
	const field = (axis: string) => vm.getByRole('slider', { name: `Vector ${axis}` }).first();

	await field('X').click();
	await page.keyboard.type('2');
	await page.keyboard.press('Tab');
	// Y is being edited: typing replaces its value, with no Enter first.
	await page.keyboard.type('3');
	await page.keyboard.press('Tab');
	await page.keyboard.type('4');
	await page.keyboard.press('Shift+Tab');
	await page.keyboard.type('5');
	await page.keyboard.press('Enter');
	await expect(field('X')).toHaveAttribute('aria-valuenow', '2');
	await expect(field('Y')).toHaveAttribute('aria-valuenow', '5');
	await expect(field('Z')).toHaveAttribute('aria-valuenow', '4');
});

test('the wheel over G zooms the canvas, and its default is prevented so Ctrl+wheel leaves the page alone', async ({ page }) => {
	await openLayout(page);
	await node(page, 'case').locator('.gn-title, .gn-header').first().click();
	await overCanvas(page, 300, 200);
	await page.keyboard.press('g');
	const grab = page.locator('.editor-grab');
	await expect(grab).toHaveCount(1);
	const prevented = await grab.evaluate((el) => {
		const e = new WheelEvent('wheel', { deltaY: -100, ctrlKey: true, bubbles: true, cancelable: true });
		el.dispatchEvent(e);
		return e.defaultPrevented;
	});
	expect(prevented).toBe(true);
	await page.keyboard.press('Escape');
});
