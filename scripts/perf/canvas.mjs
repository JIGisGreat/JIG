/* `npm run perf -- canvas`: a canvas workspace of 50 windows of ten editors, 200 notes, 50
   pictures and 500 strokes (docs/editors/window/canvases.md#getting-around-a-large-canvas,
   docs/editors/annotations.md). It's made in the browser (Add Workspace › Canvas),
   then filled through the saved layout and loaded again, as nothing seeds a layout. */

import { act, fps, frames } from './timing.mjs';

const EDITORS = ['node', 'chat', 'tasks', 'text', 'assets', 'files', 'calendar', 'contacts', 'agents', 'prompts'];
const [W, H, GAP] = [700, 480, 60];
const NOTE = 200;
const PICTURE = 240;

/** Ten pictures kept as image resources, drawn in the page and uploaded as a drop is: their keys. */
const pictures = (page) =>
	page.evaluate(async () => {
		const keys = [];
		for (let i = 0; i < 10; i++) {
			const c = new OffscreenCanvas(640, 480);
			const g = c.getContext('2d');
			g.fillStyle = `hsl(${i * 36} 70% 50%)`;
			g.fillRect(0, 0, 640, 480);
			g.fillStyle = '#fff';
			g.font = '120px sans-serif';
			g.fillText(String(i), 260, 280);
			const body = await c.convertToBlob({ type: 'image/png' });
			const r = await fetch(`/api/resources/images/upload?name=perf${i}`, { method: 'POST', body });
			if (!r.ok) throw new Error(`upload: ${r.status}`);
			keys.push((await r.json()).key);
		}
		return keys;
	});

/** A wavy stroke of 40 points across a cell of the plane, as a hand draws one. */
function stroke(i, x0, y0) {
	const points = [];
	for (let j = 0; j < 40; j++) points.push(x0 + j * 8, y0 + Math.sin((j + i) / 4) * 30);
	return { id: `anperf${i}`, points, ...(i % 4 ? {} : { colour: 'red' }) };
}

/** The saved layout, read and written from the page, as the window does. */
const getLayout = (page) => page.evaluate(async () => (await fetch('/api/layout')).json());
const putLayout = (page, layout) =>
	page.evaluate(async (l) => {
		const r = await fetch('/api/layout', { method: 'PUT', headers: { 'content-type': 'application/json' }, body: JSON.stringify(l) });
		if (!r.ok) throw new Error(`PUT /api/layout: ${r.status}`);
	}, layout);

const drawn = (page) => page.locator('[data-canvas-window]').count();
const outlines = (page) => page.locator('.cwf-outline').count();
const notes = (page) => page.locator('[data-canvas-note]').count();
const strokes = (page) => page.locator('svg.sl polyline').count();

/** Big Canvas made and saved, the window back on Layout. */
export async function bigCanvas(page) {
	await page.getByRole('button', { name: 'Add workspace' }).click();
	await page.locator('.mega').getByRole('tab', { name: 'Canvas', exact: true }).click();
	// It starts empty (F22): waited for in the saved layout.
	let layout;
	for (let i = 0; i < 50; i++) {
		layout = await getLayout(page);
		if (layout.workspaces?.some((w) => w.canvas)) break;
		await page.waitForTimeout(200);
	}
	const ws = layout.workspaces.find((w) => w.canvas);
	if (!ws) throw new Error('The canvas wasn’t saved');
	const images = await pictures(page);
	const below = 5 * (H + GAP);
	ws.name = 'Big Canvas';
	ws.canvas = {
		view: { x: W / 2, y: H / 2, zoom: 1 },
		windows: Array.from({ length: 50 }, (_, i) => ({
			id: `cwperf${i}`,
			x: (i % 10) * (W + GAP),
			y: Math.floor(i / 10) * (H + GAP),
			w: W,
			h: H,
			root: { kind: 'area', id: `aperf${i}`, type: EDITORS[i % 10], spaces: {} }
		})),
		// Below the windows, in rows of twenty.
		notes: Array.from({ length: 200 }, (_, i) => ({
			id: `cnperf${i}`,
			x: (i % 20) * (NOTE + GAP / 2),
			y: below + Math.floor(i / 20) * (NOTE + GAP / 2),
			w: NOTE,
			h: NOTE,
			text: `**Note ${i}**\n\n- an idea\n- [a link](https://example.com)`,
			...(i % 3 ? { colour: ['blue', 'green'][i % 2] } : {})
		}))
	};
	// Pictures beside the notes, in rows of nine, and strokes over the windows, in rows of 25,
	// so what's on the plane spans what it did before them.
	ws.canvas.notes.push(
		...Array.from({ length: 50 }, (_, i) => ({
			id: `cpperf${i}`,
			kind: 'picture',
			image: images[i % images.length],
			x: 20 * (NOTE + GAP / 2) + (i % 9) * (PICTURE + GAP),
			y: below + Math.floor(i / 9) * (PICTURE * 0.75 + GAP),
			w: PICTURE,
			h: PICTURE * 0.75,
			text: ''
		}))
	);
	ws.canvas.strokes = Array.from({ length: 500 }, (_, i) => stroke(i, (i % 25) * 300, Math.floor(i / 25) * 130));
	layout.active = layout.workspaces.find((w) => w.name === 'Layout').id;
	await page.waitForTimeout(1000);
	await putLayout(page, layout);
	await page.reload();
	await page.getByRole('tab', { name: 'Layout' }).waitFor();
	await page.waitForLoadState('networkidle');
}

