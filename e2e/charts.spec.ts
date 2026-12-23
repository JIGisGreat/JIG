/* Charts (docs/graph/charts.md): the development page's gallery, every kind drawn in the theme,
   the 100,000-point charts timed, a picture from the web held until Show pictures, and the
   charts drawn again in the other theme; the Chart node's chart in a Preview and the results;
   a widget's Chart; and a `chart` fence in Markdown, the Docs editor's page. */

import { expect, openLayout, test } from './fixtures.ts';

/** A plain square, the picture the stubbed site gives. */
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=', 'base64');

test('the gallery draws every chart, quickly, and holds a picture from the web', async ({ page }) => {
	const fetched: string[] = [];
	await page.route('https://pictures.example/**', (route) => {
		fetched.push(route.request().url());
		return route.fulfill({ contentType: 'image/png', body: PNG });
	});
	await page.goto('/dev');
	const cards = page.locator('[data-chart]');
	await expect(cards.first()).toBeVisible();
	const count = await cards.count();
	expect(count).toBeGreaterThan(10);

	// Each one drawn, on a canvas, with the time it took.
	for (let i = 0; i < count; i++) {
		const card = cards.nth(i);
		await expect(card.locator('[data-drawn]')).not.toHaveAttribute('data-drawn', '', { timeout: 20_000 });
		await expect(card.locator('canvas').first()).toBeVisible();
	}
	const time = async (id: string) => Number(await page.locator(`[data-chart="${id}"] [data-drawn]`).getAttribute('data-drawn'));
	const line = await time('long-line');
	const scatter = await time('big-scatter');
	console.log(`100,000 points: a line drawn in ${Math.round(line)} ms, a scatter in ${Math.round(scatter)} ms`);
	expect(line).toBeLessThan(2000);
	expect(scatter).toBeLessThan(2000);

	// The picture waits for a click, then is fetched.
	const held = page.locator('[data-chart="held"]');
	expect(fetched).toEqual([]);
	await held.getByRole('button', { name: 'Show pictures from pictures.example' }).click();
	await expect(held.getByRole('button', { name: /Show pictures/ })).toHaveCount(0);
	await expect.poll(() => fetched.length).toBeGreaterThan(0);

	// The other theme: drawn again in its colours, without an error.
	const before = await page.locator('[data-chart="bar"] canvas').first().screenshot();
	await page.evaluate(() => document.documentElement.setAttribute('data-theme', 'dark'));
	await expect.poll(async () => Buffer.compare(before, await page.locator('[data-chart="bar"] canvas').first().screenshot())).not.toBe(0);
});

test('the Chart node’s chart is drawn in its Preview and the workflow’s results', async ({ page, request }) => {
	const doc = await (await request.get('/api/workflows/default-text-basics')).json();
	const rows = JSON.stringify([{ month: 'Jan', north: 10, south: 4 }, { month: 'Feb', north: 12, south: 7 }, { month: 'Mar', north: 9, south: 11 }]);
	const root = doc.groups[doc.root];
	root.interface = { inputs: [], outputs: [{ id: 'chart', name: 'Chart', type: 'chart' }] };
	root.nodes = [
		{ id: 'rows', type: 'data.parse_json', position: [-700, 0], values: { string: rows } },
		{ id: 'chart', type: 'data.chart', position: [-400, 0], values: { kind: 'bar', x: 'month', title: 'Sales' } },
		{ id: 'see', type: 'utility.preview', position: [-100, 200] },
		{ id: 'out', type: 'core.group_output', position: [200, 0] }
	];
	root.links = [
		{ id: 'l1', from: ['rows', 'value'], to: ['chart', 'rows'] },
		{ id: 'l2', from: ['chart', 'chart'], to: ['see', 'value'] },
		{ id: 'l3', from: ['chart', 'chart'], to: ['out', 'chart'] }
	];
	expect((await request.put('/api/workflows/default-text-basics', { data: doc })).ok()).toBe(true);
	await openLayout(page);
	await page.getByRole('button', { name: 'Run', exact: true }).click();
	const preview = page.locator('.svelte-flow__node').filter({ hasText: 'Preview' });
	await expect(preview.locator('canvas').first()).toBeVisible();
	const info = page.getByRole('toolbar', { name: 'Info header' }).locator('..');
	await expect(info.locator('canvas').first()).toBeVisible();
});

test('a widget’s Chart draws its chart and its Data, and starts from the sidebar (F25e)', async ({ page }) => {
	const s = (value: unknown) => ({ kind: 'static', value });
	const pie = { tooltip: { trigger: 'item' }, series: [{ type: 'pie' }] };
	const components = [
		{ id: 'first', type: 'chart', props: {} },
		{ id: 'rows', type: 'chart', props: { chart: s(pie), data: s([{ fruit: 'Apples', count: 3 }, { fruit: 'Pears', count: 5 }]), label: s('Fruit') } }
	];
	await page.request.post('/api/layouts', { data: { name: 'Charts', components } });
	await openLayout(page);
	await page.getByRole('button', { name: 'Editor type: Node Editor' }).click();
	await page.getByRole('menuitem', { name: 'Layout Editor', exact: true }).click();
	await page.getByRole('button', { name: 'Browse layouts' }).click();
	await page.getByRole('menuitem', { name: 'Charts', exact: true }).click();

	// Both drawn: the first as it starts, the second from its Data.
	const canvas = page.locator('.wv').first();
	await expect(canvas.locator('canvas')).toHaveCount(2);
	await expect(canvas.getByRole('img', { name: 'Fruit' })).toBeVisible();

	// Start From puts a starting point in the sidebar's JSON; what isn't an object isn't kept.
	await page.getByRole('tree', { name: 'Components' }).getByRole('treeitem', { name: /^Chart/ }).first().click();
	await page.getByRole('button', { name: 'Start From' }).click();
	await page.getByRole('menuitem', { name: 'World Map' }).click();
	const code = page.getByRole('textbox', { name: 'Chart', exact: true });
	await expect(code).toContainText('"map": "world"');
	await code.click();
	await page.keyboard.press('Control+End');
	await page.keyboard.type(' oops');
	await expect(page.getByText('Not kept until it’s an object of ECharts options, in JSON.')).toBeVisible();
	await expect(canvas.locator('canvas')).toHaveCount(2);
});

test('a chart fence in Markdown is drawn, as the Docs editor shows charts.md (F25f)', async ({ page }) => {
	const socket = page.waitForEvent('websocket', (ws) => ws.url().includes('/api/events'));
	await openLayout(page);
	const client = new URL((await socket).url()).searchParams.get('client') ?? '';
	const status = await page.evaluate(
		async (client) =>
			(await fetch('/api/show', { method: 'POST', headers: { 'content-type': 'application/json', 'x-jig-client': client }, body: JSON.stringify({ what: 'doc:graph/charts#in-markdown' }) })).status,
		client
	);
	expect(status).toBe(200);
	const area = page.locator('[data-area]').filter({ has: page.getByRole('toolbar', { name: 'Docs header' }) });
	await expect(area.locator('[data-anchor="in-markdown"]')).toBeAttached();
	// The page's one chart fence is drawn, not shown as code.
	await expect(area.locator('.md-chart canvas')).toHaveCount(1);
	await expect(area.locator('pre code').filter({ hasText: '"type": "category"' })).toHaveCount(0);
});