export async function canvas({ page }) {
	await bigCanvas(page);
	const tab = page.getByRole('tab', { name: 'Big Canvas' });
	await act(page, 'open the canvas (50 windows, at 100%)', () => tab.click());
	console.log(`  windows drawn: ${await drawn(page)} of 50`);
	const plane = (await page.getByRole('application', { name: 'Canvas' }).boundingBox());
	const [x, y] = [plane.x + plane.width / 2, plane.y + plane.height / 2];

	await fps(page, 'pan (Space and a drag) 60 steps', async () => {
		await page.mouse.move(x, y);
		await page.keyboard.down('Space');
		await page.mouse.down();
		for (let i = 0; i < 60; i++) {
			await page.mouse.move(x - i * 20, y - i * 6);
			await frames(page);
		}
		await page.mouse.up();
		await page.keyboard.up('Space');
	});
	await page.waitForLoadState('networkidle');
	console.log(`  windows drawn: ${await drawn(page)} of 50`);

	const controls = page.getByRole('toolbar', { name: 'View controls' });
	const header = page.getByRole('toolbar', { name: 'Canvas header' });
	const view = async (item) => {
		await header.getByRole('button', { name: 'View', exact: true }).click();
		await page.getByRole('menuitem', { name: item }).click();
	};
	await act(page, 'Zoom to Fit (all 50, outlines)', async () => {
		await controls.getByRole('button', { name: 'Zoom to Fit' }).click();
		await page.waitForTimeout(300);
	});
	console.log(`  windows drawn: ${await drawn(page)} of 50, ${await outlines(page)} outlines, ${await notes(page)} notes and pictures of 250, ${await strokes(page)} strokes of 500`);
	await fps(page, 'zoom (Ctrl and the wheel) 20 steps, outlines', async () => {
		await page.mouse.move(x, y);
		await page.keyboard.down('Control');
		for (let i = 0; i < 20; i++) {
			await page.mouse.wheel(0, i < 10 ? -40 : 40);
			await frames(page);
		}
		await page.keyboard.up('Control');
	});

	await act(page, 'show the minimap (View › Minimap)', () => view(/^Minimap/));
	const map = (await page.getByRole('img', { name: 'Minimap' }).boundingBox());
	await fps(page, 'pan by dragging in the minimap 30 steps', async () => {
		// From the left of the windows to their middle.
		const [mx, my] = [map.x + map.width / 2, map.y + map.height / 2];
		await page.mouse.move(mx - 60, my);
		await page.mouse.down();
		for (let i = 0; i <= 30; i++) {
			await page.mouse.move(mx - 60 + i * 2, my);
			await frames(page);
		}
		await page.mouse.up();
	});

	await act(page, 'zoom to 100% (outlines to editors)', async () => {
		await view(/^Zoom to 100%/);
		await page.waitForTimeout(300);
	});
	console.log(`  windows drawn: ${await drawn(page)} of 50, ${await outlines(page)} outlines`);

	// Each step changes the layout, which is saved once the drag settles.
	const bars = await page.locator('[data-canvas-window]').getByRole('toolbar', { name: 'Window' }).all();
	const boxes = await Promise.all(bars.map((b) => b.boundingBox()));
	const bar = boxes.find((b) => b && b.x > plane.x && b.y > plane.y && b.x + 200 < plane.x + plane.width && b.y < plane.y + plane.height - 200);
	if (!bar) throw new Error('No window’s bar is in view');
	await fps(page, 'move a window by its bar 60 steps', async () => {
		const [bx, by] = [bar.x + 40, bar.y + bar.height / 2];
		await page.mouse.move(bx, by);
		await page.mouse.down();
		for (let i = 0; i < 60; i++) {
			await page.mouse.move(bx + i * 4, by + i * 2);
			await frames(page);
		}
		await page.mouse.up();
	});

	await page.mouse.move(x, y);
	await page.keyboard.press('F3');
	const field = page.getByRole('dialog', { name: 'Command Palette' }).getByRole('combobox', { name: 'Search', exact: true });
	await field.fill('Calendar');
	await act(page, 'go to a window (the command palette)', async () => {
		await page.keyboard.press('Enter');
		await page.waitForTimeout(300);
	});
	await page.keyboard.press('F3');
	await field.fill('Note 137');
	await act(page, 'go to a note (the command palette)', async () => {
		await page.keyboard.press('Enter');
		await page.waitForTimeout(300);
	});

	// With 500 kept, D held and a drag, a point a frame; the stroke is kept as it ends.
	const empty = { x: plane.x + 60, y: plane.y + plane.height - 60 };
	await page.mouse.move(empty.x, empty.y);
	await page.keyboard.down('d');
	await fps(page, 'draw a stroke (D and a drag) 60 steps, 500 kept', async () => {
		await page.mouse.down();
		for (let i = 0; i < 60; i++) {
			await page.mouse.move(empty.x + i * 6, empty.y - 40 + Math.sin(i / 5) * 30);
			await frames(page);
		}
	});
	await act(page, 'end the stroke (smoothed, kept, an undo step)', () => page.mouse.up());
	await page.keyboard.up('d');
	await act(page, 'undo the stroke', () => page.keyboard.press('Control+z'));
	await act(page, 'back to Layout', () => page.getByRole('tab', { name: 'Layout' }).click());
}
